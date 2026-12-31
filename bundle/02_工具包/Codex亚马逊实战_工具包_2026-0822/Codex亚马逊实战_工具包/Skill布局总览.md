# Skill 布局总览

> **这份文件回答一个问题：这些 SKILL 在亚马逊运营 SOP 系统里各挂在哪、怎么装。**
> 学员包里是 **29 个**。挂位表里另有 2 个不随包发放：
> `lingxing-erp-connector`（要接你自己的领星凭据，模板在包里没有、也用不上）、
> `claude-vision-skill`（给无视觉底模用的，Codex 自带视觉，不需要装）。
> 依据：`skills\` 各 SKILL.md、`amazon-salon-workflow`（S1–S4 步骤表）、
> `amazon-ops-workflow`（五场景）、`codex-amazon-salon-quickstart`（入口路由）。
> 生成日期：2026-08-22 沙龙筹备期。版本基线：`整合记录_20260810.md`。

---

## 一、架构分四层，SOP 是中间两层

```
┌─ ① 入口层（1 个）───────────────────────────┐
│  codex-amazon-salon-quickstart               │
│  「启动实战」→ 先出选择卡：全链 or 单点        │
└────────────────┬─────────────────────────────┘
                 ↓ 路由
┌─ ② 总控层（2 个）───────────────────────────┐
│  amazon-salon-workflow  ← 沙龙全链总控 S1→S4 │
│  amazon-ops-workflow    ← 运营五场景 A~E 总控 │
└────────────────┬─────────────────────────────┘
                 ↓ 按阶段/场景点名调用
┌─ ③ 业务 SKILL（23 个，按 SOP 环节挂位）───────┐
│  S1选品 / S2词库文案 / S3视觉 / S4广告 / Ops  │
└────────────────┬─────────────────────────────┘
                 ↓ 所有环节共用
┌─ ④ 支撑 SKILL（4 个：HTML×2 / 建Skill / 看图）┐
└──────────────────────────────────────────────┘
```

> **「布局」的本质**：不是把 SKILL 按阶段重新分文件夹 —— Codex 只认
> `.codex\skills\<名字>\SKILL.md` 的**平铺结构**，分了子目录它就不认了。
> 布局 = **每个 SKILL 在 SOP 里有自己的挂位**，由总控按步骤表点名调用。

---

## 二、SKILL 完整挂位表

### ① 入口 + ② 总控（3 个）

| 挂位 | SKILL | 职责 |
|---|---|---|
| 入口 | `codex-amazon-salon-quickstart` | 全链/单点选择卡；「全」/「只」区分全链与单段；统一资料接入 00C |
| 总控·全链 | `amazon-salon-workflow` | 沙龙教学全链总控：S1 选品 → S2 词库文案 → S3 视觉 → S4 广告 → 视频 |
| 总控·运营 | `amazon-ops-workflow` | 运营五场景：A 新品上架 / B 老品修复 / C 广告优化 / D 供应链 / E 巡检 |

> 两个总控并存不冲突：沙龙现场走 salon-workflow；生产/运营日常走 ops-workflow。

### ③ 业务 SKILL（按 SOP 环节）

#### S1 选品与可行性（4 个 + 2 深水）

| 挂位 | SKILL | 职责 |
|---|---|---|
| S1·市场 | `amazon-market-research` | 市场穿透、product_profile、财务复算（含供应商回填后复算） |
| S1·供应链 | `alibaba-supplier-evaluation` | 1688 供应商七维评估、短名单（≥5 家）、首选供应商 |
| S1·抓取 | `1688-product-detail-scraper` | 1688 商品详情抓取（**网页半辅助流程**，不调 1688 MCP） |
| S1·合规 | `amazon-ip-risk-assessment` | IP 排查、专利分析、合规黑名单、产品级 IP 决策 |
| S1 深水 | `amazon-product-development-prd` | 差异化开发 PRD（S1 后可选，不阻断主链） |
| S1 深水 | `amazon-launch-plan` | 上市、现金流、库存补货计划（上线前可选） |

#### S2 词库与文案（4 个 + 1 契约 + 1 叠层）

| 挂位 | SKILL | 职责 |
|---|---|---|
| S2·词库 | `amazon-sif-keyword-research` | SIF 单源词库清洗（Keyword Package 2.0） |
| S2·词库 | `amazon-sellersprite-keyword-research` | 卖家精灵单源词库（同上） |
| S2·词库 | `amazon-xiyou-keyword-research` | 西柚单源词库（同上，逐词×ASIN 证据） |
| S2·契约 | `_keyword_system_contract` | ⚠️ 不是 SKILL —— 三条词库线共享的 Schema/Hash/守恒契约，必须与 Skill 同级 |
| S2·文案 | `amazon-listing-copywriter` | Listing 九段文案 + Bullet 四联账本 |
| S2·叠层 | `category-adapter` | 类目/企业经验沉淀为长期 adapter（资料包加载本身不需要它） |

> 三条词库线**按导出来源选一**，不静默混表；总控在 S2 第 3 步自动检测
> `关键词导出/SIF|卖家精灵|西柚找词` 三文件夹，用户放哪个走哪条。

#### S3 视觉（4 个 + 视频 1 个）

| 挂位 | SKILL | 职责 |
|---|---|---|
| S3·基准 | `amazon-visual-benchmark-learner` | 竞品视觉基准 → visual_playbook（**不出图**，只出规范） |
| S3·主副图 | `amazon-listing-image-designer` | 主副图出图提示词 + 垫图资产包 |
| S3·A+ | `amazon-premium-aplus-designer` | 高级 A+（**沙龙演示默认**） |
| S3·A+ | `amazon-standard-aplus-designer` | 标准 A+（备选，学员无 Premium 资质时自用） |
| S3·视频 | `amazon-product-video-director` | 产品视频：垫图→分镜→关键帧→站外生成→回填验收（**全链最后一步**） |

#### S4 广告闭环（5 个，⛔ 顺序不可乱）

| 挂位 | SKILL | 职责 |
|---|---|---|
| S4·策略 | `amazon-ad-strategy-architect` | **广告链唯一入口**：策略层，出 `ad_strategy_brief.yaml` + `strategy_review.yaml` |
| S4·架构 | `amazon-ad-campaign-builder` | 已审策略 → 版本化 `ad_plan.yaml` + 架构审核 |
| S4·Bulk | `amazon-bulk-upload` | 已审 Plan → Bulk 候选 + manifest（仅 `SP_V1`） |
| S4·校验 | `amazon-bulk-upload-troubleshooter` | 上传前校验、发布审核、Processing Report 处理 |
| S4·分析 | `amazon-ad-report-analyzer` | 报表清洗、分层诊断、动作候选（上线跑数后回环） |

```
词库(三选一) → strategy-architect → [审核①strategy_review]
→ campaign-builder → [审核②architecture_review]
→ bulk-upload → bulk-upload-troubleshooter → [审核③bulk_release_review]
→ 你自己上传 → Processing Report → report-analyzer → 回策略层出新版本
```

> ⛔ **不再直连 campaign-builder**：4.0 起硬性要求策略件，缺了直接硬停。
> 三道审核（strategy / architecture / bulk_release），缺一不可。

#### Ops 场景 E 巡检（2 个）

| 挂位 | SKILL | 职责 |
|---|---|---|
| Ops·E | `amazon-store-patrol-orchestrator` | 上线后店铺巡检：自然/广告流量、四层结构、Listing、退货 VOC |
| Ops·E | `lingxing-erp-connector` | 领星 ERP 连接（真实店铺数据接入）｜⛔ 不随学员包发放 |

### ④ 支撑 SKILL（4 个，所有环节共用）

| 挂位 | SKILL | 职责 |
|---|---|---|
| 支撑·HTML | `github-tabler-html-report` | **只出 S1 综合报告 HTML**（表格风，唯一指定） |
| 支撑·HTML | `editorial-html-report` | **其余所有 HTML**：词库、Listing、IP、供应商、视觉、广告、老板页 |
| 支撑·元工具 | `skill-creator` | 建/升级 SKILL；总控发现环节缺 Skill 时引导创建 |
| 支撑·视觉 | `claude-vision-skill` | 底层模型无原生视觉时，调 vision.js 识别图片｜⛔ 不随学员包发放（Codex 自带视觉） |

> **HTML 路由硬规则**：仅「产品可行性综合报告」允许且必须用 `github-tabler-html-report`；
> 其余一律 `editorial-html-report`；⛔ 不得在同一产物上混用两种 HTML Skill。

---

## 三、物理安装（布局的落地）

```
① skills（29 个目录） →  平铺到  %USERPROFILE%\.codex\skills\     一次装好，全局通用
② templates（38 个契约）→ 每个项目目录下  {你的项目}\templates\     ⛔ 最容易忘的
```

**三条铁律（任何一条破了都会翻车）：**

```
① 必须本地物理盘 —— ⛔ 网络盘/映射盘/\\ 开头共享路径：Codex 沙箱访问不了，
   报 267（ERROR_DIRECTORY），重试无效
② 路径越短越好     —— 例：D:\ck
③ 在能看见 templates、skills 的那一层打开 Codex —— 开错层路径全歪
```

**检查**：双击项目目录里的 `检查装好没有.bat`，看到「全部就位，可以开始」才算好。

---

## 四、⛔ 两个坑（发包前必查 —— 这一节是发包人自查记录，学员可略过）

### 1. 冗余目录：`20260810最新SKILL过渡\`

与工作副本 `skills\` **内容实质完全一致**：22 个目录逐字节相同、
9 个仅差 `__pycache__/*.pyc` 运行缓存（Python 自动生成，非内容差异），
真实内容差异为 0。`整合记录_20260810.md` 已声明 `skills\` 是唯一工作副本。

⛔ **别把这个「过渡」目录发出去** —— 学员会装错副本、版本对不上。
要发就发 `skills\` 一份。

### 2. 改名/新增 SKILL 的接线规矩

`skill-creator` 创建的每个新 SKILL，最终都要能被 `amazon-ops-workflow` 调度，
并清楚自己在场景 A/B/C/D 中的位置；能被 `amazon-salon-workflow` 调度则写清 step_id。
改挂位 = 改总控的步骤表，⛔ 不能只动 SKILL 自己。

---

*本文件由工具包整理生成，随 8.22 沙龙工具包发放。*
