#!/usr/bin/env node
'use strict';

/* Verify every bundled file against manifest/BUNDLE_SHA256.txt (read-only, Node port). */

const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

const ROOT = path.resolve(__dirname, '..');
const BUNDLE = path.join(ROOT, 'bundle');
const MANIFEST = path.join(ROOT, 'manifest', 'BUNDLE_SHA256.txt');

function sha256File(filePath) {
  return crypto.createHash('sha256').update(fs.readFileSync(filePath)).digest('hex');
}

function walkFiles(dir, out, errors) {
  let entries;
  try {
    entries = fs.readdirSync(dir, { withFileTypes: true });
  } catch (err) {
    return;
  }
  for (const entry of entries) {
    const p = path.join(dir, entry.name);
    let st;
    try {
      st = fs.lstatSync(p);
    } catch (err) {
      continue;
    }
    if (st.isSymbolicLink()) {
      errors.push('symlink not allowed: ' + path.relative(ROOT, p).split(path.sep).join('/'));
      continue;
    }
    if (st.isDirectory()) {
      walkFiles(p, out, errors);
    } else if (st.isFile()) {
      out.push(path.relative(ROOT, p).split(path.sep).join('/'));
    }
  }
}

function verify() {
  const errors = [];
  const expected = {};
  const manifestText = fs.readFileSync(MANIFEST, 'utf8');
  const lines = manifestText.split(/\r\n|\n|\r/);
  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i];
    if (!line.trim()) {
      continue;
    }
    const idx = line.indexOf('  ');
    if (idx === -1) {
      errors.push('manifest line ' + (i + 1) + ': malformed');
      continue;
    }
    const digest = line.slice(0, idx);
    const rel = line.slice(idx + 2);
    if (!rel.startsWith('bundle/') || rel.split('/').indexOf('..') !== -1) {
      errors.push('manifest line ' + (i + 1) + ': path not under bundle/: ' + rel);
      continue;
    }
    expected[rel] = digest;
  }
  const actualList = [];
  walkFiles(BUNDLE, actualList, errors);
  actualList.sort();
  const actual = new Set(actualList);
  const expectedKeys = Object.keys(expected);
  const missing = expectedKeys.filter(function (rel) { return !actual.has(rel); }).sort();
  const extra = actualList.filter(function (rel) { return !Object.prototype.hasOwnProperty.call(expected, rel); }).sort();
  for (const rel of missing) {
    errors.push('missing: ' + rel);
  }
  for (const rel of extra) {
    errors.push('unexpected file in bundle: ' + rel);
  }
  const mismatched = [];
  for (const rel of expectedKeys.sort()) {
    if (!actual.has(rel)) {
      continue;
    }
    const got = sha256File(path.join(ROOT, rel));
    if (got !== expected[rel]) {
      mismatched.push(rel);
      errors.push('sha256 mismatch: ' + rel);
    }
  }
  const skillMdCount = actualList.filter(function (rel) { return path.posix.basename(rel) === 'SKILL.md'; }).length;
  const skillsDir = path.join(BUNDLE, '02_工具包', 'Codex亚马逊实战_工具包_2026-0822', 'Codex亚马逊实战_工具包', 'skills');
  let contractDirs = [];
  try {
    contractDirs = fs.readdirSync(skillsDir, { withFileTypes: true })
      .filter(function (entry) {
        if (!entry.isDirectory()) {
          return false;
        }
        const d = path.join(skillsDir, entry.name);
        return fs.existsSync(path.join(d, 'README.md')) && !fs.existsSync(path.join(d, 'SKILL.md'));
      })
      .map(function (entry) { return entry.name; })
      .sort();
  } catch (err) {
    contractDirs = [];
  }
  return {
    ok: errors.length === 0,
    bundle_root: 'bundle',
    expected_files: expectedKeys.length,
    actual_files: actualList.length,
    matched: expectedKeys.length - missing.length - mismatched.length,
    skill_md_count: skillMdCount,
    contract_dirs: contractDirs,
    errors: errors.slice(0, 50),
    error_count: errors.length,
  };
}

if (require.main === module) {
  const result = verify();
  process.stdout.write(Buffer.from(JSON.stringify(result, null, 2) + '\n', 'utf8'));
  process.exitCode = result.ok ? 0 : 1;
}

module.exports = { verify: verify, ROOT: ROOT };
