---
name: amazon-sif-keyword-research
version: "4.0.0"
description: >
  SIF 单源关键词研究与 Keyword Package 2.0 生产 Skill。读取 SIF 导出、产品事实、
  合规黑名单和已确认竞品池，保留 SIF 17 字段、Sheet2 反向污染学习、流量集中度、
  季节窗口、Listing 分池与广告候选分池；输出带 source_id/SHA-256/as_of/period/null
  语义、数量守恒、Hash 和 Builder 血缘的独立词包。只处理 SIF，不静默混入卖家精灵
  或西柚。触发：SIF 关键词、SIF 词库清洗、keyword_package、六维分类、广告分池。
---

# SIF 关键词研究 4.0

## 目标与职责

把 SIF 原始证据转成可审计、可修订、可被 Listing 与广告系统复用的单源关键词资产，不只挑选少量热词。

只提供来源清楚的候选池和市场信号；不得决定最终 Campaign 数、预算、Bid 或 Placement。把经营决策交给 Strategy，把执行计划编译交给 Builder。

## 执行前必读

1. `../_keyword_system_contract/references/keyword_package_2_contract.md`：统一 Package、Hash、来源隔离与广告交接。
2. `references/sif_source_contract.md`：SIF 17 字段、Sheet2、集中度、季节性和 CVR 边界。
3. 当前 run 的 product profile/facts、竞品确认池、IP/合规黑名单和资料叠层。

## 运行模式

- `production`：生成可进入 Strategy/Builder 审核的词包；词包永远不代表上传授权。
- `demo_direct_run`：完整生成，但 `demo_label=DEMO_ONLY_NOT_UPLOADABLE`；不得进入 Production Bulk。

缺少非关键字段进入 `data_explanation_window` 并继续。只有登录/验证码、生产 IP 决策、用户要求可直接上传但缺真实标识/官方模板、不可逆外部动作、继续会伪造事实或违反红线时 hard block。

## 输入与边界

| 输入 | 最低要求 | 缺失处理 |
|---|---|---|
| SIF Excel | 至少一个可识别关键词 Sheet | 无表但本轮可真实调用 SIF MCP 可拉词；否则只说明补数路径，不编词 |
| product scope | marketplace + product_id | Demo 可用显著占位；Production 下游标 conditional |
| product profile/facts | 核心词根、排除词根、事实、适配边界 | 先做结构/字段诊断，策略性分池标待审 |
| competitor pool | 已确认 ASIN 与决定来源 | 无池只报 export_observed，不称 competitor coverage |
| blacklist | 品牌、平台禁用、blocked_claim 分型 | 品牌/敏感词先隔离，不能假装已合规 |

`blocked_claim` 是文案声明限制，不是搜索词删除规则。含该词根的真实需求词保留并标 `claim_restricted=true`。

## 标准作业流程

### Step 0｜建立运行身份和来源账本

生成 `run_id/package_id/package_version`。对每个输入文件记录相对路径、SHA-256、Sheet、行数、站点、`as_of`、period/month、单位、字段映射和缺失率。

本线 `source_mode=sif`、`source_line_policy=isolated`。发现 SellerSprite/西柚文件时只登记“另一路线存在”，不读取其指标补本线空值。

### Step 1｜MCP 真实性

先检查当前真实工具清单。只有本轮实际调用 SIF 工具且写入 `mcp.calls[]` 才能标 `used/partial`。

- 工具不存在：`skipped + reason=no_callable_sif_tool_this_run`，继续洗 Excel。
- 调用失败：`failed`，记录脱敏错误，继续洗 Excel。
- 调用成功：新证据用新的 `source_id` 并列，不覆盖 Excel。

配置过、旧任务用过、仅看到工具名都不等于本轮 `used`。

### Step 2｜确定性标准化

- 清理表头换行、全半角、货币/百分号、空白和多空格。
- 原词与 `normalized_keyword` 同时保留；归一化同词合并到一个 record，所有原始行进 lineage。
- 空值保留 `null + missing_reason`，0 仅在原始字段明确为 0 时保留。
- 按 `references/sif_source_contract.md` 完整映射 17 字段；未知列进入来源日志，不猜语义。

### Step 3｜污染、品牌、IP 与数量守恒

匹配使用完整词/短语边界；核心词根优先于排除词根。Sheet2 只生成带命中数和真实例词的候选污染词根，低置信候选进入观察，不直接批量否定。

每个唯一词只能进入一个 disposition：`retained / observe / brand_isolated / compliance_negative / low_relevance_negative`。全部 unique records 留在包内；守恒失败不得 handoff。

保留率异常只触发根因审计，不把某个案例比例写成所有类目的硬门槛。

### Step 4｜产品相关性、六维与竞品交集

从当前事实动态生成 D1 材质/结构、D2 功能/机制、D3 场景、D4 人群、D5 对象、D6 意图词典。每个词保留 D1–D6 数组和证据；未分类必须计数、举例和说明影响。

共同覆盖只计算 `export_observed_asins ∩ confirmed_competitor_asins`。分母为 0 时 ratio 为 null，不写 0。

### Step 5｜SIF 专属诊断

- 计算 Top10/20/50/100 流量占比与覆盖 80% 流量所需词数；原始数值是事实，集中/分散标签的阈值标 `case_default` 或企业规则。
- 把高流量低相关词单列，不能因流量大升 Exact。
- 写数据窗口与季节性来源；没有月度/趋势证据时写 unknown，不从单次导出臆测全年。
- `cvr_24h`、Top3 转化集中度、CPC 和搜索量分别保存；绝不相互顶替。

### Step 6｜Listing 分池

输出完整 ID 池：Title、Highlights、Bullet feature、Bullet scenario、Description/A+、ST candidates、Attributes、Q&A、Fitment review。

品牌/竞品品牌不进消费者可见池。ST 这里只提供候选，Copywriter 才做最终去重、去品牌和 249 UTF-8 bytes 校验。

### Step 7｜广告候选分池

输出 Builder 可读的：

```text
exact = exact_p1 ∪ exact_p2
phrase_feature
phrase_scenario
broad_discovery
observe
negative_pools.exact / phrase
asin_pools.pat_candidates / defense_candidates / brand_review
```

P1/P2 表示当前关键词证据层级，不代表账户已经验证转化。初始 Bid 只提供外部 CPC 信号、填充率和经济模型所需输入；最终允许 CPC/Bid 由 Strategy 结合利润与账户 CVR 决定。

### Step 8｜生成、Hash 与验证

按共享模板生成 JSON 语法的 `.yaml`，使无 PyYAML 环境也可校验：

```powershell
python ..\_keyword_system_contract\scripts\keyword_package_contract.py finalize `
  --input 生成报告\keyword_package_sif.yaml `
  --expected-source sif `
  --report 生成报告\keyword_package_sif.validation.json
```

校验失败不进入下游。Package 修改后 Hash 必变，旧 Strategy/Plan 审核失效。

### Step 9｜报告、数据解释与修订

报告必须包含结论、来源/窗口、字段填充率、守恒、污染/IP、全量 P1 与可定位全量词、六维/交叉入口、Listing/广告分池、竞品覆盖、集中度/季节性、数据缺口、最强反方和下游引用。

后补文件或字段时保留旧包，递增版本，写 `supersedes` 与 `late_data_revision`；只重算受影响记录、分析和下游 Hash，不重洗无关来源。

## Acceptance checks

### P0

- [ ] Package Schema/Hash 通过，验证报告路径和 computed hash 已记录。
- [ ] 所有文件有 source_id、SHA-256、as_of、period/month、站点和单位。
- [ ] 本包 provider 全为 SIF；无 SellerSprite/西柚指标混入。
- [ ] MCP `used/partial` 有本轮调用证据；否则为 skipped/failed。
- [ ] null 未写 0；`cvr_24h` 未冒充 Amazon 账户 CVR。
- [ ] 原始行、有效行、重复、五类 disposition 与 records 数量守恒。
- [ ] 竞品覆盖分母与确认池一致，零分母返回 null。
- [ ] Listing/广告/否词/ASIN 池 ID 均可解析到 records 和 lineage。
- [ ] Demo 标识、上传边界、数据解释窗口和局部修订字段齐全。

### P1

- [ ] 流量集中度计算可复算，阈值来源未伪装成平台规则。
- [ ] 季节性引用真实趋势/窗口；无证据时未硬判。
- [ ] 高流量低相关、未分类、品牌/IP 和最强反方完整。

勾选必须附算式、路径或计数；空勾无效。

## Handoff

```markdown
【本步完成】amazon-sif-keyword-research 4.0
【词包】keyword_package_sif.yaml（package_id/version/hash）
【来源】SIF files=<N> / MCP=used|partial|skipped|failed
【守恒】raw=<N> / unique=<N> / retained=<N> / observe=<N> / isolated+negative=<N>
【下一步】先由总控/用户选择本包，再交 amazon-ad-strategy-architect；Builder 只读取所选 Hash。
【边界】本词包不授权 Bulk 或外部上传。
```

## 版本记录

| 版本 | 说明 |
|---|---|
| 4.0.0 | 单源 Keyword Package 2.0；新增来源 Hash、MCP 本轮真实性、null/period、守恒 validator、Strategy/Builder 映射、Demo 与局部修订；删除跨源主次/自动兜底和词库内最终 Bid 决策。 |
