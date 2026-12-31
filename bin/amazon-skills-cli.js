#!/usr/bin/env node
'use strict';

/*
 * Cross-platform CLI entry (Node.js port of the read-only commands).
 *
 * Read-only commands run without Python:
 *   node bin/amazon-skills-cli.js list
 *   node bin/amazon-skills-cli.js guide <skill>
 *   node bin/amazon-skills-cli.js read <skill> [path] [--start N] [--end N] [--numbered]
 *   node bin/amazon-skills-cli.js bundle-read <rel> [--start N] [--end N] [--numbered]
 *
 * 0.2.0 local JSON commands (chains/select/pending/decide/resume/reports/
 * report-read) are implemented in the Python CLI; this wrapper delegates them
 * to python3/python/py -3 when available and prints an actionable error when no
 * Python 3.8+ interpreter is installed.
 */

const path = require('path');
const fs = require('fs');
const childProcess = require('child_process');

const PLUGIN_ROOT = path.resolve(__dirname, '..');
const server = require(path.join(PLUGIN_ROOT, 'mcp', 'server.js'));
const PackError = server.PackError;

function emit(obj, stream) {
  const target = stream || process.stdout;
  target.write(Buffer.from(JSON.stringify(obj, null, 2) + '\n', 'utf8'));
}

function parseIntStrict(raw, flag) {
  if (!/^[+-]?\d+$/.test(raw)) {
    throw new PackError('E_ARGS', 'argument ' + flag + ': invalid int value: ' + raw);
  }
  return parseInt(raw, 10);
}

function isPython3(cmd, prefixArgs) {
  const result = childProcess.spawnSync(
    cmd,
    (prefixArgs || []).concat(['-c', 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)']),
    { stdio: 'ignore' }
  );
  return result.status === 0;
}

function findPython() {
  const candidates = process.platform === 'win32'
    ? [['py', ['-3']], ['python', []], ['python3', []]]
    : [['python3', []], ['python', []]];
  for (const candidate of candidates) {
    const cmd = candidate[0];
    const prefix = candidate[1];
    if (isPython3(cmd, prefix)) {
      return { cmd: cmd, prefix: prefix };
    }
  }
  return null;
}

function delegateToPython(argv) {
  const python = findPython();
  if (!python) {
    throw new PackError(
      'E_PYTHON_REQUIRED',
      "command '" + argv[0] + "' needs Python 3.8+ (used by the 0.2.0 local JSON entry). " +
        'Install Python 3.8+ or use the read-only MCP/Node commands (list/guide/read/bundle-read). ' +
        '未找到 Python 3.8+：该 0.2.0 本地 JSON 子命令需要 Python 3.8+；可安装 Python，或使用只读 MCP 与 Node 命令。'
    );
  }
  const cli = path.join(__dirname, 'amazon-skills-cli');
  const args = python.prefix.concat(['-I', '-B', cli], argv);
  const result = childProcess.spawnSync(python.cmd, args, { stdio: 'inherit' });
  if (result.error) {
    throw new PackError('E_PYTHON_REQUIRED', 'failed to start ' + python.cmd + ': ' + result.error.message);
  }
  return result.status === null ? 1 : result.status;
}

function parseLineOptions(tokens) {
  const opts = { start_line: null, end_line: null, numbered: false, positional: [] };
  for (let i = 0; i < tokens.length; i += 1) {
    const tok = tokens[i];
    if (tok === '--numbered') {
      opts.numbered = true;
    } else if (tok === '--start' || tok === '--end') {
      if (i + 1 >= tokens.length) {
        throw new PackError('E_ARGS', 'argument ' + tok + ': expected one argument');
      }
      const value = parseIntStrict(tokens[i + 1], tok);
      if (tok === '--start') {
        opts.start_line = value;
      } else {
        opts.end_line = value;
      }
      i += 1;
    } else if (tok.startsWith('--start=') || tok.startsWith('--end=')) {
      const eq = tok.indexOf('=');
      const flag = tok.slice(0, eq);
      const value = parseIntStrict(tok.slice(eq + 1), flag);
      if (flag === '--start') {
        opts.start_line = value;
      } else {
        opts.end_line = value;
      }
    } else if (tok.startsWith('-')) {
      throw new PackError('E_ARGS', 'unrecognized argument: ' + tok);
    } else {
      opts.positional.push(tok);
    }
  }
  return opts;
}

function main(argv) {
  const args = argv || process.argv.slice(2);
  if (!args.length) {
    throw new PackError('E_ARGS', 'usage: amazon-skills-cli.js <list|guide|read|bundle-read|chains|select|pending|decide|resume|reports|report-read> ...');
  }
  const cmd = args[0];
  if (cmd === 'list') {
    return { value: server.listSkills() };
  }
  if (cmd === 'guide') {
    if (args.length !== 2) {
      throw new PackError('E_ARGS', 'usage: amazon-skills-cli.js guide <skill>');
    }
    return { value: server.buildSkillGuide(args[1]) };
  }
  if (cmd === 'read') {
    const parsed = parseLineOptions(args.slice(1));
    if (parsed.positional.length < 1 || parsed.positional.length > 2) {
      throw new PackError('E_ARGS', 'usage: amazon-skills-cli.js read <skill> [path] [--start N] [--end N] [--numbered]');
    }
    const skill = parsed.positional[0];
    const relPath = parsed.positional.length > 1 ? parsed.positional[1] : null;
    return {
      value: server.readSkill(skill, relPath, parsed.start_line, parsed.end_line, parsed.numbered),
    };
  }
  if (cmd === 'bundle-read') {
    const parsed = parseLineOptions(args.slice(1));
    if (parsed.positional.length !== 1) {
      throw new PackError('E_ARGS', 'usage: amazon-skills-cli.js bundle-read <path> [--start N] [--end N] [--numbered]');
    }
    return {
      value: server.readBundle(parsed.positional[0], parsed.start_line, parsed.end_line, parsed.numbered),
    };
  }
  if (['chains', 'select', 'pending', 'decide', 'resume', 'reports', 'report-read'].indexOf(cmd) !== -1) {
    return { delegated: true, status: delegateToPython(args) };
  }
  throw new PackError('E_ARGS', 'unknown command: ' + cmd);
}

if (require.main === module) {
  try {
    const out = main(process.argv.slice(2));
    if (out.delegated) {
      process.exitCode = out.status;
    } else {
      emit(out.value);
    }
  } catch (err) {
    if (err instanceof PackError) {
      emit(err.asDict(), process.stderr);
      process.exitCode = 2;
    } else {
      const msg = err && err.message ? err.message : String(err);
      emit({ ok: false, error: { code: 'E_INTERNAL', message: 'internal error: ' + msg } }, process.stderr);
      process.exitCode = 1;
    }
  }
}

module.exports = { main: main, findPython: findPython };
