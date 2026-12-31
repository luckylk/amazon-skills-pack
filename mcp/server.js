#!/usr/bin/env node
'use strict';

/*
 * Read-only stdio MCP server for the bundled original Amazon skills (Node.js port).
 *
 * This is the cross-platform entry declared by orca-plugin.json (command: node).
 * It mirrors lib/skillpack.py and mcp/server.py byte-for-byte on the four
 * read-only tools: list_skills, read_skill, build_skill_guide, read_bundle.
 *
 * Protocol: JSON-RPC 2.0 over stdio, newline-delimited (also tolerates
 * Content-Length framing on input). No network, no subprocess, no file writes,
 * no skill logic beyond discovery/read/guide. Works on Windows, macOS, Linux
 * with Node.js 12+ (tested on Node 24).
 */

const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const util = require('util');

const PLUGIN_ROOT = path.resolve(__dirname, '..');

function resolveDirectory(dir) {
  try {
    return fs.realpathSync(dir);
  } catch (err) {
    return path.resolve(dir);
  }
}

const BUNDLE_ROOT = resolveDirectory(path.join(PLUGIN_ROOT, 'bundle'));

const TOOLKIT_REL = '02_工具包/Codex亚马逊实战_工具包_2026-0822/Codex亚马逊实战_工具包';
const SKILLS_REL = TOOLKIT_REL + '/skills';
const MAX_READ_BYTES = 2 * 1024 * 1024;
const MAX_HEADINGS = 200;
const MAX_TOKENS = 80;

const ALLOWED_BUNDLE_PREFIXES = [
  '00_先读我_学员包总说明.md',
  '01_安装指引/',
  '02_工具包/',
  '03_口令台/',
  '05_企业资料_空白模板/',
];

// Pointers to original usage documents (not business rules).
const RELATED_DOCS = {
  'codex-amazon-salon-quickstart': [
    '00_先读我_学员包总说明.md',
    '03_口令台/00_口令台_总目录.md',
    '03_口令台/口令_案例A_新手全链.md',
    '03_口令台/口令_案例B_单点切入.md',
    '03_口令台/口令_案例C_企业资料.md',
    '03_口令台/口令_新手选品引导_六问定锚.md',
    TOOLKIT_REL + '/★先读我.md',
    TOOLKIT_REL + '/Skill布局总览.md',
  ],
  'amazon-salon-workflow': [
    '00_先读我_学员包总说明.md',
    '03_口令台/00_口令台_总目录.md',
    '03_口令台/口令_案例A_新手全链.md',
    '03_口令台/口令_案例B_单点切入.md',
    '03_口令台/口令_案例C_企业资料.md',
    TOOLKIT_REL + '/Skill布局总览.md',
  ],
  'category-adapter': [
    '00_先读我_学员包总说明.md',
    '05_企业资料_空白模板/_把这个文件夹改成你的类目名/供应链/_这里放什么.md',
    '05_企业资料_空白模板/00_共享规则/违规词与敏感词/_这里放什么.md',
  ],
};

const GUIDE_NOTICE =
  '本指引只给出原文位置与相对依赖索引，不替代原 SKILL.md 的任何规则或业务判断。' +
  '执行前必须通过 read_skill 读取完整 SKILL.md 原文；遇到停顿点、硬闸门、缺失数据时按原文处理。' +
  '不要调用外部网络/MCP/店铺/凭据，除非用户明确授权并配置。';

class PackError extends Error {
  constructor(code, message) {
    super(message);
    this.name = 'PackError';
    this.code = code;
    this.message = message;
  }

  asDict() {
    return { ok: false, error: { code: this.code, message: this.message } };
  }
}

function sha256Bytes(data) {
  return crypto.createHash('sha256').update(data).digest('hex');
}

function splitLines(text) {
  if (text === '') {
    return [];
  }
  const lines = [];
  const re = /\r\n|[\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029]/g;
  let start = 0;
  let match;
  while ((match = re.exec(text)) !== null) {
    lines.push(text.slice(start, match.index));
    start = match.index + match[0].length;
  }
  if (start < text.length) {
    lines.push(text.slice(start));
  }
  return lines;
}

function lineCount(text) {
  return splitLines(text).length;
}

function codePointLength(text) {
  return Array.from(text).length;
}

function codePointSlice(text, end) {
  return Array.from(text).slice(0, end).join('');
}

function normalizeRel(rel) {
  if (typeof rel !== 'string') {
    throw new PackError('E_ARGS', 'path must be a string');
  }
  if (!rel || codePointLength(rel) > 1024) {
    throw new PackError('E_ARGS', 'path is empty or too long');
  }
  if (rel.indexOf('\x00') !== -1 || rel.indexOf('\r') !== -1 || rel.indexOf('\n') !== -1) {
    throw new PackError('E_PATH_FORBIDDEN', 'path contains forbidden characters');
  }
  if (rel.startsWith('/') || rel.startsWith('\\') || /^[A-Za-z]:/.test(rel)) {
    throw new PackError('E_PATH_FORBIDDEN', 'absolute paths are not allowed');
  }
  if (rel.startsWith('~')) {
    throw new PackError('E_PATH_FORBIDDEN', 'home-relative paths are not allowed');
  }
  const parts = rel.replace(/\\/g, '/').split('/');
  if (parts.some(function (part) { return part === '' || part === '.' || part === '..'; })) {
    throw new PackError('E_PATH_FORBIDDEN', "path must be a clean relative path without '.' or '..'");
  }
  return parts.join('/');
}

function isInside(base, candidate) {
  if (candidate === base) {
    return true;
  }
  let rel = path.relative(base, candidate);
  if (process.platform === 'win32') {
    rel = path.win32.relative(base, candidate);
  }
  if (!rel) {
    return true;
  }
  if (path.isAbsolute(rel)) {
    return false;
  }
  return rel !== '..' && !rel.startsWith('..' + path.sep) && !rel.startsWith('..' + path.win32.sep);
}

function isFile(filePath) {
  try {
    return fs.statSync(filePath).isFile();
  } catch (err) {
    return false;
  }
}

function isDirectory(filePath) {
  try {
    return fs.statSync(filePath).isDirectory();
  } catch (err) {
    return false;
  }
}

function safeFile(base, rel) {
  const relN = normalizeRel(rel);
  const baseR = resolveDirectory(base);
  const candidate = path.join.apply(path, [baseR].concat(relN.split('/')));
  let resolved;
  try {
    resolved = fs.realpathSync(candidate);
  } catch (err) {
    throw new PackError('E_NOT_FOUND', 'file not found: ' + relN);
  }
  if (!isInside(baseR, resolved)) {
    throw new PackError('E_PATH_FORBIDDEN', 'path escapes its allowed root');
  }
  let stat;
  try {
    stat = fs.statSync(resolved);
  } catch (err) {
    throw new PackError('E_NOT_FOUND', 'file not found: ' + relN);
  }
  if (!stat.isFile()) {
    throw new PackError('E_NOT_FOUND', 'not a file: ' + relN);
  }
  return resolved;
}

function readText(filePath, relDisplay, maxBytes) {
  const limit = maxBytes === undefined ? MAX_READ_BYTES : maxBytes;
  let size;
  try {
    size = fs.statSync(filePath).size;
  } catch (err) {
    throw new PackError('E_NOT_FOUND', 'file not found: ' + relDisplay);
  }
  if (size > limit) {
    throw new PackError('E_TOO_LARGE', 'file exceeds ' + limit + ' bytes: ' + relDisplay);
  }
  const data = fs.readFileSync(filePath);
  let text;
  try {
    text = new util.TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(data);
  } catch (err) {
    throw new PackError('E_BINARY', 'binary file is not readable as UTF-8 text: ' + relDisplay);
  }
  if (text.indexOf('\x00') !== -1) {
    throw new PackError('E_BINARY', 'binary file is not readable as text: ' + relDisplay);
  }
  return { text: text, data: data };
}

function decodeUtf8Lenient(data) {
  try {
    return new util.TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(data);
  } catch (err) {
    return '';
  }
}

function parseFrontmatter(text) {
  const stripped = text.replace(/^\uFEFF+/, '');
  const lines = splitLines(stripped);
  if (!lines.length || lines[0].trim() !== '---') {
    return { fields: {}, startLine: 0, endLine: 0 };
  }
  let endIdx = null;
  for (let i = 1; i < lines.length; i += 1) {
    if (lines[i].trim() === '---') {
      endIdx = i;
      break;
    }
  }
  if (endIdx === null) {
    return { fields: {}, startLine: 0, endLine: 0 };
  }
  const fmLines = lines.slice(1, endIdx);
  const fields = {};
  let i = 0;
  while (i < fmLines.length) {
    const line = fmLines[i];
    const m = /^([A-Za-z0-9_-]+):\s*(.*)$/.exec(line);
    if (!m) {
      i += 1;
      continue;
    }
    const key = m[1];
    let val = m[2].trim();
    if (val === '>' || val === '|' || val === '>-' || val === '|-') {
      const block = [];
      i += 1;
      while (
        i < fmLines.length &&
        (fmLines[i].startsWith(' ') || fmLines[i].startsWith('\t') || fmLines[i].trim() === '')
      ) {
        block.push(fmLines[i].trim());
        i += 1;
      }
      const joiner = val.startsWith('>') ? ' ' : '\n';
      fields[key] = block.filter(function (x) { return x !== ''; }).join(joiner).trim();
      continue;
    }
    if (val === '') {
      i += 1;
      continue;
    }
    if (val.length >= 2 && val[0] === val[val.length - 1] && (val[0] === "'" || val[0] === '"')) {
      val = val.slice(1, -1);
    }
    fields[key] = val;
    i += 1;
  }
  return { fields: fields, startLine: 1, endLine: endIdx + 1 };
}

function firstHeading(text, afterLine) {
  const after = afterLine || 0;
  const lines = splitLines(text);
  for (let i = 0; i < lines.length; i += 1) {
    const idx = i + 1;
    if (idx <= after) {
      continue;
    }
    const m = /^#\s+(.+?)\s*$/.exec(lines[i]);
    if (m) {
      return m[1].trim();
    }
  }
  return '';
}

function scanSkillDir(skillDir) {
  const files = [];
  const collected = [];

  function walk(dir) {
    let names;
    try {
      names = fs.readdirSync(dir);
    } catch (err) {
      return;
    }
    names.sort();
    for (const name of names) {
      const p = path.join(dir, name);
      let st;
      try {
        st = fs.lstatSync(p);
      } catch (err) {
        continue;
      }
      if (st.isSymbolicLink()) {
        throw new PackError('E_PACKAGE_INTEGRITY', 'symlinks are not allowed in bundle');
      }
      if (st.isDirectory()) {
        walk(p);
      } else if (st.isFile()) {
        const rel = path.relative(skillDir, p).split(path.sep).join('/');
        collected.push({ abs: p, rel: rel });
      }
    }
  }

  walk(skillDir);
  collected.sort(function (a, b) {
    return a.rel < b.rel ? -1 : a.rel > b.rel ? 1 : 0;
  });
  for (const item of collected) {
    const data = fs.readFileSync(item.abs);
    files.push({ path: item.rel, size: data.length, sha256: sha256Bytes(data) });
  }
  return files;
}

function discoverSkillEntries() {
  const skillsRoot = path.join.apply(path, [BUNDLE_ROOT].concat(SKILLS_REL.split('/')));
  if (!isDirectory(skillsRoot)) {
    throw new PackError('E_PACKAGE_INTEGRITY', 'bundle skills directory is missing');
  }
  const entries = [];
  const names = fs.readdirSync(skillsRoot).sort();
  for (const name of names) {
    if (name.startsWith('.')) {
      continue;
    }
    const d = path.join(skillsRoot, name);
    if (!isDirectory(d)) {
      continue;
    }
    const skillMd = path.join(d, 'SKILL.md');
    const readme = path.join(d, 'README.md');
    let entryFile;
    let kind;
    if (isFile(skillMd)) {
      entryFile = 'SKILL.md';
      kind = 'skill';
    } else if (name === '_keyword_system_contract' && isFile(readme)) {
      entryFile = 'README.md';
      kind = 'contract';
    } else {
      continue;
    }
    const read = readText(path.join(d, entryFile), name + '/' + entryFile);
    const text = read.text;
    const data = read.data;
    const fm = parseFrontmatter(text);
    const fields = fm.fields;
    const files = scanSkillDir(d);
    let title = firstHeading(text, fm.endLine) || fields.name || name;
    let description = String(fields.description === undefined || fields.description === null ? '' : fields.description).trim();
    if (!description) {
      const body = splitLines(text).slice(fm.endLine);
      const para = [];
      for (const line of body) {
        const s = line.trim();
        if (!s || s.startsWith('#') || s === '---') {
          if (para.length) {
            break;
          }
          continue;
        }
        para.push(s);
        if (codePointLength(para.join(' ')) > 240) {
          break;
        }
      }
      description = codePointSlice(para.join(' '), 400);
    }
    entries.push({
      id: name,
      kind: kind,
      name: String(fields.name || name),
      title: title,
      description: description,
      version: String(fields.version || ''),
      entry_path: SKILLS_REL + '/' + name + '/' + entryFile,
      skill_rel_dir: SKILLS_REL + '/' + name,
      entry_file: entryFile,
      sha256: sha256Bytes(data),
      size: data.length,
      line_count: lineCount(text),
      frontmatter: fm.startLine ? { start_line: fm.startLine, end_line: fm.endLine } : null,
      file_count: files.length,
      files: files,
    });
  }
  return entries;
}

function skillMap() {
  const map = {};
  for (const entry of discoverSkillEntries()) {
    map[entry.id] = entry;
  }
  return map;
}

function stemOf(rel) {
  const base = path.posix.basename(rel);
  const ext = path.posix.extname(base);
  return ext ? base.slice(0, -ext.length) : base;
}

function docEntries() {
  const paths = [['00_先读我_学员包总说明.md', 'guide']];
  const promptDir = path.join(BUNDLE_ROOT, '03_口令台');
  if (isDirectory(promptDir)) {
    const names = fs.readdirSync(promptDir).filter(function (name) { return name.endsWith('.md'); }).sort();
    for (const name of names) {
      paths.push(['03_口令台/' + name, 'prompt']);
    }
  }
  const templateDir = path.join(BUNDLE_ROOT, '05_企业资料_空白模板');
  if (isDirectory(templateDir)) {
    const collected = [];
    (function walk(dir) {
      const names = fs.readdirSync(dir).sort();
      for (const name of names) {
        const p = path.join(dir, name);
        let st;
        try {
          st = fs.lstatSync(p);
        } catch (err) {
          continue;
        }
        if (st.isDirectory()) {
          walk(p);
        } else if (st.isFile() && name.endsWith('.md')) {
          collected.push(path.relative(templateDir, p).split(path.sep).join('/'));
        }
      }
    })(templateDir);
    collected.sort();
    for (const rel of collected) {
      paths.push(['05_企业资料_空白模板/' + rel, 'template']);
    }
  }
  const installDir = path.join(BUNDLE_ROOT, '01_安装指引');
  if (isDirectory(installDir)) {
    const names = fs.readdirSync(installDir).filter(function (name) { return name.endsWith('.html'); }).sort();
    for (const name of names) {
      paths.push(['01_安装指引/' + name, 'install']);
    }
  }
  for (const pair of [
    [TOOLKIT_REL + '/★先读我.md', 'readme'],
    [TOOLKIT_REL + '/这个文件夹怎么用.md', 'readme'],
    [TOOLKIT_REL + '/Skill布局总览.md', 'readme'],
    [TOOLKIT_REL + '/整合记录_20260810.md', 'readme'],
  ]) {
    paths.push(pair);
  }
  const docs = [];
  for (const item of paths) {
    const rel = item[0];
    const kind = item[1];
    const p = path.join.apply(path, [BUNDLE_ROOT].concat(rel.split('/')));
    if (!isFile(p)) {
      continue;
    }
    const data = fs.readFileSync(p);
    const text = decodeUtf8Lenient(data);
    const title = text ? firstHeading(text) : '';
    docs.push({
      id: rel,
      kind: kind,
      title: title || stemOf(rel),
      path: rel,
      sha256: sha256Bytes(data),
      size: data.length,
      line_count: text ? lineCount(text) : 0,
    });
  }
  return docs;
}

let cachedPluginVersion = null;
function pluginVersion() {
  if (cachedPluginVersion !== null) {
    return cachedPluginVersion;
  }
  try {
    const raw = fs.readFileSync(path.join(PLUGIN_ROOT, 'orca-plugin.json'), 'utf8');
    const data = JSON.parse(raw);
    if (data && typeof data.version === 'string' && data.version) {
      cachedPluginVersion = data.version;
      return cachedPluginVersion;
    }
  } catch (err) {
    // fall through
  }
  cachedPluginVersion = '0.2.1';
  return cachedPluginVersion;
}

function listSkills() {
  const skills = discoverSkillEntries();
  const docs = docEntries();
  return {
    ok: true,
    package: {
      name: 'amazon-skills-pack',
      version: pluginVersion(),
      bundle_root: 'bundle',
      read_only: true,
    },
    counts: {
      skills: skills.filter(function (s) { return s.kind === 'skill'; }).length,
      contracts: skills.filter(function (s) { return s.kind === 'contract'; }).length,
      docs: docs.length,
    },
    skills: skills.map(function (s) {
      return {
        id: s.id,
        kind: s.kind,
        name: s.name,
        title: s.title,
        description: s.description,
        version: s.version,
        entry_path: s.entry_path,
        sha256: s.sha256,
        size: s.size,
        line_count: s.line_count,
        file_count: s.file_count,
      };
    }),
    docs: docs,
  };
}

function sliceLines(text, startLine, endLine, numbered) {
  const lines = splitLines(text);
  const total = lines.length;
  let start;
  let end;
  if ((startLine === null || startLine === undefined) && (endLine === null || endLine === undefined)) {
    if (!numbered) {
      return { text: text, range: { start_line: 1, end_line: total, line_count: total } };
    }
    start = 1;
    end = total;
  } else {
    start = startLine === null || startLine === undefined ? 1 : startLine;
    end = endLine === null || endLine === undefined ? total : endLine;
  }
  if (!Number.isInteger(start) || !Number.isInteger(end)) {
    throw new PackError('E_ARGS', 'line ranges must be integers');
  }
  if (total === 0) {
    if (start === 1 && end === 0) {
      return { text: '', range: { start_line: 1, end_line: 0, line_count: 0 } };
    }
    throw new PackError('E_ARGS', 'file is empty');
  }
  if (start < 1 || end < start || end > total) {
    throw new PackError('E_ARGS', 'invalid line range ' + start + '-' + end + ' for file with ' + total + ' lines');
  }
  const chosen = lines.slice(start - 1, end);
  let out;
  if (numbered) {
    out = chosen.map(function (line, i) {
      return String(start + i).padStart(6, ' ') + '| ' + line;
    }).join('\n');
  } else {
    out = chosen.join('\n');
  }
  return { text: out, range: { start_line: start, end_line: end, line_count: total } };
}

function readSkill(skill, relPath, startLine, endLine, numbered) {
  if (typeof skill !== 'string' || !skill || skill.indexOf('/') !== -1 || skill.indexOf('\\') !== -1 || skill.indexOf('..') !== -1) {
    throw new PackError('E_ARGS', 'skill must be a plain skill id');
  }
  const smap = skillMap();
  const entry = smap[skill];
  if (!entry) {
    throw new PackError('E_SKILL_NOT_FOUND', 'unknown skill: ' + skill);
  }
  const relInSkill = relPath === null || relPath === undefined ? entry.entry_file : relPath;
  const relN = normalizeRel(relInSkill);
  const skillDir = path.join.apply(path, [BUNDLE_ROOT].concat(entry.skill_rel_dir.split('/')));
  const resolved = safeFile(skillDir, relN);
  if (!entry.files.some(function (f) { return f.path === relN; })) {
    throw new PackError('E_NOT_FOUND', 'file is not part of skill ' + skill + ': ' + relN);
  }
  const read = readText(resolved, entry.skill_rel_dir + '/' + relN);
  const sliced = sliceLines(read.text, startLine, endLine, Boolean(numbered));
  return {
    ok: true,
    skill: skill,
    kind: entry.kind,
    path: entry.skill_rel_dir + '/' + relN,
    sha256: sha256Bytes(read.data),
    size: read.data.length,
    full_line_count: sliced.range.line_count,
    range: { start_line: sliced.range.start_line, end_line: sliced.range.end_line },
    numbered: Boolean(numbered),
    text: sliced.text,
  };
}

function readBundle(relPath, startLine, endLine, numbered) {
  const relN = normalizeRel(relPath);
  if (!ALLOWED_BUNDLE_PREFIXES.some(function (p) { return relN === p || relN.startsWith(p); })) {
    throw new PackError('E_PATH_FORBIDDEN', 'path is outside the allowed bundle sections');
  }
  const resolved = safeFile(BUNDLE_ROOT, relN);
  const read = readText(resolved, 'bundle/' + relN);
  const sliced = sliceLines(read.text, startLine, endLine, Boolean(numbered));
  return {
    ok: true,
    path: 'bundle/' + relN,
    sha256: sha256Bytes(read.data),
    size: read.data.length,
    full_line_count: sliced.range.line_count,
    range: { start_line: sliced.range.start_line, end_line: sliced.range.end_line },
    numbered: Boolean(numbered),
    text: sliced.text,
  };
}

function headings(text) {
  const lines = splitLines(text);
  const heads = [];
  let inFence = false;
  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i];
    if (/^\s*(```|~~~)/.test(line)) {
      inFence = !inFence;
      continue;
    }
    if (inFence) {
      continue;
    }
    const m = /^(#{1,6})\s+(.+?)\s*$/.exec(line);
    if (m) {
      heads.push({ line: i + 1, level: m[1].length, text: m[2].trim() });
    }
  }
  for (let i = 0; i < heads.length; i += 1) {
    heads[i].end_line = i + 1 < heads.length ? heads[i + 1].line - 1 : lines.length;
  }
  return heads.slice(0, MAX_HEADINGS);
}

function referencedSkillFiles(entry, text) {
  const out = [];
  for (const f of entry.files) {
    if (f.path === entry.entry_file) {
      continue;
    }
    const rel = f.path;
    const parts = rel.split('/');
    const base = parts[parts.length - 1];
    if (text.indexOf(rel) !== -1 || (base.length > 3 && text.indexOf(base) !== -1)) {
      out.push({ path: rel, size: f.size, sha256: f.sha256, exists: true });
    }
  }
  return out.slice(0, MAX_TOKENS);
}

const TOKEN_RE = /(?:templates|scripts|assets|skills|references)[\/\\][A-Za-z0-9_.\/\\\-\u4e00-\u9fff]+/g;

function toolkitDependencies(toolkitRoot, text) {
  const found = new Map();
  const toolkitResolved = resolveDirectory(toolkitRoot);
  const re = new RegExp(TOKEN_RE.source, 'g');
  let m;
  while ((m = re.exec(text)) !== null) {
    const tok = m[0].replace(/\\/g, '/').replace(/[.,;:`'"）)】、。]+$/, '');
    if (tok.split('/').indexOf('..') !== -1) {
      continue;
    }
    const p = path.join.apply(path, [toolkitRoot].concat(tok.split('/')));
    let pr;
    try {
      pr = fs.realpathSync(p);
    } catch (err) {
      continue;
    }
    if (!isInside(toolkitResolved, pr)) {
      continue;
    }
    let st;
    try {
      st = fs.statSync(pr);
    } catch (err) {
      continue;
    }
    if (!st.isFile()) {
      continue;
    }
    const key = path.relative(toolkitResolved, pr).split(path.sep).join('/');
    if (!found.has(key)) {
      const data = fs.readFileSync(pr);
      found.set(key, {
        path: 'bundle/' + TOOLKIT_REL + '/' + key,
        toolkit_rel: key,
        size: data.length,
        sha256: sha256Bytes(data),
        exists: true,
      });
    }
    if (found.size >= MAX_TOKENS) {
      break;
    }
  }
  return Array.from(found.values());
}

function escapeRegExp(text) {
  return text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function referencedSkills(allSkills, skillId, text) {
  const out = [];
  const ids = Object.keys(allSkills).sort();
  for (const sid of ids) {
    if (sid === skillId) {
      continue;
    }
    const re = new RegExp('(?<![A-Za-z0-9_\\-])' + escapeRegExp(sid) + '(?![A-Za-z0-9_\\-])');
    if (re.test(text)) {
      const entry = allSkills[sid];
      out.push({
        skill: sid,
        kind: entry.kind,
        entry_path: entry.entry_path,
        sha256: entry.sha256,
        line_count: entry.line_count,
      });
    }
  }
  return out.slice(0, MAX_TOKENS);
}

function buildSkillGuide(skill) {
  if (typeof skill !== 'string' || !skill) {
    throw new PackError('E_ARGS', 'skill must be a non-empty string');
  }
  const smap = skillMap();
  const entry = smap[skill];
  if (!entry) {
    throw new PackError('E_SKILL_NOT_FOUND', 'unknown skill: ' + skill);
  }
  const entryAbs = path.join.apply(path, [BUNDLE_ROOT].concat(entry.entry_path.split('/')));
  const read = readText(entryAbs, entry.entry_path);
  const text = read.text;
  const heads = headings(text);
  const toolkitRoot = path.join.apply(path, [BUNDLE_ROOT].concat(TOOLKIT_REL.split('/')));
  const relatedDocPaths = RELATED_DOCS[skill] || [];
  const relatedDocs = [];
  for (const rel of relatedDocPaths) {
    const p = path.join.apply(path, [BUNDLE_ROOT].concat(rel.split('/')));
    if (isFile(p)) {
      const d = fs.readFileSync(p);
      const t = decodeUtf8Lenient(d);
      relatedDocs.push({
        path: 'bundle/' + rel,
        bundle_path: rel,
        sha256: sha256Bytes(d),
        size: d.length,
        line_count: t ? lineCount(t) : 0,
        title: (t ? firstHeading(t) : '') || stemOf(rel),
      });
    }
  }
  const files = entry.files.map(function (f) {
    return { path: f.path, size: f.size, sha256: f.sha256 };
  });
  return {
    ok: true,
    skill: skill,
    kind: entry.kind,
    name: entry.name,
    title: entry.title,
    version: entry.version,
    description: entry.description,
    original_entry: {
      path: 'bundle/' + entry.entry_path,
      bundle_path: entry.entry_path,
      sha256: entry.sha256,
      size: entry.size,
      line_count: entry.line_count,
      frontmatter_range: entry.frontmatter,
      read_with: {
        tool: 'read_skill',
        arguments: { skill: skill, path: entry.entry_file },
        cli: 'python3 -I bin/amazon-skills-cli read ' + skill,
      },
    },
    original_text_positions: {
      full_file: { start_line: 1, end_line: entry.line_count },
      frontmatter: entry.frontmatter,
      sections: heads,
    },
    skill_files: files,
    referenced_skill_files: referencedSkillFiles(entry, text),
    referenced_toolkit_dependencies: toolkitDependencies(toolkitRoot, text),
    referenced_skills: referencedSkills(smap, skill, text),
    related_docs: relatedDocs,
    guide_notice: GUIDE_NOTICE,
    next_steps_for_agent: [
      "1. Call read_skill for this skill's entry file and read the original text in full before acting.",
      '2. Use read_skill with relative paths (listed in skill_files / referenced_skill_files) for dependencies actually needed.',
      '3. Use read_bundle for shared templates/scripts/assets or the docs in related_docs when the original text points to them.',
      '4. Cite the original path, sha256 and line range you used; do not invent rules absent from the original text.',
      "5. Stop at every original pause/gate and wait for the user's decision; do not start business actions the user did not request.",
    ],
  };
}

function rejectExtra(args, allowed) {
  const extra = Object.keys(args).filter(function (k) { return !allowed.has(k); }).sort();
  if (extra.length) {
    throw new PackError('E_ARGS', 'unknown argument(s): ' + extra.join(', '));
  }
}

function dispatchTool(name, argumentsArg) {
  let args = argumentsArg;
  if (args === null || args === undefined) {
    args = {};
  } else if (Array.isArray(args) && args.length === 0) {
    args = {};
  }
  if (typeof args !== 'object' || Array.isArray(args)) {
    throw new PackError('E_ARGS', 'arguments must be an object');
  }
  if (name === 'list_skills') {
    rejectExtra(args, new Set());
    return listSkills();
  }
  if (name === 'read_skill') {
    rejectExtra(args, new Set(['skill', 'path', 'start_line', 'end_line', 'numbered']));
    if (!Object.prototype.hasOwnProperty.call(args, 'skill')) {
      throw new PackError('E_ARGS', 'missing required argument: skill');
    }
    return readSkill(
      args.skill,
      args.path,
      args.start_line,
      args.end_line,
      Boolean(args.numbered)
    );
  }
  if (name === 'build_skill_guide') {
    rejectExtra(args, new Set(['skill']));
    if (!Object.prototype.hasOwnProperty.call(args, 'skill')) {
      throw new PackError('E_ARGS', 'missing required argument: skill');
    }
    return buildSkillGuide(args.skill);
  }
  if (name === 'read_bundle') {
    rejectExtra(args, new Set(['path', 'start_line', 'end_line', 'numbered']));
    if (!Object.prototype.hasOwnProperty.call(args, 'path')) {
      throw new PackError('E_ARGS', 'missing required argument: path');
    }
    return readBundle(args.path, args.start_line, args.end_line, Boolean(args.numbered));
  }
  throw new PackError('E_UNKNOWN_TOOL', 'unknown tool: ' + name);
}

const TOOLS = [
  {
    name: 'list_skills',
    description:
      'List the 28 original SKILL.md skills, the _keyword_system_contract directory and the bundled ' +
      'usage docs/口令台/blank templates, with path, SHA-256 and line counts. Read-only.',
    inputSchema: { type: 'object', properties: {}, additionalProperties: false },
  },
  {
    name: 'read_skill',
    description:
      "Read a skill's original SKILL.md or one of its relative dependency files on demand. " +
      'Returns exact UTF-8 text plus path, SHA-256 and line count; optional line range and line numbers. Read-only.',
    inputSchema: {
      type: 'object',
      properties: {
        skill: { type: 'string', description: 'Skill id, e.g. codex-amazon-salon-quickstart' },
        path: { type: 'string', description: 'Relative path inside the skill directory; defaults to SKILL.md' },
        start_line: { type: 'integer', minimum: 1 },
        end_line: { type: 'integer', minimum: 1 },
        numbered: { type: 'boolean', default: false },
      },
      required: ['skill'],
      additionalProperties: false,
    },
  },
  {
    name: 'build_skill_guide',
    description:
      'Build a navigation guide for a skill: original entry path/SHA-256, frontmatter range, heading line ' +
      'ranges, relative dependencies and related original docs. It only indexes original text and does not ' +
      "replace the skill's rules.",
    inputSchema: {
      type: 'object',
      properties: { skill: { type: 'string', description: 'Skill id' } },
      required: ['skill'],
      additionalProperties: false,
    },
  },
  {
    name: 'read_bundle',
    description:
      'Read a bundled usage document, prompt (口令台), blank enterprise template, install guide or shared ' +
      'toolkit template/script/reference by bundle-relative path. Read-only; restricted to bundle sections.',
    inputSchema: {
      type: 'object',
      properties: {
        path: {
          type: 'string',
          description: 'Path relative to bundle/, e.g. 03_口令台/00_口令台_总目录.md',
        },
        start_line: { type: 'integer', minimum: 1 },
        end_line: { type: 'integer', minimum: 1 },
        numbered: { type: 'boolean', default: false },
      },
      required: ['path'],
      additionalProperties: false,
    },
  },
];

const SERVER_NAME = 'amazon-skills-pack';
const SUPPORTED_PROTOCOLS = ['2025-06-18', '2025-03-26', '2024-11-05'];

function writeMessage(payload) {
  const data = JSON.stringify(payload) + '\n';
  process.stdout.write(Buffer.from(data, 'utf8'));
}

function resultMessage(reqId, result) {
  writeMessage({ jsonrpc: '2.0', id: reqId, result: result });
}

function errorMessage(reqId, code, message) {
  writeMessage({ jsonrpc: '2.0', id: reqId, error: { code: code, message: message } });
}

function handleMessage(message) {
  if (message && Object.prototype.hasOwnProperty.call(message, '__parse_error__')) {
    errorMessage(null, -32700, 'Parse error');
    return;
  }
  if (!message || typeof message !== 'object' || Array.isArray(message) || message.jsonrpc !== '2.0') {
    errorMessage(null, -32600, 'Invalid Request');
    return;
  }
  const method = message.method;
  const reqId = message.id;
  const hasId = Object.prototype.hasOwnProperty.call(message, 'id');
  let params = message.params;
  if (params === undefined || params === null) {
    params = {};
  } else if (!params) {
    params = {};
  }

  if (typeof method !== 'string') {
    if (hasId) {
      errorMessage(reqId, -32600, 'Invalid Request');
    }
    return;
  }

  if (method === 'notifications/initialized' || method.startsWith('notifications/')) {
    return;
  }
  if (method === 'initialize') {
    const requested = params && typeof params === 'object' && !Array.isArray(params) ? params.protocolVersion : null;
    const version = SUPPORTED_PROTOCOLS.indexOf(requested) !== -1 ? requested : '2025-06-18';
    resultMessage(reqId, {
      protocolVersion: version,
      capabilities: { tools: { listChanged: false } },
      serverInfo: { name: SERVER_NAME, version: pluginVersion() },
      instructions:
        'Read-only access to the original bundled Codex 亚马逊实战 skills (28 SKILL.md + ' +
        '_keyword_system_contract), 口令台, 总说明 and blank enterprise templates. ' +
        'Use list_skills, build_skill_guide, then read_skill to load the original SKILL.md text. ' +
        "This server never replaces the skill's own rules or executes bundled scripts.",
    });
    return;
  }
  if (method === 'ping') {
    if (hasId) {
      resultMessage(reqId, {});
    }
    return;
  }
  if (method === 'tools/list') {
    if (hasId) {
      resultMessage(reqId, { tools: TOOLS });
    }
    return;
  }
  if (method === 'tools/call') {
    if (!hasId) {
      return;
    }
    if (!params || typeof params !== 'object' || Array.isArray(params)) {
      errorMessage(reqId, -32602, 'Invalid params');
      return;
    }
    const name = params.name;
    const toolArgs = params.arguments === undefined ? {} : params.arguments;
    if (typeof name !== 'string' || !toolArgs || typeof toolArgs !== 'object' || Array.isArray(toolArgs)) {
      errorMessage(reqId, -32602, 'Invalid params');
      return;
    }
    try {
      const result = dispatchTool(name, toolArgs);
      resultMessage(reqId, {
        content: [{ type: 'text', text: JSON.stringify(result) }],
        isError: false,
      });
    } catch (err) {
      if (err instanceof PackError) {
        resultMessage(reqId, {
          content: [{ type: 'text', text: JSON.stringify(err.asDict()) }],
          isError: true,
        });
      } else {
        const nameOf = err && err.name ? err.name : 'Error';
        const errorObj = {
          ok: false,
          error: { code: 'E_INTERNAL', message: 'internal error: ' + nameOf },
        };
        resultMessage(reqId, {
          content: [{ type: 'text', text: JSON.stringify(errorObj) }],
          isError: true,
        });
      }
    }
    return;
  }
  if (hasId) {
    errorMessage(reqId, -32601, 'Method not found: ' + method);
  }
}

class StdinBuffer {
  constructor(stream) {
    this.stream = stream;
    this.buf = Buffer.alloc(0);
    this.ended = false;
    this.error = null;
    this.waiters = [];
    stream.on('data', (chunk) => {
      this.buf = Buffer.concat([this.buf, chunk]);
      this.notify();
    });
    stream.on('end', () => {
      this.ended = true;
      this.notify();
    });
    stream.on('error', (err) => {
      this.error = err;
      this.notify();
    });
  }

  notify() {
    const waiters = this.waiters;
    this.waiters = [];
    for (const waiter of waiters) {
      waiter();
    }
  }

  wait() {
    if (this.error) {
      return Promise.reject(this.error);
    }
    return new Promise((resolve) => {
      this.waiters.push(resolve);
    });
  }

  async readLine() {
    for (;;) {
      const idx = this.buf.indexOf(0x0a);
      if (idx !== -1) {
        const line = this.buf.slice(0, idx + 1);
        this.buf = this.buf.slice(idx + 1);
        return line;
      }
      if (this.ended) {
        if (this.buf.length === 0) {
          return null;
        }
        const line = this.buf;
        this.buf = Buffer.alloc(0);
        return line;
      }
      await this.wait();
    }
  }

  async readExact(n) {
    while (this.buf.length < n && !this.ended) {
      await this.wait();
    }
    const out = this.buf.slice(0, n);
    this.buf = this.buf.slice(out.length);
    return out;
  }
}

function parseJsonUtf8(buf) {
  let text;
  try {
    text = new util.TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(buf);
  } catch (err) {
    return { __parse_error__: 'invalid JSON: invalid UTF-8' };
  }
  try {
    return JSON.parse(text);
  } catch (err) {
    return { __parse_error__: 'invalid JSON: ' + err.message };
  }
}

async function readMessage(reader) {
  for (;;) {
    const line = await reader.readLine();
    if (line === null) {
      return null;
    }
    let lineText;
    try {
      lineText = line.toString('utf8');
    } catch (err) {
      return { __parse_error__: 'invalid UTF-8' };
    }
    if (lineText.trim() === '') {
      continue;
    }
    if (lineText.toLowerCase().startsWith('content-length:')) {
      let length;
      try {
        length = parseInt(lineText.split(':').slice(1).join(':').trim(), 10);
      } catch (err) {
        length = NaN;
      }
      if (!Number.isFinite(length) || length < 0) {
        return { __parse_error__: 'invalid Content-Length' };
      }
      for (;;) {
        const h = await reader.readLine();
        if (h === null) {
          break;
        }
        if (h.toString('utf8') === '\r\n' || h.toString('utf8') === '\n' || h.toString('utf8').trim() === '') {
          break;
        }
      }
      const body = await reader.readExact(length);
      return parseJsonUtf8(body);
    }
    return parseJsonUtf8(line);
  }
}

async function main() {
  const reader = new StdinBuffer(process.stdin);
  for (;;) {
    const message = await readMessage(reader);
    if (message === null) {
      return 0;
    }
    handleMessage(message);
  }
}

if (require.main === module) {
  main().then(function (code) {
    process.exitCode = code || 0;
  }, function (err) {
    if (err && err.code === 'EPIPE') {
      process.exitCode = 0;
      return;
    }
    process.stderr.write('amazon-skills-pack MCP: ' + (err && err.message ? err.message : String(err)) + '\n');
    process.exitCode = 1;
  });
}

module.exports = {
  PackError: PackError,
  TOOLS: TOOLS,
  dispatchTool: dispatchTool,
  listSkills: listSkills,
  readSkill: readSkill,
  readBundle: readBundle,
  buildSkillGuide: buildSkillGuide,
  pluginVersion: pluginVersion,
  main: main,
  handleMessage: handleMessage,
  splitLines: splitLines,
};
