#!/usr/bin/env node
'use strict';

/*
 * Locate this plugin folder without hardcoding machine paths, then start
 * mcp/server.js. Embedded (zlib+base64) into orca-plugin.json as
 * `node -e "<loader>"` so the manifest needs no platform-specific command,
 * no Python, and no absolute path.
 *
 * Orca's `contributes.mcpServers` copies command/args/env literally and does
 * not substitute a plugin-root variable (verified in Orca 1.4.326:
 * plugin-mcp-server-contribution.js + mcp-command-launch.js). A folder or Git
 * plugin is installed under the Orca user-data directory as
 * `<userData>/plugins/<pluginKey>/<contentHash>/` with a `current` pointer file.
 *
 * User-data locations resolved by Orca/Electron:
 *   Windows: %APPDATA%\orca (fallback %USERPROFILE%\AppData\Roaming\orca, %LOCALAPPDATA%\orca)
 *   macOS:   ~/Library/Application Support/orca
 *   Linux:   $XDG_CONFIG_HOME/orca or ~/.config/orca
 * ORCA_USER_DATA_PATH (set by Orca for agent sessions) and
 * ORCA_AMAZON_SKILLS_PLUGIN_DIR (development/trial override) are honored too.
 */

const fs = require('fs');
const path = require('path');
const os = require('os');

const PLUGIN_ID = 'amazon-skills-pack';
const LEGACY_PLUGIN_ID = 'local.amazon-skills-pack';

function envGet(env, name, platform) {
  if (Object.prototype.hasOwnProperty.call(env, name) && env[name] !== undefined) {
    return env[name];
  }
  if (platform === 'win32') {
    const lower = name.toLowerCase();
    for (const key of Object.keys(env)) {
      if (key.toLowerCase() === lower) {
        return env[key];
      }
    }
  }
  return undefined;
}

function homeDir(platform, env, home) {
  if (home) {
    return home;
  }
  if (platform === 'win32') {
    const profile = envGet(env, 'USERPROFILE', platform);
    if (profile) {
      return profile;
    }
  }
  const homeEnv = envGet(env, 'HOME', platform);
  if (homeEnv) {
    return homeEnv;
  }
  return os.homedir();
}

function userDataDirs(platform, env, home) {
  const plat = platform || process.platform;
  const environment = env || process.env;
  const homePath = homeDir(plat, environment, home);
  const pjoin = plat === 'win32' ? path.win32.join : path.posix.join;
  const dirs = [];
  const add = function (value) {
    if (value && dirs.indexOf(value) === -1) {
      dirs.push(value);
    }
  };
  // Orca sets ORCA_USER_DATA_PATH for agent sessions; structured sessions keep it.
  add(envGet(environment, 'ORCA_USER_DATA_PATH', plat));
  if (plat === 'win32') {
    const appData = envGet(environment, 'APPDATA', plat) || pjoin(homePath, 'AppData', 'Roaming');
    const localAppData = envGet(environment, 'LOCALAPPDATA', plat) || pjoin(homePath, 'AppData', 'Local');
    add(pjoin(appData, 'orca'));
    add(pjoin(appData, 'Orca'));
    add(pjoin(localAppData, 'orca'));
    add(pjoin(localAppData, 'Orca'));
    add(pjoin(homePath, '.orca'));
  } else if (plat === 'darwin') {
    add(pjoin(homePath, 'Library', 'Application Support', 'orca'));
    add(pjoin(homePath, 'Library', 'Application Support', 'Orca'));
  } else {
    const xdg = envGet(environment, 'XDG_CONFIG_HOME', plat);
    if (xdg) {
      add(pjoin(xdg, 'orca'));
      add(pjoin(xdg, 'Orca'));
    }
    add(pjoin(homePath, '.config', 'orca'));
    add(pjoin(homePath, '.config', 'Orca'));
    add(pjoin(homePath, '.orca'));
  }
  return dirs;
}

function pluginSearchDirs(platform, env, home, extraCandidates) {
  const plat = platform || process.platform;
  const environment = env || process.env;
  const dirs = [];
  const add = function (value) {
    if (value && dirs.indexOf(value) === -1) {
      dirs.push(value);
    }
  };
  const explicit = envGet(environment, 'ORCA_AMAZON_SKILLS_PLUGIN_DIR', plat);
  if (explicit) {
    add(explicit);
  }
  for (const userData of userDataDirs(plat, environment, home)) {
    add(path.join(userData, 'plugins'));
  }
  if (extraCandidates) {
    for (const candidate of extraCandidates) {
      add(candidate);
    }
  }
  return dirs;
}

function readManifestId(candidate) {
  try {
    const manifestPath = path.join(candidate, 'orca-plugin.json');
    const data = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
    if (data && typeof data === 'object' && data.id === PLUGIN_ID) {
      return true;
    }
  } catch (err) {
    // not a plugin folder
  }
  return false;
}

function candidateIsPlugin(candidate) {
  if (!candidate || !readManifestId(candidate)) {
    return false;
  }
  try {
    return fs.statSync(path.join(candidate, 'mcp', 'server.js')).isFile();
  } catch (err) {
    return false;
  }
}

function listSubdirs(dir) {
  try {
    return fs.readdirSync(dir, { withFileTypes: true })
      .filter(function (entry) { return entry.isDirectory(); })
      .map(function (entry) { return entry.name; })
      .sort()
      .reverse();
  } catch (err) {
    return [];
  }
}

function pluginCandidatesFromRoot(pluginsDir) {
  const candidates = [];
  const add = function (value) {
    if (value && candidates.indexOf(value) === -1) {
      candidates.push(value);
    }
  };
  add(pluginsDir);
  const keys = listSubdirs(pluginsDir);
  for (const key of keys) {
    const keyDir = path.join(pluginsDir, key);
    add(keyDir);
    // `current` is normally a file containing the content hash; tolerate a
    // directory/symlink named `current` too.
    const currentPath = path.join(keyDir, 'current');
    try {
      const currentStat = fs.statSync(currentPath);
      if (currentStat.isDirectory()) {
        add(currentPath);
      } else {
        const pointer = fs.readFileSync(currentPath, 'utf8').trim();
        if (pointer) {
          add(path.join(keyDir, pointer));
        }
      }
    } catch (err) {
      // no current pointer
    }
    for (const sub of listSubdirs(keyDir)) {
      add(path.join(keyDir, sub));
    }
  }
  return candidates;
}

function findPluginRoot(options) {
  const opts = options || {};
  const plat = opts.platform || process.platform;
  const env = opts.env || process.env;
  const home = opts.home;
  const extra = [];
  // Direct development/trial invocation (`node mcp/bootstrap.js`).
  if (opts.scriptDir) {
    extra.push(path.resolve(opts.scriptDir, '..'));
  } else if (typeof __dirname === 'string' && path.basename(path.resolve(__dirname)) === 'mcp') {
    extra.push(path.resolve(__dirname, '..'));
  }
  if (opts.cwd) {
    extra.push(opts.cwd);
  } else if (typeof process.cwd === 'function') {
    extra.push(process.cwd());
  }
  const searchDirs = pluginSearchDirs(plat, env, home, extra);
  const checked = [];
  for (const dir of searchDirs) {
    const candidates = [];
    // An explicit override or dev folder is a plugin folder itself.
    if (candidateIsPlugin(dir)) {
      return { root: dir, searched: searchDirs, checked: checked };
    }
    checked.push(dir);
    let stat;
    try {
      stat = fs.statSync(dir);
    } catch (err) {
      continue;
    }
    if (!stat.isDirectory()) {
      continue;
    }
    // Treat each search dir as a plugins container when it has subdirectories.
    const asContainer = pluginCandidatesFromRoot(dir);
    for (const candidate of asContainer) {
      if (candidates.indexOf(candidate) === -1) {
        candidates.push(candidate);
      }
    }
    for (const candidate of candidates) {
      if (candidateIsPlugin(candidate)) {
        return { root: candidate, searched: searchDirs, checked: checked };
      }
    }
  }
  return { root: null, searched: searchDirs, checked: checked };
}

function missingRootMessage(searched) {
  const lines = [
    'amazon-skills-pack MCP: plugin folder not found (mcp/server.js missing).',
    '  中文：未找到 amazon-skills-pack 插件目录（缺少 mcp/server.js）。',
    '  Fix / 解决方法:',
    '    1) In Orca: Settings -> Plugins -> install/enable amazon-skills-pack, then restart the agent/MCP connection.',
    '       在 Orca 中安装/启用 amazon-skills-pack 插件后，重新连接 MCP 或新开会话。',
    '    2) Local checkout/trial folder: set ORCA_AMAZON_SKILLS_PLUGIN_DIR to the folder that contains orca-plugin.json.',
    '       直接使用解压目录/源码目录时，设置环境变量 ORCA_AMAZON_SKILLS_PLUGIN_DIR 指向含 orca-plugin.json 的目录。',
    '  Searched / 已查找:',
  ];
  for (const dir of searched) {
    lines.push('    - ' + dir);
  }
  return lines.join('\n') + '\n';
}

function main() {
  const found = findPluginRoot({});
  if (!found.root) {
    process.stderr.write(missingRootMessage(found.searched));
    process.exitCode = 2;
    return Promise.resolve(2);
  }
  const serverPath = path.join(found.root, 'mcp', 'server.js');
  const server = require(serverPath);
  if (!server || typeof server.main !== 'function') {
    process.stderr.write('amazon-skills-pack MCP: ' + serverPath + ' does not export main()\n');
    process.exitCode = 1;
    return Promise.resolve(1);
  }
  return Promise.resolve(server.main()).then(function (code) {
    if (typeof code === 'number') {
      process.exitCode = code;
    }
    return code;
  });
}

if (require.main === module || (typeof require.main === 'undefined' && !module.parent)) {
  main().then(function (code) {
    if (typeof code === 'number') {
      process.exitCode = code;
    }
  }, function (err) {
    if (err && err.code === 'EPIPE') {
      process.exitCode = 0;
      return;
    }
    process.stderr.write(
      'amazon-skills-pack MCP: failed to start: ' + (err && err.message ? err.message : String(err)) + '\n'
    );
    process.exitCode = 1;
  });
}

module.exports = {
  PLUGIN_ID: PLUGIN_ID,
  envGet: envGet,
  userDataDirs: userDataDirs,
  pluginSearchDirs: pluginSearchDirs,
  findPluginRoot: findPluginRoot,
  missingRootMessage: missingRootMessage,
  candidateIsPlugin: candidateIsPlugin,
  main: main,
};
