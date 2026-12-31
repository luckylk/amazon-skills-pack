# 亚马逊实战原版 Skills 实战包（Orca 插件，0.2.1 跨平台修复，无界面）

本目录是独立、无界面的 Orca 插件，也是可直接解包试用的目录。它**原样打包**原版 Codex 亚马逊实战学员包的必要使用资料，并提供一个只读入口让 Bot / 执行代理真正读取原版 `SKILL.md` 原文与相对依赖；不包含任何自写业务决策程序，不改既有工作台/流水线/项目/审计文件，不联网、不发布。

> **0.2.1 跨平台修复摘要**：0.2.0 的 MCP 清单写死 `command: "python3"`，Windows 通常没有 `python3`，Orca 报 `python3 isn't installed on this computer`（`McpCommandNotFoundError` / `not_found`）。0.2.1 把随包只读 MCP 改为 **Node.js 零依赖实现**（`command: "node"` + 内嵌 Node 引导脚本 → `mcp/server.js`），**MCP 不再需要 Python**；引导脚本覆盖 Windows（`%APPDATA%` / `%LOCALAPPDATA%` / `%USERPROFILE%`）、macOS（`~/Library/Application Support/orca`）、Linux（`$XDG_CONFIG_HOME/orca` / `~/.config/orca`）与 `ORCA_USER_DATA_PATH`；脚本强制 UTF-8 输出并补齐 Windows `.cmd` 包装。0.2.0 的 4 个只读 MCP 工具、CLI 行为、只读边界与 `bundle/` 263 个原版文件保持不变。

## 目录

- `orca-plugin.json`：`manifestVersion: 2`、`execution: declarative`、无面板/无 worker、无 capabilities；声明一个本地 stdio MCP `amazon-practical-skills`（0.2.1 起 `command: "node"`、`args: ["-e", "<内嵌 Node bootstrap>"]`，无本机绝对路径）。
- `bundle/`：原版字节与相对布局（源包相对路径一一对应）：
  - `02_工具包/Codex亚马逊实战_工具包_2026-0822/Codex亚马逊实战_工具包/`：28 个 `SKILL.md`、`_keyword_system_contract`、`references/`、`scripts/`、`templates/`、`assets/`（字体）、原版可选 `选配_1688本地MCP/`、说明与检查脚本（241 文件）。
  - `00_先读我_学员包总说明.md`、`01_安装指引/`（2 个原版 HTML）、`03_口令台/`（5 份口令）、`05_企业资料_空白模板/`（14 个空白说明）。
  - 合计 263 个源文件，逐文件 SHA-256 见 `manifest/BUNDLE_SHA256.txt`；全部 515 个源文件的包含/排除映射见 `manifest/SOURCE_FILE_MAP.csv`。
- `lib/skillpack.py`：只读核心（发现、按需读取、执行指引索引、安全校验）；0.1.0 起保留，0.2.1 仅把版本号改为读取 `orca-plugin.json`（同一行为）。
- `lib/entrypack.py`（0.2.0 新增）：仅补必要本地 JSON 接口——读取 `entry/chains.json` 链路导航、经 `skillpack` 解析原版读件与原文停点行号、只读解析历史 run 的原 `workflow_state.yaml`/验收检查/`strategy_review.yaml`、在显式 `--store-dir` 下保存项目会话与用户明确答复记录、按项目查询/读取原 run 报告。不写原 run、不执行业务、不设阈值、不建第二套流程/状态机/数据库/Web 页面。0.2.1 仅让生成的 worker spec 使用当前解释器/Node 入口（`__CLI_CMD__`），不再写死 `python3`。
- `entry/chains.json`（0.2.0 新增）：唯一验证链路 `gou131-history-sif-s2` 的原文读取清单与停点锚句（仅导航，不复制规则）。
- `mcp/server.js`（0.2.1 新增，Manifest 实际入口）：**Node.js 只读 stdio MCP**（纯 Node 标准库，无第三方包，无网络/子进程/写文件），与 `mcp/server.py` 同源同功能，提供 4 个只读工具：
  - `list_skills`：列出 28 个原版 Skill、`_keyword_system_contract`、26 份使用资料及哈希/行数；
  - `build_skill_guide`：返回原版入口路径/SHA-256/行数、frontmatter 与章节行号范围、相对依赖、相关原版文档位置（只索引原文，不替代规则）；
  - `read_skill`：按需读取某个 Skill 的 `SKILL.md` 或技能内相对依赖（可指定行范围与行号）；
  - `read_bundle`：读取 `bundle/` 内允许区段的资料/模板/口令/安装说明（禁止跨出 bundle、绝对路径、`..`、符号链接、二进制）。
- `mcp/bootstrap.js`（0.2.1 新增）：Node 引导脚本；压缩后 base64 内嵌在 manifest 的 `node -e` 参数中，按 Windows/macOS/Linux 用户数据目录定位已安装插件（`<userData>/plugins/*/<contentHash>` 或 `current` 指针）后启动 `mcp/server.js`；支持 `ORCA_USER_DATA_PATH`、`ORCA_AMAZON_SKILLS_PLUGIN_DIR` 与本地目录兜底；找不到时输出中英文可操作诊断（列出已查找目录）。
- `mcp/bootstrap.py`（0.2.0；0.2.1 修复）：Python 引导脚本，保留供 Python 直接调用；0.2.1 同步跨平台插件目录探测与 UTF-8 输出。
- `mcp/server.py`（0.1.0 起保留）：Python 只读 stdio MCP，供 Python 环境/手动配置使用；0.2.1 修复 Windows 控制台编码（强制 UTF-8 字节输出与 LF），版本号读取清单。
- `bin/amazon-skills-cli`：与 MCP 同源的只读 CLI（`list`/`guide`/`read`/`bundle-read`），需要 Python 3.8+；0.2.0 追加本地 JSON 子命令：`chains`、`select`、`pending`、`decide`、`resume`、`reports`、`report-read`。0.2.1 修复 Windows stdout/stderr UTF-8；用法见下。
- `bin/amazon-skills-cli.js`（0.2.1 新增）：**Node.js CLI**，无需 Python 即可运行 `list`/`guide`/`read`/`bundle-read`；0.2.0 的本地 JSON 子命令会自动委托给本机 `python3`/`python`/`py -3`（找不到时给出中英文 `E_PYTHON_REQUIRED` 诊断）。
- `bin/verify-bundle.py` / `bin/verify-bundle.js`（0.2.1 新增 Node 版）：按 `manifest/BUNDLE_SHA256.txt` 校验全部 bundle 文件（含无多余/缺失/符号链接、28 个 `SKILL.md`），两者输出一致。
- `bin/prepare_trial.py` / `bin/prepare_trial.js`（Node 版 0.2.1 新增）与包装 `bin/prepare-trial.sh`（POSIX sh，Node 优先、Python 兜底）、`bin/prepare-trial.cmd`（Windows）：解包后生成本机路径版 Bot 委派消息、Claude worker spec、`mcp/claude-mcp-config.json`（不再写死 `python3`，Node 优先/当前解释器兜底；不修改 `bundle/`）。
- `bin/run-mcp-server`（POSIX sh，Node 优先/Python 兜底）与 `bin/run-mcp-server.cmd`（Windows）：直接从当前目录启动只读 stdio MCP；无 Node/Python 时输出中英文安装提示（退出码 127）。
- `bot/`：Claude Code worker spec 模板（启动实战 / 六问定锚）与 `make-bot-message.sh`（POSIX sh）/ `make-bot-message.cmd`（Windows）；0.2.0 新增 S2 只读链路的 `claude-worker-spec-s2.template.txt`、`bot-message-s2.template.txt`，`make-bot-message.sh s2 <project> <run-dir> <store-dir>` 先生成结构化入口再输出 Bot 委派消息。0.2.1 模板入口改为 `__CLI_CMD__`（本机实际可用的 Node/Python 命令）。
- `prompts/试用口令.md`：无外部操作的试用口令（启动实战、六问定锚原文摘录）与“证明实际读取”的方法。
- `prompts/试用口令-S2兼容增量.md`（0.2.0 新增）：狗131 历史 SIF 单源 S2 只读链路的入口、Bot 委派、停点/待审核、明确答复记录、跨进程恢复与按项目查询报告的中文试用口令。
- `兼容增量对照.md`（0.2.0 新增）：逐项列明原包已有、Orca 已有能力与必要最小增量的只读对照及缺口。
- `manifest/`：源文件映射、bundle 校验清单、排除项与原因、版本信息（0.2.1）。
- `开始试用说明.md`：给用户的简短中文开始试用说明（含 0.2.0 增量用法与 0.2.1 跨平台说明）。
- `CHANGELOG.md`：0.1.0 / 0.2.0 / 0.2.1 变更记录与兼容性说明。
- `tests/test_readonly_entry.py`：0.1.0 只读入口回归测试；`tests/test_s2_entry_increment.py`（0.2.0 新增）：S2 本地 JSON 入口、原技能读取与停点、跨进程恢复、无明确答复不继续、报告查询、边界静态测试；`tests/test_cross_platform.py`（0.2.1 新增）：Node/Python MCP 输出一致性、Windows/macOS/Linux 路径模拟、UTF-8、POSIX sh/`.cmd` 包装、空格/中文路径。
- `bin/build-embed.py`：维护脚本，从 `mcp/bootstrap.js` 生成内嵌 loader 并回写 `orca-plugin.json` 与 `mcp/bootstrap-embedded.txt`（`--check` 校验一致）。
- `bin/export-github.py`：维护/发布脚本，把插件源目录按白名单同步到导出/发布目录（保留 `.git`、跳过缓存与生成文件、保留可执行位、校验 bundle/内嵌/私有路径），替代此前手工导出。

## 入口设计说明（Orca 1.4.326 实证）

- **`contributes.skills` 仍为 reserved**：Orca 1.4.326 不允许插件提供原生技能自动注册；本插件不伪造，不写 `skills` 贡献，改为“只读发现 + 按需读原版 SKILL.md”的 MCP/CLI 入口。
- **`contributes.mcpServers` 可用（since 1.4.276）**：实测 schema（`plugin-mcp-server-contribution.js`）只支持 `name` / `url` / `command` / `args` / `env`，**没有平台覆盖字段、没有变量占位、没有插件根目录变量**；`syncPluginMcpServers` 把 `command`/`args`/`env` 原样写入 MCP 配置。`prepareMcpCommandLaunch`（`mcp-command-launch.js`）对 `command` 的解析：`~/` 展开到 home；绝对路径直接用；含 `/` 或 `\` 的相对路径按调用方 cwd（agent 工作目录）解析；否则按裸命令名在 PATH（结合 shell env）中查找（并尝试 nvm/fnm/volta/asdf/mise/bun/pnpm/yarn 等常见 CLI 安装目录），找不到就抛 `McpCommandNotFoundError`（`not_found`）。**Orca 不会把 `python3` 自动回退到 `python`，也不会把自己的 bundled Node 运行时加入 MCP 的 PATH**。
- **为何选 `command: "node"`**：Orca 已发布的第三方插件 MCP 也普遍使用 `node`/`node -e`；`node` 在 Orca 用户机器（及版本管理器目录自动探测）中的可用性显著高于 Windows 的 `python3`。本插件把 4 个只读 MCP 工具完整移植为纯 Node 标准库实现（`mcp/server.js`），因此 **MCP 完全不需要 Python**。若机器连 Node 也没有，Orca 会明确提示 `node isn't installed on this computer`；请安装 Node.js 12+（推荐 LTS）后重连，或参考下方手动方式使用 Python MCP。
- **插件目录定位**：Orca 把文件夹/Git 插件安装在用户数据目录 `<userData>/plugins/<pluginKey>/<contentHash>/`（含 `current` 指针文件）。Orca/Electron 的 `userData` 在 Linux 为 `$XDG_CONFIG_HOME/orca` 或 `~/.config/orca`，macOS 为 `~/Library/Application Support/orca`，Windows 为 `%APPDATA%\orca`（另有 `%USERPROFILE%\AppData\Roaming\orca` / `%LOCALAPPDATA%\orca` 兜底）。`mcp/bootstrap.js`（内嵌于 manifest）与 `mcp/bootstrap.py` 都按这些位置查找 `id=amazon-skills-pack` 且含 `mcp/server.js`（Python 版查 `server.py`）的目录，并支持 `ORCA_USER_DATA_PATH`（Orca 为结构化会话保留）与 `ORCA_AMAZON_SKILLS_PLUGIN_DIR` 覆盖；找不到时列出已查找目录并给出中英文操作步骤。
- **不假设插件 MCP 自动出现在 Bot**：Orca 1.4.326 的插件 MCP 列在 Settings → MCP servers 的 From plugins，供 Orca 启动的 agent 使用；当前 `orca bot tools --bot 亚马逊实战` 显示 `own: []`、`hostMcpServers: false`。因此另提供无需安装的 Bot 委派 Claude Code 入口（`bot/` + `make-bot-message.sh`/`.cmd`），以及可选手动连接方法（见 `开始试用说明.md`）。

## 跨平台兼容性与依赖

| 能力 | 所需运行时 | Windows | macOS | Linux |
|---|---|---|---|---|
| Orca 插件安装 + 只读 MCP（`amazon-practical-skills`） | **Node.js 12+**（推荐 18/20 LTS；无 Python 要求） | `node.exe`（PATH 或 nvm/fnm/volta/asdf/mise/bun 目录） | 同左 | 同左 |
| 只读 CLI：`list`/`guide`/`read`/`bundle-read` | **Node.js 12+**（`bin/amazon-skills-cli.js`）或 Python 3.8+ | `node bin\amazon-skills-cli.js list` 或 `bin\amazon-skills-cli.cmd list` | `node bin/amazon-skills-cli.js list` | 同左 |
| 0.2.0 本地 JSON 子命令：`chains`/`select`/`pending`/`decide`/`resume`/`reports`/`report-read` | Python 3.8+（标准库，无 pip 依赖）；`bin/amazon-skills-cli.js` 会在有 Python 时自动委托 | `py -3 -I -B bin\amazon-skills-cli ...` 或 `bin\amazon-skills-cli.cmd ...` | `python3 -I -B bin/amazon-skills-cli ...` | 同左 |
| 校验/试用准备：`verify-bundle`、`prepare_trial` | Node.js 12+ 或 Python 3.8+ | `bin\verify-bundle.cmd`、`bin\prepare-trial.cmd` | `bin/verify-bundle.js` / `bin/prepare-trial.sh` | 同左 |
| Bot 委派消息 | Node.js 12+ 或 Python 3.8+（`s2` 模式需 Python 3.8+） | `bot\make-bot-message.cmd start` / `... s2 ...` | `sh bot/make-bot-message.sh start` | 同左 |

- **Windows**：不再依赖 `python3`；直接运行 `.cmd` 包装（`bin\run-mcp-server.cmd`、`bin\prepare-trial.cmd`、`bin\verify-bundle.cmd`、`bin\amazon-skills-cli.cmd`、`bot\make-bot-message.cmd`）。`.cmd` 内只含 ASCII，避免 cmd 代码页导致中文乱码；缺少运行时时给出英文可操作提示并以 127 退出。Python/Node 输出统一为 UTF-8；读取原版文件严格按 UTF-8 校验（含 BOM/CRLF 容忍）。
- **macOS/Linux**：POSIX `sh` 脚本（不要求 bash、不使用 `/tmp` 固定路径、`$0` 参数展开避免 dirname 依赖），优先 `node`，其次 `python3`/`python`（必要时 `py -3`），找不到时输出中英文安装提示。路径支持空格与中文目录。
- **缺少依赖时的诊断**：MCP 日志/脚本 stderr 给出中英文说明与下一步（安装 Node.js 12+ 或 Python 3.8+；设置 `ORCA_AMAZON_SKILLS_PLUGIN_DIR`）；Orca 自身的 `McpCommandNotFoundError` 会明确写出缺失命令名（`node isn't installed on this computer`）。
- **安装/试用**：
  - Orca 插件：`orca plugin install <插件目录>`（需要本人按指纹 `--approve`；本包不代替批准）。安装后在 Settings → MCP servers → From plugins 启用 `amazon-practical-skills`；重启会话/新建会话后生效。
  - 解压试用：`bin/prepare-trial.sh`（Windows `bin\prepare-trial.cmd`）校验 263 个原版文件并生成 `bot/*.txt`、`mcp/claude-mcp-config.json`；也可直接用 `node mcp/server.js` 或 `python3 -I mcp/server.py` 手动连接 MCP。
- **UTF-8 与编码**：原版文件按 UTF-8 严格解码（非法字节报 `E_BINARY`），保留 BOM 语义；CLI/MCP 输出强制 UTF-8 + LF（Python 侧 `reconfigure`/二进制写，Node 侧显式 `Buffer.from(...,'utf8')`），避免 Windows 代码页（cp936/cp1252）破坏中文 JSON。
- **路径安全**：统一拒绝绝对路径、Windows 盘符（`C:`）、UNC/前导反斜杠、`..`/`.`/空段、`~`、NUL/换行；解析符号链接后校验仍位于允许根目录内；技能内读取只允许清单内文件。

## 安全边界

- 只读：服务端/CLI 不写文件（除 `--store-dir` 显式指定的本地会话与 `prepare_trial` 生成的 helper 文件）、MCP 服务不起子进程、不联网、不 import 网络/执行模块、不执行 `bundle/` 内任何脚本。
- 路径限制：只读 `bundle/` 白名单区段；拒绝绝对路径、`..`、`.`、`~`、空段、NUL/换行、符号链接越界、二进制（字体等）、超过 2 MiB 文件、非法行范围与未知参数。
- 无业务逻辑：不实现选品/词库/文案/广告/视觉规则，不替代原 Skill 的停顿点与硬闸门；只返回原文与位置。
- 原版技能在真实业务阶段依赖的外部 MCP/服务（Sorftime/SIF/西柚/卖家精灵/1688 等）与 Python 第三方包（PyYAML、Pillow、playwright、ffmpeg 等）不随包安装、试用阶段不调用；只读 MCP/Node CLI 仅依赖 Node 标准库，Python MCP/CLI 仅依赖 Python 3 标准库。

更多：`prompts/试用口令.md`、`manifest/EXCLUSIONS.md`、`manifest/VERSION.json`、`CHANGELOG.md`。

## 0.2.0 兼容增量（只读本地 JSON 入口，0.2.1 保持兼容）

0.1.0 的 `list/guide/read/bundle-read` CLI、4 个 MCP 工具、`verify-bundle`、`prepare_trial`、`repack-release.py` 与 `bundle/` 263 个原版文件保持兼容不变；0.2.0 只追加以下最小本地 JSON 能力，不做业务替代开发：

1. **结构化选定链路**：`chains` 列出唯一链路 `gou131-history-sif-s2`；`select` 解析原版 17 份必读 SKILL.md/references/契约的路径、SHA-256、行数与原文停点行号，输出 JSON 并在显式 `--store-dir` 生成 worker spec / Bot 委派消息；复用 Orca 现有 `worker-start` 委派 Claude Code，不自动发消息。
2. **按原包进度暂停/恢复**：只读解析原 run 的 `workflow_state.yaml`（原 schema 3.6，JSON 或块式子集）、`阶段_*_acceptance_check.yaml`、`strategy_review.yaml` 等原文件，原样展示进度、阻断原因与待审核项；本地 `session.json` 仅存检查点快照与用户答复，不是第二套状态机。
3. **待审核与明确答复**：`pending` 展示原文件中的非通过闸门项/待审策略复核；`decide` 必须提供非空用户答复原文（`--user-reply`/`--user-reply-file`），否则 `E_USER_REPLY_REQUIRED`；记录不解释、不修改原 run、不标记通过；`resume` 在新进程中重读原 run 文件，仍有未答复待审核项时 `blocked_without_user_reply=true`、`handoff_ready_for_original_skill=false`。
4. **按项目查询报告**：`reports` 按项目会话只读列出/搜索原 run 报告，`report-read` 安全读取报告行范围（限制在 `生成报告/`、`阶段日志/`、`对照/` 与原 run 根 `_NEXT_*.md`/`README*.md`/`workflow_state.yaml`）。
5. **不写业务**：不实现筛词/选品/Listing/广告/校验器/业务模板，不调用旧 workbench/pipeline，不联网，不执行 bundle 内脚本，不硬编码任何门槛；原 run 与 bundle 只读。原包能力不足与未验证项见 `兼容增量对照.md`。
