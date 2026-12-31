#!/usr/bin/env node
'use strict';

/* Prepare local trial files (bot specs, Bot copyable messages, Claude MCP config).
 * Node.js port of bin/prepare_trial.py: works on Windows without Python.
 * Only writes generated helper files under bot/ and mcp/; never modifies bundle/.
 */

const fs = require('fs');
const path = require('path');
const verifyBundle = require(path.join(__dirname, 'verify-bundle.js'));

const ROOT = path.resolve(__dirname, '..');

function posixPath(p) {
  return p.split(path.sep).join('/');
}

function readUtf8(filePath) {
  return fs.readFileSync(filePath, 'utf8');
}

function writeUtf8(filePath, text) {
  fs.writeFileSync(filePath, Buffer.from(text, 'utf8'));
}

function cliCommand() {
  const cli = posixPath(path.join(ROOT, 'bin', 'amazon-skills-cli.js'));
  const pathKey = Object.prototype.hasOwnProperty.call(process.env, 'PATH') ? 'PATH' : 'Path';
  const dirs = String(process.env[pathKey] || '').split(path.delimiter);
  const nodeDir = path.dirname(process.execPath);
  const onPath = dirs.some(function (dir) {
    return path.resolve(dir) === path.resolve(nodeDir);
  });
  const nodeCmd = onPath ? 'node' : '"' + posixPath(process.execPath) + '"';
  return nodeCmd + ' "' + cli + '"';
}

function render(template, mapping) {
  let out = template;
  for (const key of Object.keys(mapping)) {
    out = out.split(key).join(mapping[key]);
  }
  return out;
}

function main() {
  const args = process.argv.slice(2);
  let quiet = false;
  for (const arg of args) {
    if (arg === '--quiet') {
      quiet = true;
    } else if (arg === '--help' || arg === '-h') {
      process.stdout.write('usage: prepare_trial.js [--quiet]\n');
      return 0;
    } else {
      process.stderr.write('unrecognized argument: ' + arg + '\n');
      return 2;
    }
  }
  const result = verifyBundle.verify();
  if (!result.ok) {
    process.stderr.write(Buffer.from(JSON.stringify(result, null, 2) + '\n', 'utf8'));
    return 1;
  }
  const root = String(ROOT);
  const mapping = { __TRIAL_DIR__: root, __CLI_CMD__: cliCommand() };
  const botDir = path.join(ROOT, 'bot');
  const mcpDir = path.join(ROOT, 'mcp');
  for (const mode of ['start', 'liuwen']) {
    const tplPath = path.join(botDir, 'claude-worker-spec-' + mode + '.template.txt');
    if (!fs.existsSync(tplPath)) {
      process.stderr.write('missing template: ' + tplPath + '\n');
      return 1;
    }
    const rendered = render(readUtf8(tplPath), mapping);
    writeUtf8(path.join(botDir, 'claude-worker-spec-' + mode + '.txt'), rendered);
    const msgTpl = path.join(botDir, 'bot-message-' + mode + '.template.txt');
    if (fs.existsSync(msgTpl)) {
      writeUtf8(path.join(botDir, 'bot-message-' + mode + '.txt'), render(readUtf8(msgTpl), mapping));
    }
  }
  writeUtf8(path.join(botDir, 'claude-worker-spec.txt'), readUtf8(path.join(botDir, 'claude-worker-spec-start.txt')));
  writeUtf8(path.join(botDir, 'bot-message.txt'), readUtf8(path.join(botDir, 'bot-message-start.txt')));
  const serverJs = path.join(mcpDir, 'server.js');
  if (!fs.existsSync(serverJs)) {
    process.stderr.write('missing MCP server: ' + serverJs + '\n');
    return 1;
  }
  const mcpConfig = {
    mcpServers: {
      'amazon-practical-skills': { command: process.execPath, args: [serverJs] },
    },
  };
  writeUtf8(path.join(mcpDir, 'claude-mcp-config.json'), JSON.stringify(mcpConfig, null, 2) + '\n');
  if (!quiet) {
    process.stdout.write(Buffer.from(JSON.stringify({
      ok: true,
      trial_dir: root,
      bundle_verified: true,
      bundle_files: result.matched,
      skill_md_count: result.skill_md_count,
      generated: [
        'bot/claude-worker-spec-start.txt',
        'bot/claude-worker-spec-liuwen.txt',
        'bot/claude-worker-spec.txt',
        'bot/bot-message-start.txt',
        'bot/bot-message-liuwen.txt',
        'bot/bot-message.txt',
        'mcp/claude-mcp-config.json',
      ],
    }, null, 2) + '\n', 'utf8'));
  }
  return 0;
}

if (require.main === module) {
  try {
    process.exitCode = main();
  } catch (err) {
    process.stderr.write('prepare_trial.js: ' + (err && err.message ? err.message : String(err)) + '\n');
    process.exitCode = 1;
  }
}

module.exports = { main: main };
