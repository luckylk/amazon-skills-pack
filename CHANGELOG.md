# Changelog

## 0.2.1 (2026-12-31) — 跨平台兼容修复

### 修复

- **MCP 启动命令不再写死 `python3`**：`orca-plugin.json` 的 `contributes.mcpServers[0]` 从 `command: "python3", args: ["-I","-B","-c", …]` 改为 `command: "node", args: ["-e", "<内嵌 Node 引导>"]`。Windows 通常没有 `python3`（只有 `python` 或 `py -3`），旧配置会被 Orca `prepareMcpCommandLaunch` 判为 `McpCommandNotFoundError` / `not_found`。
- **新增 Node.js 只读 MCP 服务 `mcp/server.js`**：纯 Node 标准库实现 `list_skills` / `build_skill_guide` / `read_skill` / `read_bundle`，与 `mcp/server.py` 输出逐字段一致（`tests/test_cross_platform.py` 对比验证），MCP 不再依赖 Python。
- **跨平台插件目录探测**：新增 `mcp/bootstrap.js`（内嵌 manifest）并同步修复 `mcp/bootstrap.py`，覆盖：
  - Windows：`%APPDATA%\orca`、`%APPDATA%\Orca`、`%LOCALAPPDATA%\orca`、`%LOCALAPPDATA%\Orca`、`%USERPROFILE%\AppData\Roaming\orca`、`~/.orca`；
  - macOS：`~/Library/Application Support/orca`、`~/Library/Application Support/Orca`；
  - Linux：`$XDG_CONFIG_HOME/orca`、`~/.config/orca`、`~/.config/Orca`；
  - 以及 `ORCA_USER_DATA_PATH`（Orca 结构化会话保留）与 `ORCA_AMAZON_SKILLS_PLUGIN_DIR` 覆盖；支持 `<plugins>/<key>/current` 指针与内容哈希目录。
- **缺少依赖的可操作诊断**：引导脚本、`bin/run-mcp-server`、`bin/prepare-trial.sh`、`bot/make-bot-message.sh` 找不到运行时或插件目录时输出中英文说明、已查找路径与修复步骤；无运行时退出码 127，找不到插件退出码 2。
- **UTF-8 强制输出**：Python CLI/MCP/校验/构建脚本在 Windows 上强制 UTF-8 + LF（`reconfigure` / 二进制写），避免 cp936/cp1252 破坏中文 JSON；Node 侧显式 UTF-8 字节写；读取原版文件严格 UTF-8 校验并保留 BOM 语义。
- **Shell/启动器跨平台**：`bin/run-mcp-server`、`bin/prepare-trial.sh`、`bot/make-bot-message.sh` 从 bash 改为 POSIX `sh`（不依赖 `BASH_SOURCE`、`dirname`、`/tmp`，支持含空格/中文路径），按 `node` → `python3` → `python` → `py -3` 探测并校验最低版本（Node 12+ / Python 3.8+）；新增 Windows `.cmd` 包装（`bin/_runtime.cmd`、`bin/run-mcp-server.cmd`、`bin/prepare-trial.cmd`、`bin/verify-bundle.cmd`、`bin/amazon-skills-cli.cmd`、`bot/make-bot-message.cmd`）。
- **消除 `python3` 硬编码**：`bin/prepare_trial.py` 生成的 `mcp/claude-mcp-config.json` 改为优先 `node + mcp/server.js`，否则使用当前 Python 解释器 + `mcp/server.py`；worker spec/委派消息模板改用 `__CLI_CMD__`（由 `prepare_trial`/`entrypack` 注入本机实际命令）。
- **新增 Node 版工具**：`bin/amazon-skills-cli.js`（只读命令无需 Python；S2 子命令有 Python 时自动委托，无 Python 时报 `E_PYTHON_REQUIRED`）、`bin/verify-bundle.js`、`bin/prepare_trial.js`。
- **`bin/repack-release.py`**：在缺少 Unix 可执行位的平台（Windows）上也能按脚本后缀/shebang 正确写入 0755 权限；输出强制 UTF-8。
- **维护脚本**：新增 `bin/build-embed.py`（由 `mcp/bootstrap.js` 生成/校验内嵌 loader）与 `bin/export-github.py`（可复现导出到发布目录，校验 bundle 哈希、内嵌一致性与私有路径）。

### 兼容性

- 保留 0.2.0 已发布行为：4 个只读 MCP 工具、`bin/amazon-skills-cli` 0.2.0 子命令、`lib/skillpack.py`/`lib/entrypack.py` 逻辑、`orca-plugin.json` 的 `execution: declarative` 与 `engines.orca >= 1.4.326`、`bundle/` 263 个原版文件逐字节不变（`verify-bundle` 263/263）。
- `mcp/server.py`、`mcp/bootstrap.py` 仍保留，可用于 Python 环境/手动 MCP 配置。
- 版本号更新：`orca-plugin.json`、`manifest/VERSION.json`、`mcp/server.py` 动态版本、MCP `serverInfo.version`、CLI `package.version` 均为 `0.2.1`。
- 仅机器验证范围：Linux 本机实测（Python 3.12.13、Node 24.24.0）；Windows/macOS 行为通过纯函数路径/平台模拟、临时目录布局、`.cmd` 静态检查与单元测试覆盖；未在真实 Windows/macOS 主机上运行。

## 0.2.0 (2026-12-31)

- 只读本地 JSON 兼容增量（狗131 历史 SIF 单源 S2 一条链）：`entry/chains.json`、`lib/entrypack.py`、`bin/amazon-skills-cli` 子命令 `chains/select/pending/decide/resume/reports/report-read`、S2 Bot 模板/委派消息与中文试用说明。
- 0.1.0 的只读打包、CLI/MCP 4 工具、`verify-bundle.py`、`prepare_trial.py`、`repack-release.py` 与 `bundle/` 263 文件保持不变。

## 0.1.0 (2026-12-30)

- 首个无界面 Orca 插件：原样打包原版学员包 263 文件（28 `SKILL.md` + `_keyword_system_contract` + 资料/模板/字体），只读 stdio MCP + 同源 Python CLI、哈希校验与试用手册。
