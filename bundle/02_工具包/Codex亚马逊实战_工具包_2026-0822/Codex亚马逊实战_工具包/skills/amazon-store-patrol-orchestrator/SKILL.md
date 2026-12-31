---
name: amazon-store-patrol-orchestrator
version: "1.1.0"
description: >
  Amazon 上线后店铺巡检总控。连接领星 OpenAPI 或 Amazon 后台导出报表，执行日/周/月三层巡检，
  形成 snapshot/finding/reason/action/result/rule_feedback 闭环。只诊断、排序和生成待审核动作，不直接修改后台。
  触发：店铺巡检、每日运营体检、FBA 预警、广告健康周检、经营月复盘。
edition: salon-v2
author: 坚哥
brand:
  ecosystem: codex
---

# Amazon Store Patrol Orchestrator

## 统一资料接入约束（00C，必读）

开始本 Skill 前，若当前产品 run 存在 00C 资料接入报告或 Overlay，必须先读它们，应用其中的可用来源、事实边界、合规约束和 MCP 补数计划；再读取本任务产物并执行。用户已提供未整理资料但没有 00C 时，先执行资料接入，不要求用户整理。读取 ../../templates/data_intake_read_contract.md 作为权威规则。

## 场景边界

这是上线后的独立 Ops 深水链，不插入新品沙龙现场主链。它可消费 Launch Plan、广告计划和真实店铺数据，但不得因为巡检能力存在而拉长选品→上架流程。

本 Skill 只做只读取数、诊断、建议和复盘；删除广告、改 Bid/预算、创建 Campaign、补货下单等动作必须由用户审核后交相应 Skill 或人工执行。

## 数据连接器

优先级：

1. `lingxing_connector`：环境已配置时调用领星开放平台；只读取配置存在性/连接状态，不展示、复制或写入密钥；
2. `amazon_report_files`：业务报告、库存、订单、Listing、SP/SB/SD 报表作为无 API fallback；
3. `manual_snapshot`：用户提供关键数值时生成有限范围巡检。

连接失败不代表店铺异常；记录 `data_gap` 并用可用报表继续。不得编造实时数据。

## 资料包与首次快照

若当前 run 存在 `生成报告/runtime_data_overlay.yaml`，先读取 Ops 的 `store_baseline`、`advertising`、`listing` 与 `shared_rule` 条目。它们只能作为历史比较基线、命名/SOP 参考和异常阈值线索；真实店铺/广告/库存数据优先，不能用历史数替代今日数据。

没有资料包或没有历史基线时，直接创建 `Ops_首次店铺快照.md` 并标注 `baseline_status: first_snapshot`，不把缺基线当作阻断。资料包源目录只读，巡检产物仍写入当前产品 run。

## 统一巡检契约

运行前读取 `../../templates/store_patrol_contract.schema.yaml`。每个 finding 固定包含：

`snapshot → finding → reason → action → result → rule_feedback`

并附 scope、source_id、severity、confidence、owner、due_date、approval_status、observation_window、rollback_condition。

## 三层巡检

### 每日巡检

首屏给三个刺眼数字：昨日销售/订单变化、可售库存风险、广告花费或 ACOS 异常。随后检查销量脉搏、断货/库龄、Buy Box/在售状态、重大报错、预算跑空和红线告警。

### 每周巡检

检查 ASIN/SKU 自然与广告流量、Campaign→Ad Group→Target→Search Term 四层、预算利用率、CPC/CVR/CPA/ACOS、无效花费、出单词迁移、Listing 转化和退货/VOC。广告分析调用 `amazon-ad-report-analyzer`，变更回 `amazon-ad-campaign-builder`/Bulk。

### 每月巡检

检查产品线利润、现金流、库存周转、补货准确性、价格/促销、退货原因、内容迭代、Launch Plan 偏差和规则有效性。

## 原因与动作规范

一个异常至少列主因和一个替代解释，区分“数据已证实/运营推断/待验证”。动作必须写对象、幅度、保护条件、预期指标、观察窗、失败/回滚条件；禁止“优化广告”“提高转化”这类不可执行句子。

每轮先核验上一轮动作是否执行，再比较 3/7/14 天或业务自定义窗口。未执行不能评价动作效果；观察不足不能写成长期结论。

## 输出

- `生成报告/巡检/{date}_店铺巡检报告.md`
- `生成报告/巡检/{date}_patrol_snapshot.yaml`
- `生成报告/巡检/{date}_待审核动作清单.yaml`
- `生成报告/HTML/{date}_店铺巡检报告.html`（仅 `editorial-html-report`）

## acceptance_checks

- [ ] 数据源、时间窗、站点、店铺和 ASIN/SKU scope 明确。
- [ ] 自然与广告流量分开，事实/推断/建议分开。
- [ ] finding 可复算，reason 有替代解释，action 有保护/回滚条件。
- [ ] 核验上一轮 action 与 3/7/14 天 result。
- [ ] 凭据未写入报告/Skill/日志。
- [ ] 所有后台动作均为 pending approval，未自动执行。
- [ ] 若使用资料包，报告标明 source_id、时间窗、与本轮真实数据的差异及使用边界。

## Handoff

广告问题 → `amazon-ad-report-analyzer`；架构/出价 → `amazon-ad-campaign-builder`；改表 → `amazon-bulk-upload-troubleshooter`；Listing → `amazon-listing-copywriter`；库存/补货保留待审核动作，由用户选择企业系统或人工执行。
