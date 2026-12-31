# 亚马逊实战原版 Skills 实战包（Orca 插件，0.2.0 兼容增量，无界面）

本目录是独立、无界面的 Orca 插件，也是可直接解包试用的目录。它**原样打包**原版 Codex 亚马逊实战学员包的必要使用资料，并提供一个只读入口让 Bot / 执行代理真正读取原版 `SKILL.md` 原文与相对依赖；不包含任何自写业务决策程序，不改既有工作台/流水线/项目/审计文件，不联网、不发布。

## 目录

- `orca-plugin.json`：`manifestVersion: 2`、`execution: declarative`、无面板/无 worker、无 capabilities；声明一个本地 stdio MCP `amazon-practical-skills`。
- `bundle/`：原版字节与相对布局（源包相对路径一一对应）：
  - `02_工具包/Codex亚马逊实战_工具包_2026-0822/Codex亚马逊实战_工具包/`：28 个 `SKILL.md`、`_keyword_system_contract`、`references/`、`scripts/`、`templates/`、`assets/`（字体）、原版可选 `选配_1688本地MCP/`、说明与检查脚本（241 文件）。
  - `00_先读我_学员包总说明.md`、`01_安装指引/`（2 个原版 HTML）、`03_口令台/`（5 份口令）、`05_企业资料_空白模板/`（14 个空白说明）。
  - 合计 263 个源文件，逐文件 SHA-256 见 `manifest/BUNDLE_SHA256.txt`；全部 515 个源文件的包含/排除映射见 `manifest/SOURCE_FILE_MAP.csv`。
- `lib/skillpack.py`：只读核心（发现、按需读取、执行指引索引、安全校验）；0.1.0 起保留不变。
- `lib/entrypack.py`（0.2.0 新增）：仅补必要本地 JSON 接口——读取 `entry/chains.json` 链路导航、经 `skillpack` 解析原版读件与原文停点行号、只读解析历史 run 的原 `workflow_state.yaml`/验收检查/`strategy_review.yaml`、在显式 `--store-dir` 下保存项目会话与用户明确答复记录、按项目查询/读取原 run 报告。不写原 run、不执行业务、不设阈值、不建第二套流程/状态机/数据库/Web 页面。
- `entry/chains.json`（0.2.0 新增）：唯一验证链路 `gou131-history-sif-s2` 的原文读取清单与停点锚句（仅导航，不复制规则）。
- `mcp/server.py`：最小 stdio MCP（JSON-RPC 2.0，纯 Python 标准库），提供 4 个只读工具：
  - `list_skills`：列出 28 个原版 Skill、`_keyword_system_contract`、26 份使用资料及哈希/行数；
  - `build_skill_guide`：返回原版入口路径/SHA-256/行数、frontmatter 与章节行号范围、相对依赖、相关原版文档位置（只索引原文，不替代规则）；
  - `read_skill`：按需读取某个 Skill 的 `SKILL.md` 或技能内相对依赖（可指定行范围与行号）；
  - `read_bundle`：读取 `bundle/` 内允许区段的资料/模板/口令/安装说明（禁止跨出 bundle、绝对路径、`..`、符号链接、二进制）。
- `mcp/bootstrap.py`：Orca `contributes.mcpServers` 自定位引导（压缩后 base64 内嵌在 manifest 的 `python3 -I -B -c ...` 参数中；源码即本文件）。
- `bin/amazon-skills-cli`：与 MCP 同源的只读 CLI（`list`/`guide`/`read`/`bundle-read`），无需安装、无需 MCP 即可被 Bot 委派的 Claude Code 直接调用；0.2.0 追加本地 JSON 子命令：`chains`、`select`、`pending`、`decide`、`resume`、`reports`、`report-read`。
- `bin/verify-bundle.py`：按 `manifest/BUNDLE_SHA256.txt` 校验全部 bundle 文件（含无多余/缺失/符号链接、28 个 `SKILL.md`）。
- `bin/prepare_trial.py` / `bin/prepare-trial.sh`：解包后生成本机路径版 Bot 委派消息、Claude worker spec、`mcp/claude-mcp-config.json`（不修改 `bundle/`）。
- `bot/`：Claude Code worker spec 模板（启动实战 / 六问定锚）与 `make-bot-message.sh`；0.2.0 新增 S2 只读链路的 `claude-worker-spec-s2.template.txt`、`bot-message-s2.template.txt`，`make-bot-message.sh s2 <project> <run-dir> <store-dir>` 先生成结构化入口再输出 Bot 委派消息。
- `prompts/试用口令.md`：无外部操作的试用口令（启动实战、六问定锚原文摘录）与“证明实际读取”的方法。
- `prompts/试用口令-S2兼容增量.md`（0.2.0 新增）：狗131 历史 SIF 单源 S2 只读链路的入口、Bot 委派、停点/待审核、明确答复记录、跨进程恢复与按项目查询报告的中文试用口令。
- `兼容增量对照.md`（0.2.0 新增）：逐项列明原包已有、Orca 已有能力与必要最小增量的只读对照及缺口。
- `manifest/`：源文件映射、bundle 校验清单、排除项与原因、版本信息。
- `开始试用说明.md`：给用户的简短中文开始试用说明（含 0.2.0 增量用法）。
- `tests/test_readonly_entry.py`：0.1.0 只读入口回归测试（保留原样）；`tests/test_s2_entry_increment.py`（0.2.0 新增）：S2 本地 JSON 入口、原技能读取与停点、跨进程恢复、无明确答复不继续、报告查询、边界静态测试。

## 入口设计说明（Orca 1.4.326 核实）

- **`contributes.skills` 仍为 reserved**：Orca 1.4.326 不允许插件提供原生技能自动注册；本插件不伪造，不写 `skills` 贡献，改为“只读发现 + 按需读原版 SKILL.md”的 MCP/CLI 入口。
- **`contributes.mcpServers` 可用（since 1.4.276）**：Orca 将 `command`/`args`/`env` 原样合并进 MCP 配置，不替换插件根变量；相对命令最终是相对 agent 工作目录解析，而不是插件目录（已核对 1.4.326 的 `syncPluginMcpServers` 与命令解析代码）。因此 manifest 用 `python3 -I -B -c <内嵌 bootstrap>`，由 bootstrap 按标准 Orca 用户数据目录 `~/.config/orca/plugins/*/<contentHash>`（或 `current` 指针）找到 `id=amazon-skills-pack` 的已安装插件目录并启动 `mcp/server.py`；无本机绝对路径。直接运行解压目录或开发目录时，用 `python3 -I mcp/server.py` 或设 `ORCA_AMAZON_SKILLS_PLUGIN_DIR=<目录>` 走 bootstrap。
- **不假设插件 MCP 自动出现在 Bot**：Orca 1.4.326 的插件 MCP 列在 Settings → MCP servers 的 From plugins，供 Orca 启动的 agent 使用；当前 `orca bot tools --bot 亚马逊实战` 显示 `own: []`、`hostMcpServers: false`。因此另提供无需安装的 Bot 委派 Claude Code 入口（`bot/` + `make-bot-message.sh`），以及可选手动连接方法（见 `开始试用说明.md`）。

## 安全边界

- 只读：服务端/CLI 不写文件、不起子进程、不联网、不 import 网络/执行模块、不执行 `bundle/` 内任何脚本。
- 路径限制：只读 `bundle/` 白名单区段；拒绝绝对路径、`..`、`.`、`~`、空段、NUL/换行、符号链接越界、二进制（字体等）、超过 2 MiB 文件、非法行范围与未知参数。
- 无业务逻辑：不实现选品/词库/文案/广告/视觉规则，不替代原 Skill 的停顿点与硬闸门；只返回原文与位置。
- 原版技能在真实业务阶段依赖的外部 MCP/服务（Sorftime/SIF/西柚/卖家精灵/1688 等）与 Python 第三方包（PyYAML、Pillow、playwright、ffmpeg 等）不随包安装、试用阶段不调用；入口仅依赖 Python 3 标准库。

更多：`prompts/试用口令.md`、`manifest/EXCLUSIONS.md`、`manifest/VERSION.json`。


## 0.2.0 兼容增量（只读本地 JSON 入口）

0.1.0 的 `list/guide/read/bundle-read` CLI、4 个 MCP 工具、`verify-bundle.py`、`prepare_trial.py`、`repack-release.py` 与 `bundle/` 263 个原版文件保持兼容不变；0.2.0 只追加以下最小本地 JSON 能力，不做业务替代开发：

1. **结构化选定链路**：`chains` 列出唯一链路 `gou131-history-sif-s2`；`select` 解析原版 17 份必读 SKILL.md/references/契约的路径、SHA-256、行数与原文停点行号，输出 JSON 并在显式 `--store-dir` 生成 worker spec / Bot 委派消息；复用 Orca 现有 `worker-start` 委派 Claude Code，不自动发消息。
2. **按原包进度暂停/恢复**：只读解析原 run 的 `workflow_state.yaml`（原 schema 3.6，JSON 或块式子集）、`阶段_*_acceptance_check.yaml`、`strategy_review.yaml` 等原文件，原样展示进度、阻断原因与待审核项；本地 `session.json` 仅存检查点快照与用户答复，不是第二套状态机。
3. **待审核与明确答复**：`pending` 展示原文件中的非通过闸门项/待审策略复核；`decide` 必须提供非空用户答复原文（`--user-reply`/`--user-reply-file`），否则 `E_USER_REPLY_REQUIRED`；记录不解释、不修改原 run、不标记通过；`resume` 在新进程中重读原 run 文件，仍有未答复待审核项时 `blocked_without_user_reply=true`、`handoff_ready_for_original_skill=false`。
4. **按项目查询报告**：`reports` 按项目会话只读列出/搜索原 run 报告，`report-read` 安全读取报告行范围（限制在 `生成报告/`、`阶段日志/`、`对照/` 与原 run 根 `_NEXT_*.md`/`README*.md`/`workflow_state.yaml`）。
5. **不写业务**：不实现筛词/选品/Listing/广告/校验器/业务模板，不调用旧 workbench/pipeline，不联网，不执行 bundle 内脚本，不硬编码任何门槛；原 run 与 bundle 只读。原包能力不足与未验证项见 `兼容增量对照.md`。
