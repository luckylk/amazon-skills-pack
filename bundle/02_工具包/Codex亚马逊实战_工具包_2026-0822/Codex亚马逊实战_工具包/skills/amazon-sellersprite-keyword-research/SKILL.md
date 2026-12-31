---
name: amazon-sellersprite-keyword-research
version: "4.0.0"
description: >
  卖家精灵单源关键词研究与 Keyword Package 2.0 生产 Skill。消费 SellerSprite/
  ExpandKeywords 导出和可选的本轮 SellerSprite MCP，保留月搜索量、月购买量、
  purchaseRate、SPR、标题密度、PPC 建议、Top ASIN、适配/型号复核、Listing 分池与
  广告候选池；所有值带 source_id/SHA-256/as_of/month/null 语义。purchaseRate 只作
  卖家精灵平台购买信号，不冒充 Amazon 广告 CVR。触发：卖家精灵词表、ExpandKeywords、
  SellerSprite 关键词、六维分类、keyword_package、广告分池。
---

# SellerSprite 关键词研究 4.0

## 目标与职责

把 Excel 中的需求、购买信号、竞争、PPC 与 ASIN 线索清洗成可审计的卖家精灵单源词包；不得把平台字段改名包装成 Amazon 账户事实。

让产物服务 Listing、Strategy 和 Builder；不得在本 Skill 决定最终 Campaign、预算、Bid、位置或上传审核。

## 执行前必读

1. `../_keyword_system_contract/references/keyword_package_2_contract.md`。
2. `references/sellersprite_source_contract.md`。
3. 当前 product profile/facts、确认竞品池、fitment 清单和合规黑名单。

## 运行边界

- `production`：可进入 Strategy/Builder 审核，但词包永远不授权上传。
- `demo_direct_run`：写 `DEMO_ONLY_NOT_UPLOADABLE`；演示 fitment/预算参数不能冒充生产事实。

无 SellerSprite MCP 不阻断 Excel 清洗。无产品事实时先做结构、字段和重复诊断，相关性、Listing/广告核心池保持 conditional。

## 标准作业流程

### Step 0｜运行身份、来源与月份

生成 `run_id/package_id/version`。逐文件登记相对路径、SHA-256、Sheet、导出 ASIN、站点、`as_of`、`period.month`、原始行数、字段单位和缺失率。

SellerSprite 的月搜索量、月购买量和 purchaseRate 必须保留来源月份。没有月份的值保留但标 `period_missing`，不能把它当当前月事实。

### Step 1｜单源与 MCP 真实性

本线只接受 SellerSprite 文件和 SellerSprite MCP。旧版“平级 MCP 可代验”取消：SIF、Sorftime、西柚信号应在 Strategy 的其他来源账本并列，不能写入本词包补空。

`mcp.status=used/partial` 必须有本轮真实调用日志；工具未暴露写 `skipped`，调用失败写 `failed`。MCP 返回和 Excel 原值用不同 source_id 并列，不覆盖。

### Step 2｜工作簿识别与标准化

识别主关键词表、`Unique Words`、`Asin` 和 Notes；保存实际 Sheet 名。清理中英文表头、货币、百分号、空格和范围；保留 source keyword 与原始值。

归一化同词合并为一个 record，所有原始行留 lineage。空值是 `null + missing_reason`；未返回与 0 严格区分。

### Step 3｜产品/位置/适配覆盖

动态检查：core、position、material、feature、target_object、fitment/spec、language/typo、brand。

车辆/设备型号、年份、部件号、尺寸和兼容声明只有在当前确认清单支持时才可进 Listing 或正式 Exact；否则进入 `fitment_review` 或 observe。不得用高搜索量替代适配事实。

### Step 4｜污染、品牌、IP 与守恒

使用词/短语边界；核心根优先。品牌/竞品品牌进入隔离与 brand review，禁止进入 Title/Highlights/Bullet/A+/ST。平台禁用词按证据否定；`blocked_claim` 只标 `claim_restricted`，不删除需求词。

每个 unique record 进入且只进入一个 disposition。守恒公式由统一 validator 复算；未知去向不得 handoff。

### Step 5｜指标语义与竞品覆盖

- `monthly_search_volume` 是月度需求信号，不改成周搜。
- `monthly_purchases` 是平台字段，不等于本品销量。
- `purchase_rate` 保留原值，semantic 必须为 `sellersprite_purchase_rate_not_amazon_ads_cvr`。
- 即使 `purchase_rate = monthly_purchases/monthly_search_volume` 可复算，它也不进入 `metrics.cvr`。
- SPR、标题密度、需供比、广告竞品数、Top3/总点击与转化份额都是平台竞争/集中度信号；不改名成 CVR、销量或利润。

共同覆盖仍只使用导出观察 ASIN 与已确认竞品池交集；Top10/相关 ASIN 不自动成为已确认竞品。

### Step 6｜六维和 Listing 分池

D1 材质/结构、D2 功能/机制、D3 场景、D4 人群、D5 对象、D6 意图逐词记录。Agents 旧版的 D1=品类/D6=属性不再使用，避免三条源线字段冲突。

输出 Title、Highlights、Bullet feature/scenario、Description/A+、ST candidates、Attributes、Q&A、fitment review。ST 这里只给候选，最终 249 UTF-8 bytes 由 Copywriter 验证。

### Step 7｜广告候选池

输出 `exact/exact_p1/exact_p2/phrase_feature/phrase_scenario/broad_discovery/observe`、Negative 和 ASIN pools。P1/P2 是词包证据层级，不等于 Amazon 账户出单验证。

PPC bid/range 仅是外部信号。SPR、title density、purchaseRate 的任何固定阈值都标 case default 或企业规则；不能据此在词库层直接决定高价抢位、暂停或最终 Bid。

### Step 8｜Hash 和验证

生成 JSON 语法 `.yaml` 并执行：

```powershell
python ..\_keyword_system_contract\scripts\keyword_package_contract.py finalize `
  --input 生成报告\keyword_package_sellersprite.yaml `
  --expected-source sellersprite `
  --report 生成报告\keyword_package_sellersprite.validation.json
```

validator 会拦截跨源 provider、缺 SHA/month、purchaseRate→CVR 偷换、MCP 假 used、null 无原因、数量不守恒、未知 ID/lineage、Demo 无标识和 Hash 漂移。

### Step 9｜报告与局部修订

报告必须覆盖：来源/月/字段、守恒、位置/fitment、污染/品牌/IP、全量核心与可定位全量词、六维、Listing/广告池、共同覆盖、缺失率、purchaseRate 口径、最强反方、data explanation 和下游引用。

后补 fitment 只重算适配记录、Listing/广告池与引用 Hash；后补某月导出只新增 source/version 并重算受影响指标，不重洗其他平台词包。

## Acceptance checks

### P0

- [ ] 文件 source_id/SHA-256/as_of/month/站点/单位可追溯。
- [ ] provider 全为 SellerSprite；没有跨平台补数。
- [ ] MCP used/partial 有本轮工具、时间、参数摘要、结果和返回量。
- [ ] purchaseRate 未写入 cvr，报告未称 Amazon 广告 CVR。
- [ ] null/0、月/周、SPR/集中度/转化率均未误映射。
- [ ] 原始→有效→去重→五类 disposition→records 守恒。
- [ ] fitment、品牌和合规词未进入不允许的 Listing/广告池。
- [ ] Pool ID、lineage、package Hash 与 handoff 引用一致。
- [ ] Demo/Production、数据解释窗口和 late revision 完整。

### P1

- [ ] Unique Words/位置根覆盖、竞品交集、六维/交叉入口可复核。
- [ ] 固定机会/竞价阈值已标来源，没有伪装平台硬规则。
- [ ] 最强反方说明为什么当前词包不能直接扩大投放。

所有勾选附路径、算式或计数。

## Handoff

```markdown
【本步完成】amazon-sellersprite-keyword-research 4.0
【词包】keyword_package_sellersprite.yaml（package_id/version/hash）
【数据月】<YYYY-MM> / missing=<N>
【MCP】used|partial|skipped|failed（本轮证据）
【守恒】raw=<N> / unique=<N> / retained=<N> / observe=<N> / isolated+negative=<N>
【下一步】选择本包后交 Strategy；Builder 仅消费该 Hash。
【边界】purchaseRate 是 SellerSprite 平台信号，不是 Amazon 广告 CVR；本词包不授权上传。
```

## 版本记录

| 版本 | 说明 |
|---|---|
| 4.0.0 | 单源 Package 2.0；强制月份/null/Hash/MCP 真实性和 purchaseRate 防误映射；保留 fitment、Listing 与广告池；取消平级 MCP 补空和词库内最终 Bid。 |
