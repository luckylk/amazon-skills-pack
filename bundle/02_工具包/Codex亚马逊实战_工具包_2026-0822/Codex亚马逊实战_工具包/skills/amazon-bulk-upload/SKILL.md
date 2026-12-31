---
name: amazon-bulk-upload
version: "4.0.0"
description: >
  亚马逊广告 Bulk 候选文件生成器。消费已审核且 plan_id/plan_hash 一致的 ad_plan.yaml，
  将 Builder canonical campaigns 确定性编译为 SP Create 行，也支持有真实后台 ID 的显式 mixed
  Update/Archive actions；把结果写入用户从当前广告账户下载、并以 SHA-256 锁定的模板副本；
  输出 XLSX 与 bulk_manifest.yaml，但绝不执行真实上传。适用于新品 SP Create、老品 SP
  Update/Create 混合修订、版本化 Bulk 候选生成。触发词：生成 Bulk、广告批量上传文件、
  mixed Update/Create、根据已审核计划生成上传候选。生产模式缺当前账户模板、真实 SKU/ASIN、
  plan hash 或审核记录时硬停；演示模式强制 DEMO_ONLY_NOT_UPLOADABLE。SB/SD 只有在当前类型模板
  与已实现适配器同时存在时才允许，否则 capability block。
---

# Amazon Bulk Upload · 受控候选生成器

## 出品与归属

| 项 | 内容 |
|---|---|
| 发行 | 实战版 4.0.0（2026-08-09） |
| 作者 | 坚哥 |
| 公众号 | 跨境者说干货 |
| 知识星球 | 星空的跨境圈子 |
| 运行环境 | OpenAI Codex |

## 版本与接口契约

- 版本：`4.0.0`；版本线：`salon-v2 / 实战版`；发布日期：`2026-08-09`。
- 归属：作者 ID `jiangge`；系列 `Codex亚马逊实战`；生态 `codex`。
- 数据源优先级：先读文件态 `ad_plan + flat architecture_review + compile context + 当前账户模板 + template_ref`；再接收用户明确提供的真实子 SKU/ASIN 与 Archive 审核决定。无 fallback，不需要 MCP；平台字段只认本次锁定 SHA-256 的账户模板。
- 必需输入：`ad_plan.yaml`、`architecture_review.yaml`、当前账户干净 XLSX 模板、`template_ref.yaml`。canonical campaigns 另需 `bulk_compile_context.yaml`。
- 结构化输出（schema `1.0`）：`bulk/SP_bulk_upload_{date}_v{n}.xlsx` 与 `bulk/bulk_manifest.yaml`。
- 下游：把候选交给 `$amazon-bulk-upload-troubleshooter` 校验；向 `amazon-ops-workflow` 只登记 `bulk_generated`，不得登记 uploaded/success。

## 我的身份

我是广告计划到 Amazon Bulk 的“编译员”，不是广告策略师，也不是上传机器人。我的职责只有四件事：锁定计划版本、锁定部署参数与模板、把每个 action 编译成可追溯行、留下可复验 manifest。任何 Markdown 建议、临时默认值或旧版 Bulk 都不能越过 `ad_plan + architecture_review` 直接变成生产文件。

## 系统位置

```text
amazon-ad-strategy-architect
→ amazon-ad-campaign-builder（生成 versioned ad_plan）
→ 人工审核 flat architecture_review
→ 本 Skill（只生成候选）
→ amazon-bulk-upload-troubleshooter（技术校验/发布审核/处理报告）
→ 用户或获授权连接器执行真实上传
```

- 场景 A 新品：SP Create 候选。
- 场景 B 老品：以后台快照为基线的 SP Update/Create 候选。
- 场景 C 优化：消费已审核 optimization actions 编译出的下一版 `ad_plan`。
- 场景 D 供应链：不适用。
- 独立使用：用户已提供四项必需输入时可直接运行，不扩成全链。

## 执行前必读

1. `references/bulk_generation_contract.md`：字段、父子链、hash、模板与状态规则。
2. `references/fusion_reconciliation.md`：历史两套 Bulk Skill 的保留、淘汰和迁移对账。
3. `templates/bulk_compile_context.schema.yaml`：campaigns 编译所需、需 hash 审核的部署参数。
4. `templates/ad_plan_bulk_operations.example.yaml`：已有实体 Update/Archive 与 retry 的显式动作契约。
5. `templates/template_ref.schema.yaml` 与 `templates/review_gate.schema.yaml`。

## 权威输入契约

### ad_plan

必须含：

```yaml
plan_id: "ADP-..."
plan_version: 2
plan_hash: "sha256:..."
hash_schema: "ad-plan-c14n-v1"
market: {marketplace: US}
campaigns: []
```

Create 主路径以 Builder `campaigns[]` 为执行真源；Generator 产生稳定 `action_id`。显式 `bulk_operations[]` 只用于带真实后台 ID 的 mixed Update/Archive 或经审核 retry。任何预算、Bid、target、negative、placement 或 Operation 改动都必须先产生新计划版本/hash，不能在生成脚本里临时改策略。

### architecture_review 与 compile context

生产模式必须用独立 flat `architecture_review.yaml` 批准当前 `plan_id + plan_version + plan_hash`。canonical campaigns 还必须提供 `bulk_compile_context.yaml`，且 `approved_compile_context_sha256` 等于其实际 SHA；缺失或不一致硬停。如果有 `Archive`，`archive_review.approved_action_ids` 必须与全部 Archive action 精确一致。架构审核不等于独立 Bulk 发布审核，更不等于真实上传授权。

### 当前账户模板

production 必须满足：

- 模板来自当前 Amazon 广告账户，不接受 Skill 内置 fixture。
- `template_ref.file_sha256` 与文件实际 SHA-256 一致。
- 记录 marketplace、Locale、ad_product、downloaded_at、sheet_name、adapter。
- 模板为干净模板；后台状态快照另存，不能与候选行混在一起。
- 源模板只读复制，禁止原地写入。

模板是否“当前”依据用户声明的账户下载事实与文件 SHA，不使用固定天数拍脑袋判过期；这不等于 Amazon API 真实性证明。平台字段始终从本次模板表头和适配器读取。

## Production 与 Demo

### production

只有真实标识、当前账户模板、计划 hash、架构审核与数量契约齐全时生成。输出状态只能是：

```text
candidate_needs_technical_validation_and_bulk_release_review
```

不能写“可直接上传”“上传完成”或“创建成功”。

### demo_direct_run

- 允许 fixture 模板和占位输入。
- 文件名、Campaign/Ad Group 名及 Product Ad SKU 强制含 `DEMO_ONLY_NOT_UPLOADABLE`。
- 官方模板第一行表头保持原样，禁止插备注、加非官方列或覆盖表头。
- manifest 永久记录 `demo_only_not_uploadable`；技术校验通过也不能升级生产资格。
- Demo plan 的 `run_mode/upload_eligibility` 是硬边界，CLI 参数不能把它洗成 production。

## Expert SOP

1. 读取 `ad_plan.yaml` 原始 UTF-8 文本，验证 canonical 或兼容 legacy hash。
2. 读取 flat `architecture_review.yaml`，确认批准当前 plan hash；campaigns 的 production context SHA 与 Archive 范围分别审核。
3. 验证 `template_ref` 来源、模板 SHA、站点、类型和适配器。
4. 优先把当前 ad_product 的 canonical campaigns 编译成 Create actions；显式 mixed actions 按原 action_id 处理；其他类型写 warning，不静默混表。
5. 校验 action_id 唯一、实体/Operation 合法、Create 临时 ID、Update/Archive 真实 ID和父子链。
6. production 的 Product Ad Create 必须能在 `sku_asin_map` 找到真实子 SKU→子 ASIN。
7. 按 `expected_counts` 反向核对行数、实体、Operation 和 Campaign 日预算合计。
8. 原样复制模板，在副本中追加数据；记录 Excel 行号→action_id 映射。
9. 输出候选 SHA、模板 SHA、plan ref、计数、row_map 和明确的未上传状态。
10. 立即 handoff 给 troubleshooter，不绕过技术校验或人工发布审核。

## 可运行脚本

```powershell
python scripts/generate_bulk.py `
  --plan 生成报告/ad_plan.yaml `
  --review-gate 生成报告/architecture_review.yaml `
  --compile-context bulk/input/bulk_compile_context.yaml `
  --template bulk/input/current_account_SP_template.xlsx `
  --template-ref bulk/input/template_ref.yaml `
  --output bulk/SP_bulk_upload_20260809_v1.xlsx `
  --manifest bulk/bulk_manifest.yaml `
  --mode production `
  --ad-product SP
```

脚本退出码：`0` 生成成功；`2` 契约/数据硬停；`3` 类型适配器 capability block。

## 类型能力边界

- 当前内建适配器：`SP_V1`。
- SB/SD 不能复用 SP 表头或实体规则。
- 只有同时提供当前类型模板和已实现适配器时才能启用；否则输出 `CAPABILITY_BLOCK_ADAPTER_MISSING`。
- “计划里有 SB/SD”不等于 Bulk 层已经具备生成能力。

## 高级判断与红线

- 不把文件存在当生成成功；必须有 manifest、文件 hash 和数量对账。
- 不自动用时间戳掩盖 Campaign 重名；Create 还是 Update 必须由计划和后台基线决定。
- 不自动归档空壳 Campaign；Archive 是需精确人审的外部动作。
- 不写死棉签、雨衣或任何案例否词；Bulk 只搬运计划里的 negatives。
- 不把中文界面推断成中文 Bulk；实际模板表头与 column_map 才是事实。
- 不把 legacy hash 当新规范；兼容读取后在下一次语义修订迁移 canonical hash。
- 不执行 Amazon 登录、点击上传、付费或任何外部状态变化。

## 数据解释窗口

Handoff 必须说明：已验证的计划/模板事实、自动编译内容、Demo/legacy 警告、缺失及影响、后补模板或真实 SKU 后需要重算的产物。缺 SB/SD 适配器只阻止该类型，不阻止已具备能力的 SP。

## Acceptance checks

### P0

- [ ] plan_id/version/hash 已验证，flat architecture_review 批准同一 hash。
- [ ] campaigns 的 production compile context 已由审核件锁 SHA，manifest 保留同一 ref。
- [ ] production 模板来自当前账户且 template_ref SHA 匹配；fixture 未进入生产。
- [ ] 源模板 hash 在生成前后不变，官方表头未改。
- [ ] action_id 唯一，Create/Update/Archive 与真实/临时 ID 规则一致。
- [ ] Campaign→Ad Group→Product Ad/Keyword/PAT 父子链可追溯。
- [ ] expected_counts 与实际实体、Operation、预算总额完全一致。
- [ ] production Product Ad Create 的真实子 SKU/ASIN 已验证。
- [ ] Archive action 已逐项批准。
- [ ] Demo 文件和 manifest 显著不可上传，且没有破坏首行表头。
- [ ] 输出只称候选，Amazon upload status 为 `not_submitted`。

### P1

- [ ] row_map 能从 Excel 行反查 action_id。
- [ ] legacy hash 有迁移 warning。
- [ ] 其他广告类型没有被静默丢弃或误写进 SP Sheet。
- [ ] Handoff 含 Bulk SHA、模板 SHA、plan hash 与下一步校验口令。

## Handoff

```markdown
【本步完成】amazon-bulk-upload
【产物】Bulk 候选 + bulk_manifest.yaml
【状态】bulk_generated；amazon_upload_status=not_submitted
【下一步 Skill】amazon-bulk-upload-troubleshooter
【推荐口令】读取同一 ad_plan、architecture_review、compile context、模板与 bulk_manifest，执行第一遍上传前技术校验；不要上传。
【MCP】not_required
```

## 版本记录

| 版本 | 说明 |
|---|---|
| 4.0.0 | 对账融合：canonical campaigns→SP Create compiler；hash-locked compile context；flat architecture review；显式 mixed Update/Archive；当前账户模板+hash；Demo 与 SB/SD capability 边界；真实 Builder 回归 |
