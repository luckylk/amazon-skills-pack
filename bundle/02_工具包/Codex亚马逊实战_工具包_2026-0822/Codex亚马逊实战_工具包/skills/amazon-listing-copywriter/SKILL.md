---
name: amazon-listing-copywriter
description: >
  亚马逊 Listing 文案撰写技能。
  当用户需要撰写或优化 Amazon 产品标题、五点描述、产品描述、A+ Content、后台搜索词时触发。
  包括：(1) SEO 优化标题撰写；(2) 五点卖点结构化编写（深度适配 Alexa for Shopping）；
  (3) 产品描述/A+ 文案（Raw HTML 格式）；(4) 后台 Search Terms；
  (5) Q&A 种子问题；(6) 竞品文案结构拆解与差距分析。
  埋词策略基于 SIF 6 维标签自动映射。输出中英双语版本。
  也可由以下表述触发：「写文案」、「写标题」、「优化 Listing」、「写五点描述」、「撰写 A+」。
version: "3.11.0"

# === SKILL v2.0 标准字段 ===

# 数据源声明
data_source:
  modes:
    - mode: mcp
      priority: 1
      mcp_optional:
        - sorftime-mcp
        - sif-mcp
      fallback: true
      description: "可选：竞品文案/词信号；词库主路径由上游 keyword Skill 内嵌 MCP 完成"
    - mode: file
      priority: 2
      fallback: false
      description: "用户提供竞品 ASIN 或参考文案文件"
    - mode: auto
      priority: 3
      fallback: false
      description: "接收 sif/sellersprite-keyword-research 的 keyword_package.yaml"
  note: "优先消费 keyword_package；不依赖独立 sellersprite-mcp / amazon-keyword-research"

# 输入接口
input:
  required:
    - name: product_info
      type: user_text
      description: "产品名称/核心卖点/差异化点"
      examples: ["粘毛器", "pet hair remover roller"]
    - name: marketplace
      type: user_text
      default: "us"
      description: "目标市场站点"
  optional:
    - name: keyword_package
      type: yaml
      upstream: amazon-sif-keyword-research | amazon-sellersprite-keyword-research | amazon-xiyou-keyword-research
      description: "6维分类关键词包（SIF、精灵或西柚主证据线；字段遵循同一 keyword_package 契约）"
    - name: product_profile
      type: yaml
      upstream: amazon-market-research
      description: "产品画像 YAML（如有可获取差异化卖点）"
    - name: reference_asins
      type: user_text
      description: "竞品 ASIN 列表（用于竞品文案拆解）"
    - name: market_report
      type: markdown
      upstream: amazon-market-research
      description: "选品环节产出的市场报告（竞品结构/价格带/差异化机会）"
    - name: phase_s1_report
      type: markdown
      upstream: amazon-salon-workflow
      description: "阶段_S1_选品可行性研究报告；用于确认 go/pivot、供应链缺口与合规边界"
    - name: competitor_asin_pool
      type: yaml
      upstream: amazon-salon-workflow
      description: "竞品 ASIN 池；用于差异化对照、品牌隔离、PAT 候选，不得把竞品品牌写入 SEO"
    - name: keyword_report_html
      type: html
      upstream: editorial-html-report
      description: "可选词库 HTML 报告；用于人工复核关键词结构"
    - name: supplier_data_1688
      type: user_text
      description: "1688 产品数据：材质/规格/工艺/采购成本——卖点与规格段的事实依据"
    - name: product_facts
      type: yaml
      upstream: amazon-salon-workflow
      description: "03_product_facts.yaml；供应商回复合并后的当前产品事实，优先于历史企业资料"
    - name: category_overlay
      type: yaml
      upstream: category-adapter
      description: "类目属性、关键词维、Listing 强调和禁区"
    - name: enterprise_overlay
      type: yaml
      upstream: category-adapter
      description: "企业品牌语气、命名、禁用表达和已验证 SOP；不得覆盖产品事实与合规"
    - name: ip_risk_result
      type: markdown
      upstream: amazon-ip-risk-assessment
      description: "IP 侵权排查结果：敏感词/不可用元素黑名单，全文案自动规避"
    - name: voc_insights
      type: user_text
      description: "产品 VOC：评论高频好评点/痛点/顾虑——五点逐条回应的弹药"
    - name: listing_performance_snapshot
      type: file
      description: "可选：改版前后的曝光、点击率、转化率、加购率、收录或前台截图；仅用于验证计划和诊断，不得用缺失数据阻断文案输出"

# 输出接口
output:
  format: markdown
  schema_version: "2.0"
  structured:
    - name: listing_content
      type: markdown
      description: "完整 Listing 文案（中英双语）"
      filename: "07_Listing文案.md"
    - name: listing_content_html
      type: html
      description: "与 Markdown 同源的人工审阅版，不增加 MD 中不存在的事实"
      filename: "HTML/07_Listing文案.html"
    - name: listing_bullet_ledger
      type: yaml
      description: "逐条 Bullet 的事实、关键词、买家问题与 VOC 防御账本"
      filename: "07_listing_bullet_ledger.yaml"
    - name: listing_conversion_blueprint
      type: yaml
      description: "买家疑问、信息部署、主图+6副图、运营交接与验证计划的可机读蓝图"
      filename: "07A_Listing转化蓝图.yaml"
    - name: listing_validation_input
      type: json
      description: "确定性字符、字节和黑名单校验的可复跑输入"
      filename: "07B_Listing校验输入.json"
    - name: listing_validation_result
      type: json
      description: "确定性校验结果；含实际字符数、UTF-8 字节数、警告和失败项"
      filename: "07C_Listing校验结果.json"
  bilingual: true
  checklist:
    - "每条 Bullet 英文结尾有句号；建议 250–450 字符，不超过 500 字符"
    - "Item Highlights 总长 ≤125 字符"
    - "标题/Bullet/ST 标注字符数"
    - "无占位符残留"
    - "所有文案要素包含中英双语"
    - "每个核心买家疑问都有证据与文案/视觉落位，或明确未覆盖原因"
    - "07C_Listing校验结果.json 不含未处置的失败项"

# 下游 SKILL 衔接
downstream:
  - skill: amazon-listing-image-designer
    note: "文案后主副图"
  - skill: amazon-ad-report-analyzer
    note: "广告数据可反哺文案优化（出单词→埋词优先级）"
edition: salon-v2
edition_label: 实战版
release_tag: 2026-08-01
author: 坚哥
author_id: jiangge
brand:
  wechat_mp: 跨境者说干货
  knowledge_planet: 星空的跨境圈子
  series: Codex亚马逊实战
  ecosystem: codex
---


## ⛔ 场景库是文案的素材来源（v3.11.0 新增）

**动笔前先读 `生成报告/06B_场景库.yaml`**（由词库 Skill 产出，契约见 `../../templates/scene_library.schema.yaml`）。

场景库已经把「谁在什么情况下会买、痛点是什么、利益点挂哪条事实、对应哪些搜索词」整理好了。
**五点不要另起炉灶想卖点** —— 从场景库里取，并在埋词检查表标明每条 Bullet 用了哪个 `scene_id`。

| 场景卡字段 | 写进 Bullet 的哪一段 |
|---|---|
| 痛点 | Outcome 段的前半（买家为什么需要） |
| 利益点 | Outcome 段的后半（他得到什么） |
| 场景 / 人群 | Use Case 段 |
| 搜索词 | 埋词，且必须是该场景卡里列的词 |

**硬规则**：
- 五点整体须覆盖 **≥3 个不同 scene_id**，不得全部来自同一场景
- 场景卡里 `fact_status = blocked` 的利益点**不得**写进消费者可见文案
- 场景库缺失时（单点任务直接写文案），须在报告开头写明「未接场景库，卖点来源为 ___」

---
## 统一资料接入约束（00C，必读）

开始本 Skill 前，若当前产品 run 存在 00C 资料接入报告或 Overlay，必须先读它们，应用其中的可用来源、事实边界、合规约束和 MCP 补数计划；再读取本任务产物并执行。用户已提供未整理资料但没有 00C 时，先执行资料接入，不要求用户整理。读取 ../../templates/data_intake_read_contract.md 作为权威规则。

## 出品与归属（实战版）

| 项 | 内容 |
|---|---|
| 发行 | **实战版**（发布标签 **2026-08-01**） |
| 作者 | **坚哥** |
| 公众号 | **跨境者说干货** |
| 知识星球 | **星空的跨境圈子** |
| 运行环境 | **OpenAI Codex**（`~/.codex/skills`） |
| 包路径 | 本文件位于 `8.1-沙龙工具包` 打磨副本，跑通后再同步对外包 |

> 打开本文件即可确认作者与来源；转载或改装请保留本表。

---

# Amazon Listing 文案撰写（v3.6）

## 核心能力

1. **标题与 Item Highlights** — 用“产品身份 + 首要差异点”完成系统识别与买家首屏确认；标题总长严格不超过 75 字符（含空格），Highlights 总长不超过 125 字符。
2. **五点描述** — 以“总 + 分”结构回答一个明确买家疑问：先讲结果，再用结构、材质、参数或使用方式证明。
3. **产品描述** — Raw HTML 格式，含规格结构化、边界与 Q&A 候选。
4. **Search Terms** — 基于 6 维分池未覆盖词生成，≤ 249 UTF-8 字节，采用 ST 4 类长尾词框架。
5. **Q&A 候选** — 为高级 A+ FAQ、客服和前台答疑准备可核验的问题与答案，不伪造买家提问或评论。
6. **竞品维度覆盖分析** — 3-5 个竞品 × 15 维度对比表 + 批判诊断；**动笔前必做**，详见 `references/competitive-copy-methodology.md`。
7. **转化蓝图与验证** — 生成“买家疑问 → 证据 → 文案 → 主图+6副图 → 上线验证”的可机读交接件；只提出运营核查项，不擅自修改价格、配送、评论或关联模块。

---

---

## 写文案的方法论（强制先读 · v3.7.0 新增）

**执行前必读 `references/competitive-copy-methodology.md`。**

实测教训：上一版产出 19 个章节、351 行、189 表格行，**结构完整但文案不行**——因为 19 章里大多是流程合规（资料注入、企业基线落地、确定性校验、产物清单），真正的文案方法论几乎为零：竞品维度分析 0、关键词分级 0、标题结构拆解 0、可朗读测试 0、不适用词 0。

**流程合规 ≠ 文案质量。** 本 SKILL 正文管前者，方法论 reference 管后者，两者都必须做到。

### 六条硬规则（不可跳过）

> v3.9.0 追加四条最高优先级规则见下方 ⛔ 区块：三层事实模型、禁写不连坐、benefit gate、美国站单位与标题利用率。

1. **动笔前必须先做竞品维度覆盖分析** —— 3-5 个竞品 × 15 维度对比表，含**批判诊断**（每个竞品至少一条问题 + 一条可借鉴）。不看竞品怎么写就直接写，等于闭门造车。
2. **关键词必须分级 L1/L2/L3，并单列「不适用词」** —— 产品事实中标注 `missing` / `blocked_claim` / 未确认的属性，其关键词**一律不埋**。硬埋会导致差评；一条差评的损失远大于几次无效点击。
3. **标题与 Item Highlights 是分工不是溢出** —— 标题 = 核心大词 + 核心属性 + 材质；Highlights = 适配对象 + 材质 + 颜色 + 配件。**品牌名不进标题**（放品牌字段），适配对象与颜色一律移至 Highlights。两者**各出一张逐位置结构拆解表**。
4. **每条 Bullet 必含四项**：埋词说明 / Alexa 适配 / 结构分析（Outcome-Feature-UseCase 三段各是哪句）/ 防御哪条竞品差评。缺一即该 Bullet 未完成。
5. **可朗读测试 + 禁形容词堆砌** —— 每条 Bullet 大声读一遍，像念参数表或需要换气即重写。`premium` / `durable` / `high-quality` 类空洞词一律替换为可验证的具体信息。
6. **VOC → 防御卖点对照表为强制产物** —— 每条竞品高频差评都要有对应防御；产品确实做不到的如实留空并说明，不得假装已解决。

### ⛔ 最高优先级：消费者可见文案禁止内部备注（v3.8.0）

**实测问题**：v3.7.0 五点里出现 11 处免责声明用语 —— `without claiming a fixed capacity` / `not confirmed; check the sample` / `supplier paperwork remain the final material gate` / `This draft describes` / `confirm the final retail label before upload` / `intentionally left out`。B4 整条没有卖点，全程解释"100个/箱是箱规不是套装"。

**根因**：事实边界约束被过度执行，从「不得编造未确认事实」滑向了「**要声明我们没确认**」。

**硬规则：缺失的事实静默省略，绝不在消费者可见字段中提及。**

Title / Item Highlights / 五点 / 长描述 / ST / A+ 文案中**绝对禁止**出现：稿件状态（this draft/本稿）、确认状态（not confirmed/未确认/待确认）、内部流程（before upload/check the sample/供应商文件/箱规参考）、自我限定（without claiming/intentionally left out/不声称）、数据来源（supplied product facts）、闸门语言（final material gate/待样品验收）。

写完 grep 自检，命中数必须为 0。未确认事实的记录只进「待后续补充提醒」章节与 `03A_供应商数据补充清单.md`，不进文案。

> 与「不得编造」不冲突，是一体两面：**未确认的不写，也不写"我们没确认"**。
> 结果是文案只由已确认事实构成，缺口静默留白 —— 头部竞品的 Listing 里从不会出现"本款尺寸待确认"。

### 每条 Bullet 必须埋入核心词（v3.8.0）

v3.7.0 实测：Exact-P1 头部词在五点正文中几乎为零，B2/B3/B4 三条完全没有核心词，关键词只活在报告表格里。

| 位置 | 要求 |
|---|---|
| 每条 Bullet | 至少 1 个 **L1 核心词**，且在**前 80 字符内** |
| 五点整体 | Exact-P1 前 10 词中**至少 6 个**在正文出现 |
| 全大写引导词 | **买家收益 + 核心词**，不得只放核心词（v3.9.0 修正） |

**v3.9.0 修正**：上一版写"引导词含核心词"，实测被执行成**只放核心词** —— 五条全大写全是搜索短语、四条以 `BATHROOM` 起头，五点读起来像词表。

| ❌ v3.8.0 实际产出 | ✅ v3.9.0 要求 |
|---|---|
| `COTTON SWAB HOLDER FOR DAILY USE` | `SEE WHEN YOU'RE RUNNING LOW — CLEAR COTTON SWAB HOLDER` |
| `BATHROOM JAR FOR COUNTERTOPS` | `KEEPS DUST OFF — LIDDED BATHROOM JAR FOR COUNTERTOPS` |

**五条引导词不得有 3 条以上用同一个词起头。**

详见 `references/competitive-copy-methodology.md` §十、§十一、§十四。

### ⛔ 三层事实模型：可推导卖点必须写（v3.9.0 · 本版核心）

**实测问题**：v3.8.0 去掉免责声明后，**没有任何东西填补空出来的位置**。本品 `03_product_facts.yaml` 只有 4 项已确认事实（塑料本体 / 竹盖 / 10×10×11cm / 圆柱中号），五条 Bullet 分 4 个事实，必然重复注水 —— B2 整条讲外部占地尺寸、B4「呈现协调的视觉效果」、B5「自然融入日常使用」，全是描述不是卖点。

**根因：事实模型是二值的（已确认→可写 / 未确认→禁写），而卖点主要活在中间那一层。**

| 层 | 定义 | 处理 |
|---|---|---|
| **L-事实** | 供应商/页面/样品确认的可测量参数 | ✅ 直接写 |
| **L-推导** | 由 L-事实**必然推出**、**不含量化**、**样品测试无法证伪**的属性 | ✅ **必须写，卖点主要来源** |
| **L-未确认** | 需新证据才成立的参数或性能 | ❌ 静默省略 |

L-推导 判定三条**全中**才算：① 必然性（不需新数据）② 无量化（无数字/无最高级/无认证）③ 不可证伪（拿到样品不存在"测出来不是这样"）。

示例：透明→不开盖就知道剩多少；有盖→挡灰挡喷溅；竹木盖→暖木色压得住台面；圆柱无内角→内壁一擦到底；球形提钮→湿手单手掀盖。

### ⛔ 禁写清单不得连带封杀"功能定义"（v3.9.0）

**实测问题**：`airtight` 在 `prohibited_claims` 里，结果**「盖子挡灰」也一并没写** —— 而"盖子不密封、棉签受潮"是本类目最狠的差评之一，我们有盖子却没接住。同理 `cotton ball holder`（相关度 91.82）被以"容量未确认"否掉，但罐子装化妆棉是物理事实，不是容量声明。

> **硬规则：禁止声称某项性能 ≠ 禁止陈述该部件的本职功能。**

| 被禁的性能声明 | 仍可写的功能陈述 |
|---|---|
| airtight / 密封 | 盖上后挡灰、挡洗漱喷溅 |
| waterproof / 防水 | 塑料本体可湿布擦拭 |
| heavy duty / 承重 X kg | 硬质本体不塌陷变形 |
| 固定容量 / 10 oz | 可装棉签、化妆棉一类小物 |

**执行**：⛔ 禁写表必须增加一列「可保留的功能陈述」，写 `无` 也要显式写；能写的必须落到某条 Bullet。

### ⛔ 每条 Bullet 必须有买家收益（benefit gate · v3.9.0）

逐条问：**这句话让买家多知道了一件"对我有什么好处"的事吗？** 只讲长什么样、放哪里、多大 —— 是描述不是卖点。

命中即重写：整条只讲摆放位置 / 整条只讲外部尺寸 / 形容视觉但不说因此得到什么 / 复述产品名同义词。

**下限：五条中 ≥4 条的 Outcome 段必须是买家收益**（省事 / 干净 / 看得见 / 拿得顺手 / 台面好看）。

**贫事实规程**：已确认事实 < 5 项时，Bullet 取材配比 —— L-推导 ≥2 条、VOC 防御 ≥1 条、场景搭配 1 条、材质形态事实 1 条（唯一允许纯描述的一条）。

### ⛔ 意图关系覆盖与典型性闸门（v3.10.0 · 来自 Amazon COSMO 论文）

**必读 `references/cosmo-intent-relations.md`。** 来源是 Amazon 工程团队 SIGMOD-Companion '24 在产系统论文（6.3M 节点，搜索导航已上线 A/B，销售 +0.7%）。**应用到文案是项目推论，不得表述为平台官方建议。**

**1. 意图关系覆盖表为强制产物。** 论文 Table 2 给出 15 种关系：`is_a` `used_as` `capable_of` `used_for_func` `used_for_eve` `used_for_aud` `used_to` `used_on` `used_in_loc` `used_in_body` `used_with` `used_by` `xInterested_in` `xIs_a` `xWant`。动笔前逐行填，填不出的写"本品不适用"并说明，不得留空。

> **这是贫事实产品的主要解药**：L-推导（上一节）从物理属性补内容，意图关系从买家一侧补 —— 「谁在用 / 放在哪 / 和什么一起用 / 想解决什么」**完全不需要供应商签字**。4 条已确认事实撑不起 5 个 Bullet，15 条意图关系可以。

**下限**：五点整体覆盖 **≥6 种不同关系**，`capable_of` 与 `xWant` 各至少一条。

**2. 典型性闸门（比 benefit gate 更窄）。** 论文把质量拆成 plausibility（合理）与 typicality（典型），并指出典型 ≠ 合理 —— 买 Apple Watch 的典型意图是"它是智能手表"，不是"用来看时间"。Table 4：LLM 生成中 44.3% 合理但**只有 35.0% 典型**。

Amazon 流水线明确丢弃三类（§3.3.1），我们上一版三条全中：

| 论文过滤规则 | v3.9.0 实际命中 |
|---|---|
| 与标题**编辑距离过近** | B3「This round bathroom jar uses a…」 |
| **高频低熵**泛化表述 | B5「fits naturally into everyday routines」 |
| 语义上只是**同义改写** | B4「Bring a calm, coordinated look」 |

> benefit gate 问"有没有好处"；典型性闸门问"**这个好处是不是买这个品的主要理由**"。

**3. 五问自检（§3.3.2 原始标注问题，逐条 Bullet 过）**：① 完整句子？② 相关？③ **有信息量？** ④ 合理？⑤ **典型？** —— 第 ③⑤ 任一为否即重写。第 ① 题与 Alexa 完整句规则同源，两处独立印证。

**4. 意图必须写出来，不得裸属性收尾。** 论文 §4.1：相关性模型输入是 `[Query, Product, Knowledge]`，Product = 标题+描述+属性拼接，模型靠 Knowledge 桥接语义鸿沟（"winter clothes" 隐含"想保暖"）。推论：文案本身含意图表述则桥接距离更短。

**硬规则**：每条 Bullet 的 Feature 段后必须接 `so / which means / for` 引出的意图或结果。

**⚠️ 因果必须真实成立（v3.10.1 补丁）** —— 上一版实测把这条执行成了填空题：

> ❌ `The clear round body shows which everyday item is inside, **so** the medium 3.7 x 4.5 in profile gives you an easy outer-size reference`

透明能看见内容物，**所以**尺寸给你参考 —— 前后没有因果关系，`so` 是硬接的。而且"给你一个外部尺寸参考"是让买家自己去量，不是收益。五问自检该条却五项全 PASS，说明自检也没抓住。

**因果自检（逐条执行，写进报告）**：遮住 `so` 之后的半句，问"**由前半句能不能推出它**"。推不出即重写，不得靠连词伪装因果。

同时禁止把「给你尺寸参考 / 便于你规划位置 / 供你判断」当作收益 —— **那是把工作推给买家**，不是给买家好处。

| ❌ 裸属性 | ✅ 属性+意图 |
|---|---|
| Clear plastic body | The clear body lets you see when you're running low, **so** you refill before you run out |

**5. 三级颗粒度（§4.3.1 多轮导航）**：宽泛概念 → 品类子类 → 属性精修，三层都要有文本。与 L1/L2/L3 并存：分级管**位置**，颗粒度管**抽象层级**。

### ⛔ 美国站单位与标题利用率（v3.9.0）

| 项 | 硬规则 |
|---|---|
| 尺寸单位 | 美国站**英寸在前、厘米括号内**：`3.9 x 4.3 in (10 x 11 cm)`。只写 cm 判不合格 |
| 材质表述 | 买家词不用工程词：`Clear Plastic` 而非 `PS Plastic`；PS 只进后台属性 |
| 标题利用率 | Title **≥ 上限 80%**（75 → ≥60 字符）。上一版 52/75 白扔 23 字符 |
| 标题必含 | 核心大词 + **最具辨识度的外观/结构特征**（本品 = 竹盖 + 透明），不得只有材质与尺寸 |

### 输出必须包含的 9 段文案骨架（v3.10.2 修正：补回长描述）

```text
1 竞品维度覆盖分析表（含批判诊断）   6 Alexa 与 2026 新规检查清单
2 标题 + Highlights（含结构拆解）    7 新旧版本对比（改写既有 Listing 时）
3 五点（每条含四项）                 8 待后续补充提醒
4 埋词总检查表（L1/L2/L3 + 不适用词） 9 长描述（英文 Raw HTML + 中文纯文本）
5 VOC → 防御卖点对照表
```

这 9 段与本 SKILL 既有的流程章节**并存**，不互相替代。9 段缺任一段，文案判未完成。

### ⛔ 长描述不是可选项（v3.10.2）

**实测回归**：v3.7.0 引入 Harry 的「8 段骨架」时漏掉了长描述，并配了「缺任一段判未完成」的验收句。
于是 8 段成了被检查的那一套，SKILL.md 原有的「6 模块」（第 5/6 条就是长描述英文 HTML + 中文）没人查。
结果三个版本后长描述被完全挤掉：**v3.7.0 产出还有 §11/§12，v3.10.1 产出 `<p>` 计数 = 0**，且无任何报警。

**为什么行业习惯漏它**：品牌备案后 A+ 覆盖长描述展示位 → 买家看不到 → 认为不重要。

**为什么这个前提已不成立**：COSMO 论文 §4.1 明确写明相关性模型输入 `[Query, Product, Knowledge]` 中的
`P` = **标题 + 描述 + 属性拼接成的单一文本跨度**。长描述是检索文档的一部分，而且是**唯一能容纳完整语义句子的长文本字段** ——
标题 75 字符、Highlights 125 字符、五点有长度约束、ST 是关键词堆。在 AI 导购这条线上，长描述权重不是降了是升了。

**硬规则**：

| 项 | 要求 |
|---|---|
| 必出 | 英文 Raw HTML + 中文纯文本，两版信息逐段一致 |
| 质量闸门 | **与五点同规格** —— 同样过 R1 内部备注 / R2 典型性 / R3 benefit gate / 因果自检 |
| 意图关系 | 五点覆盖不到的关系（`used_for_eve`、`xInterested_in`、`used_by` 等）**在长描述里补齐** |
| L-推导 | 五点因篇幅放不下的可推导卖点，在长描述展开 |
| 禁止 | 把长描述写成五点的复述或参数罗列 —— 那等于浪费唯一的长文本检索位 |

**自检**：报告中 `<p>` 标签数 = 0 即判不合格。

---

## 输入链路：好文案 = 好输入（写之前先收料）

按下表收集输入，**收到什么用什么，不齐不阻塞**；但卖点相关内容必须落在真实输入上：

| 输入 | 来自 | 用在哪 |
|---|---|---|
| 市场报告 / 产品画像 | 选品环节（amazon-market-research） | 差异化卖点、价格带定位、目标人群 |
| 1688 产品数据 | 用户提供（材质/规格/工艺/成本） | 卖点的事实依据、规格段、价格话术 |
| 供应商补充数据清单 / S1 可行性报告 | salon-workflow | 不确定材质、尺寸、包装、承重、认证时作为缺口提示 |
| IP 侵权排查结果 | amazon-ip-risk-assessment | 敏感词/元素黑名单，输出前逐词自查规避 |
| 竞品 ASIN 池 | salon-workflow | 差异化对照、品牌隔离、PAT 候选；竞品品牌不得进入 SEO 字段 |
| 产品 VOC | 用户提供或评论分析 | 好评点进 Bullet 卖点、顾虑点逐条回应 |
| 关键词包 | amazon-sif-keyword-research、amazon-sellersprite-keyword-research 或 amazon-xiyou-keyword-research | 6 维埋词位置映射 |
| 类目/企业叠层 | category-adapter | 类目属性、企业语气、已验证禁区与表达优先级 |
| `runtime_data_overlay.yaml` 的 S2 条目 | salon-workflow | 历史关键词、否词、品牌语气和 Listing 参考；每项保留来源与使用边界 |

**硬规则**：① 卖点必须有出处（画像 / VOC / 1688 数据 / S1 报告），报告中标注来源；② 有 IP 黑名单时，标题/Highlights/五点/ST/描述输出前逐词自查；③ 有 VOC 时，五点必须标注各自回应的真实顾虑或好评点；④ 缺少材质、尺寸、承重、包装、认证等关键事实时，写“待供应商确认”，不得为了凑长度编数据。

### 运行时资料包注入（工作流与单独调用都必检）

运行前读取 state 中的 `profile_mode`、`enterprise_data_pack`、`生成报告/runtime_data_overlay.yaml` 的 S2 条目、`enterprise_overlay`、`category_overlay`、`overlay_version` 与当前类目的 `skill_patches/listing_copywriter.md`。只读取 overlay 指定文件，不重新扫描资料包。

当前产品 `03_product_facts.yaml` 与本轮词库优先于企业历史资料；Amazon 合规、IP 黑名单、75 字符标题、125 字符 Highlights 与事实真实性不可被资料包放宽。报告头部写本步注入摘要、source_id、时间窗与使用边界；无资料包写“按通用规则”。

---

## 输出格式规范

每个文案要素都必须包含以下两个部分，缺一不可：
```
🇺🇸 英文原文：[英文内容]
🇨🇳 中文翻译：[中文内容]
```

**报告结构规范（多变体强制格式）：**

当产品有 2+ 变体时，**必须按变体分开输出全套文案**，不得合并输出：
```
一、[变体A名称] [ASIN]
   1. 标题（🇺🇸 英文原文 + 🇨🇳 中文翻译）
   2. Item Highlights（🇺🇸 英文原文 + 🇨🇳 中文翻译，总长≤125字符）
   3. 五点描述（🇺🇸 英文原文 + 🇨🇳 中文翻译，每点标注埋入的关键词、事实来源、AI问题映射）
   4. Search Terms（≤249字节，标注本变体独用词+通用词）
   5. 长描述英文（HTML格式，用于直接粘贴到亚马逊后台）
   6. 长描述中文（纯文本格式，非HTML，用于阅读参考）

二、[变体B名称] [ASIN]
   （同上结构）
```

**关键词埋入规则：**
- 每个变体的标题/ST必须包含**该变体差异化关键词**（如颜色专属词）
- 通用词在ST中合并，变体独用词单独标注
- 报告正文中明确标注每个变体各埋了哪些关键词

**长描述格式规范：**
- **英文版 → HTML格式**：含 `<b>`, `<br>`, `<ul><li>` 等标签，用于直接粘贴到亚马逊后台
- **中文版 → 纯文本格式**：不含任何HTML标签，用于阅读参考

**报告保存规范：**
- 保存路径：`{output}/` 目录
- 同时输出 `.md` + `.html` 两个版本
- Markdown 与 HTML 文件均固定使用 `07_` 前缀；不得额外生成无编号的 `listing_content_*.md`

**Listing HTML 保真渲染契约（强制）：**
- `HTML/07_Listing文案.html` 由 `editorial-html-report` 负责排版，**不是摘要页**；不得把多个 SKU 的五点、长描述或标题合并为“共同事实边界”。
- HTML 必须逐 SKU、逐模块完整呈现 Markdown 的 6 个模块：标题及 Title Compliance、Item Highlights、五点（含关键词/事实来源/AI 映射）、Search Terms、英文 Raw HTML 长描述、中文长描述。
- HTML 必须完整呈现共用模块：六类 AI 提问映射、Q&A（Premium A+ 精选与前台备用分层）、后台属性、合规审计、输出前必检与待验证事实补写清单。
- 样式可以采用编辑/杂志风和导航，但不得以折叠、合并、只展示摘要、同上引用或省略号替代任何业务内容；Markdown 与 HTML 以内容逐项可交叉核对为验收标准。

**英文文案质量检查清单：**
- [ ] 每条 Bullet 英文结尾有句号（.）
- [ ] Title ≤75 字符；Item Highlights ≤125 字符；每条 Bullet 建议 250–450 字符且不超过 500 字符
- [ ] 标题/Highlights/每条Bullet/长描述/ST 标注了字符数或字节数
- [ ] 报告无占位符残留（`[待填写]`、`XXX` 等）
- [ ] 赠品配件信息已加入 Bullet 和长描述（如有）
- [ ] 所有文案要素均包含 🇺🇸 + 🇨🇳 双语

**ST 超字节时的处理流程：**
当 ST 超过亚马逊 250 字节限制时：
1. 在报告中标注哪些词可以精简，输出初稿 ST（含字符数）
2. 基于广告数据判断哪些词有搜索价值，进行精简
3. 精简后 ST 回传更新报告

---

## AI 购物助手适配方法（项目方法，不作平台官方断言）

本节的 Alexa / Cosmo / Rufus 等名称只用于描述本项目的“结构化、可回答、跨触点一致”写作方法；除非报告另附当期官方来源与日期，不得把本节写成平台已强制、算法已改版或内容必然影响排名的对外事实。

### 四个写作原则

1. **先识别身份**：标题先让系统和买家迅速知道“卖什么”，再安排一个事实支持的首要差异点；场景词不能挤掉产品类型。
2. **再回答顾虑**：Highlights 和五点分别承接标题未容纳的事实与购买阻断问题，不以关键词密度作为目标。
3. **跨触点一致**：标题、五点、长描述、属性、Q&A、图片和 A+ 对材质、尺寸、数量、适配范围的说法必须一致；没有证据的内容不写成事实。
4. **可追溯、可修订**：每个高风险声明能追溯到产品事实、VOC 或合规证据；后补资料只修订受影响位置。

---

## 埋词位置映射（6维标签 → Listing位置）

- D1材质 + D2卖点★★★ → Title 或 Highlights（优先保证产品类型与首要差异点在标题前段可识别）
- D2卖点★★★ → BP1
- D3场景×D5对象 → BP4（Alexa 场景优化）
- D4人群×D5对象 → BP5（情感共鸣）
- 未覆盖词 → Search Terms
- **场景词使用边界** → 只有场景本身构成产品身份或首要差异点时才进入标题；否则移入 Highlights、五点、图片或属性，不能让买家首屏看不到产品类型。

## 标题撰写规范与 5W 检查表（项目 75/125 工作标准）

- **强制先读规则**：执行标题任务前读取 `references/amazon-title-policy-2026.md`，以该文件为当前标题合规真源。
- **总长 ≤75 字符（含空格）**：标题只保留品牌、产品类型和首要差异点；规格、场景和兼容性优先下放到 Item Highlights、五点或属性字段。
- **目标长度 45–65 字符**：75 是硬上限，不是默认写满；Title 与 Item Highlights 合计按约 200 字符的信息预算安排，避免重复。
- **项目防堆砌约束**：① 同一个有意义词在标题中最多出现 **2 次**（介词/冠词除外）；② 避免特殊字符 `! $ ? _ { } ^ ¬ ¦`，品牌或型号原有字符需保留时在审计表说明例外依据。
- **卖点必须有出处**：产品画像差异化点 / VOC 高频好评点 / 1688 材质规格数据，三选一注明来源，不允许凭空编。
- **必须强制输出标题 5W 检查表**：
  - What（是什么）
  - For（用途）
  - Who（适用人群/对象）
  - Size（尺寸/规格）
  - Material（材质）

每个 SKU 必须紧跟一张 Title Compliance 表：最终英文标题、字符数、品牌、What、Primary Differentiator、For/Who/Size/Material 的“已写入/移至 Highlights/待确认”状态、关键词来源、事实来源、同词重复次数和禁用字符检查。5W 不要求全部硬塞进标题，而是要求每项都有明确安放位置。

## 五点描述 AI 友好度规范与矩阵映射

- **一条一个问题**：每条 Bullet 只解决一个明确的购买问题，例如“是否适配”“如何安装”“是否耐用”“包装里有什么”；不把所有功能塞进同一条。
- **总 + 分结构**：先用一句 `Outcome` 回答买家会得到什么结果，再用 `Feature` 解释由哪些结构、材质、参数或动作支撑，最后用 `Use Case` 落到具体场景。三层不必机械同句，但缺少任一层必须说明原因。
- **事实优先于密度**：核心词自然落在最相关的 `Outcome / Feature / Use Case` 中即可；禁止以“每词出现 3 次”或任何固定重复次数作为目标。
- **长度与信息密度**：每条 Bullet 建议 250–450 字符，不超过 500 字符；少于 250 字符时必须说明是因为数据不足或类目字段更适合放属性，不能输出空泛短句凑数。
- **买家问题 → Bullet 映射矩阵**：至少覆盖尺寸、材质、适用场景、使用方法、对比选择和常见问题排雷；若某类问题不适用，说明原因而不是硬编一条。
- **VOC 映射（有 VOC 输入时强制）**：每条 Bullet 标注它回应的真实评论顾虑/好评点——"主动回答用户顾虑"必须落在真数据上，不是想象的顾虑。

## ST 4 类长尾词框架

Search Terms 不仅是未覆盖词的堆砌，必须包含以下 4 类长尾组合：
1. 人群+用途 (如: renters [你的产品] stopper)
2. 问题+解决 (如: block under door noise)
3. 场景+规格 (如: 36 inch front door sweep)
4. 材质+用途 (如: silicone door weather stripping)

执行硬规则：

- 标题已索引的词根不得机械重复进入 ST；每个字节用于未覆盖词，并列出因标题已覆盖而删除的词。
- 不同颜色/规格变体的 ST 只保留本变体真实适用词，不埋其他变体属性。
- 每个候选词记录保留/删除原因；工艺不适配、套装误导、品牌/IP、事实不支持必须主动排除。
- 输出四类长尾各由哪些词承担；不足时写明缺哪一类，不用垃圾词凑满。
- 最终字符串做 UTF-8 byte 实测，≤249 bytes；同时输出去重前后和删词记录。

## 长描述执行细则

英文 Raw HTML 不是五点复读，按以下顺序完整展开：

1. 开篇定位：是什么、解决什么问题、给谁用。
2. 真实场景与购买痛点。
3. 产品通过什么结构/动作解决，怎样使用与维护。
4. 规格、材质、数量、包装与兼容边界的 `<ul><li>` 结构化区；未知事实写安全边界，不编数字。
5. 使用建议或限制收尾，不写促销话术。

英文正文建议 1000–1800 字符、不得超过 2000 字符。只允许 `<p> <b> <br> <ul> <li> <em>`；禁止脚本、样式、链接、表格和联系方式。每个块级标签在报告代码块中独立换行，方便审阅。中文版必须与英文逐段信息一致、纯文本无 HTML。标题、五点、长描述、A+、Q&A 的材质/尺寸/数量/适配范围必须逐项核对，不能出现第二种口径。

## A+ Content 设计交接规范

1. **模块顺序**：可按产品结构 → 核心功能 → 场景 → 对比/边界 → 品牌的顺序规划；实际顺序以购买阻断问题优先级决定。
2. **对比不是必选项**：只有存在可核验证据且不涉及竞品品牌、绝对化或误导性比较时，才提供“本品事实 vs 普通方案”的对比建议。
3. **图片文字边界**：文字只服务买家快速理解和品牌表达；不得承诺 OCR、搜索或推荐效果。所有文字仍需通过事实与合规审计。

## 后台属性字段拉满清单

提供针对产品的后台属性字段建议，确保 AI 索引无遗漏：
- Material (材质)
- Room Type (适用房间)
- Target Audience (适用人群)
- Special Feature (特殊功能)

## 文案就绪度审计（不输出无依据总分）

输出方案时，必须逐项给出“通过 / 条件通过 / 待补证据 / 不适用”及证据，而不是给出无法复核权重的 71/100、85/100 一类总分：

- 标题身份与信息迁移是否完整；
- Highlights 是否提供标题之外的增量事实；
- 五点是否各自回答一个买家问题并有事实/VOC 支撑；
- ST 是否覆盖未埋入的真实长尾词且已实测 UTF-8 字节；
- 属性、Q&A、图片和 A+ 是否与已确认事实一致；
- 7 图是否已分配不同购买疑问，且没有无证据的图文承诺。

## Q&A 候选与高级 A+ 交接建议

生成的 Q&A 是可供高级 A+ FAQ、客服和买家答疑使用的候选，不是伪造买家提问、评论或平台答案。由拥有相应权限的运营决定是否上线，且所有答案必须保持事实一致。

- **高级 A+ 最终上限按 5 组执行**：先生成 6–8 组候选，再选 5 组进入 Premium A+，其余作为买家 Q&A/客服模板备用。每个入选项写“购买阻断问题 + 入选理由 + 事实来源”；备用项写落选原因。优先尺寸、材质、适配、使用、包装等不回答就不敢下单的问题，已被正文讲透的内容不重复占位。
- **高级 A+ 布局策略**：高质量 Q&A 对可作为素材提供给设计/运营，在可用模块中呈现；每项保留事实来源和上线前复核要求。
- **种子问题方向**：用途场景类、人群适配类、对比选择类、价格价值类
- **示例问题**：
  - "适合什么类型的[你的产品]使用场景？"（人群/场景）
  - "可以清洗重复使用吗？能用多久？"（核心差异化）
  - "一次性 vs 可重复使用款哪个更划算？"（对比维度）
  - "[你的产品]不同规格/型号有什么区别？"（规格对比）
- **回答原则**：回答中必须包含完整的功能/规格信息，不能只说"是"

---

## 上下游 Skill 关系

### 上游（输入来源）
- `amazon-market-research` → 提供产品画像、竞品分析、用户痛点
- `amazon-sif-keyword-research` / `amazon-sellersprite-keyword-research` / `amazon-xiyou-keyword-research` → 提供 6 维 keyword_package（MCP/API 与字段边界已在上游 Skill 内处理）
- `amazon-ip-risk-assessment` → 提供合规排查结果、敏感词清单

### 下游（输出去向）
- `amazon-listing-image-designer` → 消费本 Skill 的文案，用于副图文案叠加
- `amazon-standard-aplus-designer` / `amazon-premium-aplus-designer` → 消费本 Skill 的文案结构

### 独立使用
本 Skill 也可独立调用，只需提供：产品基本信息 + 关键词列表（或让本 Skill 自动从上游获取）。

---
## 实战版 · 编排契约

### 版本

## 7·18 文案完整交付恢复契约

运行前读取 `../../templates/report_depth_and_demo_policy.md`。禁止把 Listing 报告压成一个标题、五个短句和几条备注。每个 SKU/变体必须完整交付并保留事实、关键词、合规和运营解释。

### 写前事实边界声明（强制）

先列：已确认事实、条件性事实、AI 推断、禁止写入内容、待供应商确认。尺寸、材质、承重、配件、认证、适配性和效果声明没有证据时不得写成确定事实，但演示模式应继续完成文案并用安全措辞，不要求用户反复授权。

报告末尾增加“待验证事实补写清单”：每条写字段、当前安全措辞、需要的证据、验证通过后补入的具体位置（SKU/Title/Highlight/BP/描述/属性/Q&A/图片）、将解除的购买阻断问题，以及验证失败时需要删除或改写的内容。后补数据只重算受影响模块，不要求整份 Listing 推倒重来。

### 每个 SKU 的完整输出块

1. Title：≤75 字符（含空格），输出字符数、模板拆解、核心词与差异点。
2. Item Highlights：3–5 个事实短句或短语，**总长**≤125 字符，输出实际字符数。
3. 五点：每点 `[大写英文卖点标题] + 中文翻译 + 场景/痛点/事实`，每点≤500 字符；给英文可上传版与中文审阅版。
4. 英文长描述：完整 Raw HTML，包含问题、机制、场景、规格/兼容、包装/使用、边界说明。
5. 中文长描述：与英文信息对齐，不得只给摘要。
6. Search Terms：≤249 UTF-8 bytes，去重、去品牌、去 ASIN、去标点；输出最终字节数和被删除词。
7. Attributes/Backend：逐字段给推荐值、来源和待确认项。
8. Alexa/Cosmo Q&A：直接回答尺寸、适配、使用、清洁、包装和限制，不编造事实。

### 关键词埋词账本

从 `keyword_package` 读取 Exact-P1/P2、Phrase、六维词和禁用词，输出“关键词 → Title/Highlight/Bullet/Description/ST/Attribute/Q&A”的去重映射。核心词未埋入必须解释，品牌/IP 黑名单不得进入消费者可见文案或 ST。

### 文案机制与场景

### 0711 Bullet 四联账本与声明证据链

运行前读取 `../../templates/listing_bullet_ledger.schema.yaml`，并强制生成 `生成报告/07_listing_bullet_ledger.yaml`。每个 SKU 的每条 Bullet 必须独立记录：

- `evidence_ids`：支撑规格、材质、数量、兼容性和性能描述的事实证据；
- `embedded_keywords`：本条实际埋入的 canonical 关键词及词库分池；
- `alexa_questions_answered`：本条直接回答的买家口语问题；
- `voc_defense`：本条对应的差评/误用/顾虑及防御方式；
- `outcome / feature / use_case`：结果、特征和具体场景三层表达，缺一需说明原因。

`unsupported_claim_terms` 必须单列，并与 `04_compliance_blacklist.yaml` 合并后执行剔除。没有 evidence_id 的数字、比较级、兼容性、承重、耐用、防水/防火/无毒等声明不得写成事实；可以改写为待验证占位，但不得悄悄补数。

Alexa/Cosmo/Rufus 等章节属于本项目的“AI 购物助手适配方法”，不是对平台算法的未经核验官方断言。除非有当期官方来源和日期，否则报告必须标注为项目方法或待官方复核，不得以“平台已强制”口吻对外宣称。

每个核心卖点至少写清：谁在什么场景遇到什么问题、产品通过什么结构/动作解决、买家得到什么可验证结果、边界是什么。避免只写形容词和口号。

### 0723 Listing 转化蓝图与上线验证（强制）

运行前读取：

- `../../templates/listing_conversion_blueprint.schema.yaml`：决定 `07A_Listing转化蓝图.yaml` 的字段；
- `references/listing-conversion-system.md`：决定“系统识别、买家理解、运营交接、验证诊断”的范围；
- `../../templates/listing_bullet_ledger.schema.yaml`：决定五点的逐条事实链。

必须生成 `生成报告/07A_Listing转化蓝图.yaml`，至少包含：

1. `buyer_questions`：每个购买疑问的来源（关键词 / VOC / 竞品 / 产品事实）、优先级、证据 ID 与是否已解决；
2. `information_deployment`：产品身份、型号、变体、材质、尺寸、场景和差异点分别落在 Title、Highlights、Bullet、Description、Attribute、Q&A 或 Image 的位置，避免跨字段机械重复；
3. `visual_brief`：IMG01 主图 + IMG02–IMG07 副图各自要解决的买家疑问、事实证据、画面内容、允许的图中文字、手机端阅读点与禁止表达；主图必须保持白底、无叠字的图片规则；
4. `operational_handoffs`：Review、价格/促销、配送、关联模块等前台触点只生成“需核查的证据、负责人和风险”，不得在本 Skill 内修改店铺、评论、价格、库存或广告；
5. `validation_plan`：记录改版基线、改动日志、收录检查、曝光/CTR/CVR/加购率的诊断假设、最短观察窗口和可选的用户验证；没有真实数据时标为 `not_measured`，不能编造验证结论。

每个图位必须对应一个优先购买疑问；若某卖点不适合以图片表达，写入 `not_visualized_reason`，不要为凑满七张图制造无证据画面。`amazon-listing-image-designer` 必须消费该蓝图，但仍以产品事实、IP 黑名单与图片合规为最终约束。

#### 确定性字符/字节校验

生成 `07B_Listing校验输入.json`，再执行：

```text
python scripts/validate_listing_copy.py --input "{产品目录}/生成报告/07B_Listing校验输入.json" --output "{产品目录}/生成报告/07C_Listing校验结果.json"
```

校验器按 Unicode code point 计 Title、Highlights、每条 Bullet，按 UTF-8 计 Search Terms 字节，并检查黑名单、特殊字符、标题词重复和 Title/Highlights 增量信息。它不替代产品事实、类目风格或平台规则判断；任何 `fail` 必须在交付前修复，`warn` 必须在报告中解释。

### 统一自检

- [ ] 每个 SKU 都有 Title、Highlights、五点、双语长描述、ST、Attributes、Q&A。
- [ ] Title/Highlights/五点逐项字符校验，ST UTF-8 字节校验。
- [ ] 每个 SKU 有 Title Compliance 表；标题目标 45–65 且硬上限 75，移出标题的信息已明确安放到 Highlights/五点/属性。
- [ ] 英文长描述 1000–1800 字符为目标且不超过 2000，只使用白名单 HTML；中文逐段同源。
- [ ] ST 已做零标题重复、四类长尾覆盖、变体隔离、主动排除和最终 249-byte 实测。
- [ ] Q&A 已拆为 Premium A+ 精选 5 组和备用组，并写明入选/落选原因。
- [ ] 事实、推断、待确认和禁止词边界清楚。
- [ ] 关键词埋词账本与 keyword_package 对得上。
- [ ] 没有品牌词、绝对化、医疗/认证暗示或无证据性能声明。
- [ ] 英文与中文信息一致，HTML 未摘要化、未合并 SKU、未折叠正文。
- [ ] HTML 只用 `editorial-html-report`。
- [ ] `07A_Listing转化蓝图.yaml` 已把买家问题、证据、文案、7 图和运营核查项连接起来。
- [ ] `07B_Listing校验输入.json` 与最终文案同源，`07C_Listing校验结果.json` 不含未处置的 `fail`。
- [ ] 改版后验证只陈述已测量事实；未测量的收录、曝光、CTR、CVR、加购率明确标为 `not_measured`。

P0 模块缺失时必须补写，不得交付“简版”。
**3.0.0** salon-v2
> 当前执行以 frontmatter `version` 为准；本段保留历史版本标注用于回溯。

**3.4.0** 三方融合：恢复 Title/Highlights 信息预算、逐 SKU Title Compliance、长描述五段式与 HTML 白名单、ST 零重复/四类审计、Premium A+ Q&A 5+备用、待验证事实定点补写。

**3.6.0** 转化闭环融合：买家疑问—证据—文案—主图+6副图蓝图、运营触点只交接不越权、确定性字符/字节校验与上线验证计划。

### 硬规则（覆盖正文中任何旧长度表述）
- Title **总长 ≤75 字符（含空格）**，同词 ≤2 次；输出中英双语并报告实际字符数
- Item Highlights **总长 ≤125 字符（含空格）**，承接被标题移出的核心事实
- Bullet 功能开头；每条建议 250–450 字符且不超过 500 字符；有 VOC 则映射真痛点；无真实数据不得编规格
- ST ≤249 bytes，无品牌、无 blacklist 词
- 必须消费 `keyword_package` + `product_profile` + `04_compliance_blacklist.yaml`；建议同时消费 S1 报告、`03_product_facts.yaml`、competitor_asin_pool 与企业/类目叠层

### 输出
- 统一写入 `{产品目录}/生成报告/07_Listing文案.md` + `{产品目录}/生成报告/HTML/07_Listing文案.html`
- 同时写入 `07_listing_bullet_ledger.yaml`、`07A_Listing转化蓝图.yaml`、`07B_Listing校验输入.json` 与 `07C_Listing校验结果.json`
- MD、HTML、账本、蓝图与校验结果必须同源；五类产物都存在且校验无未处置失败，才把 `listing_copy` 标为完成
- Listing HTML 仅调用 `editorial-html-report`，且执行上方“Listing HTML 保真渲染契约”；该 Skill 只负责视觉编排，不得重写、压缩或删减 Listing 业务交付。
- state → next image-designer 或 premium-aplus

### Handoff

| 版本 | 说明 |
|---|---|
| 3.8.0 | **实测修正**：消费者可见文案禁止内部备注（v3.7.0 产出 11 处免责声明写进五点，B4 整条无卖点）；每条 Bullet 强制埋 L1 核心词且在前 80 字符内，引导词须含核心词 |
| 3.11.0 | **接入场景库**：动笔前读 `06B_场景库.yaml`，五点素材从场景库取而非另起炉灶；须覆盖 ≥3 个 scene_id；blocked 利益点不得进消费者可见文案 |
| 3.10.2 | **补回长描述（v3.7.0 引入的回归）**：Harry 8 段骨架无长描述，却配了「缺任一段判未完成」的验收句，压过了 SKILL.md 原有 6 模块规范；三版后长描述被完全挤掉（v3.10.1 产出 `<p>`=0）。改为 **9 段骨架**，长描述与五点同规格过质量闸门；并写明理由 —— COSMO §4.1 的检索文档 `P` = 标题+描述+属性拼接，长描述是唯一能容纳完整语义句子的长文本字段，AI 导购时代权重升高而非降低 |
| 3.10.1 | **因果自检补丁**：v3.10.0 的「Feature 后必须接 so」被执行成填空题 —— B4 出现「透明可见内容物 so 尺寸给你参考」这种硬接因果，五问自检仍五项全 PASS。新增：遮住 so 后半句，问"由前半句能不能推出它"；并明确禁止把「给你尺寸参考/便于你规划」当作收益（那是把工作推给买家） |
| 3.10.0 | **吸收 Amazon COSMO 论文（SIGMOD '24 在产系统）对账 7/9**：新增 references/cosmo-intent-relations.md。① 15 种意图关系覆盖表为强制产物，是贫事实产品的主要内容来源（不依赖规格确认）；② 典型性闸门 —— 论文明确丢弃「与标题近重复 / 高频低熵 / 同义改写」三类，v3.9.0 的 B3/B4/B5 三条全中；③ §3.3.2 五问自检；④ 裸属性不得收尾，须接 so/which means 引出意图；⑤ 多轮导航三级颗粒度。边界：论文未就 Listing 写法给建议，应用为项目推论 |
| 3.9.0 | **三层事实模型 + 禁写不连坐 + benefit gate**：v3.8.0 去掉免责声明后没东西填补空位，4 项已确认事实撑 5 条 Bullet 必然注水（B2 整条讲外部尺寸、B4/B5 空）。新增 L-事实/L-推导/L-未确认 三层，L-推导 为卖点主要来源；`airtight` 被禁不等于「盖子挡灰」被禁（本类目最狠差评因此漏接）；每条 Bullet 过 benefit gate，≥4 条 Outcome 须为买家收益；贫事实取材配比；引导词改为「收益+核心词」（上版被执行成只放核心词，五条读起来像词表）；美国站英寸在前、标题利用率 ≥80%（上版 52/75） |
| 3.7.0 | **补齐 Harry（0711沙龙）文案方法论（对账 7/7）**：v3.5.0 实际只收 2/7，漏掉的四项全为「方法/纪律/自检」类（无字段可挂）。本版新增 references/competitive-copy-methodology.md 与六条硬规则：竞品15维度分析+批判诊断、L1/L2/L3分级+不适用词、二段式标题分工与结构拆解、Bullet四项、可朗读测试与禁形容词堆砌、VOC防御表；输出加 8 段文案骨架。附完整融合对账表 |
| 3.6.0 | 0723 融合：买家问题—证据—文案—7图蓝图、前台运营只交接、确定性字符/字节校验与验证计划 |
| 3.5.0 | 0711 融合（**实际对账 2/7**，v3.7.0 已补齐）：已收 Bullet 四联账本、Outcome-Feature-Use Case、unsupported claims 边界；未收竞品维度分析、L1/L2/L3分级、不适用词、标题结构拆解、可朗读测试 |
| 3.4.0 | 7·18 文案完整交付与 HTML 保真恢复 |
```markdown
【本步完成】amazon-listing-copywriter
【下一步 Skill】amazon-listing-image-designer
【推荐口令】基于生成报告/07_Listing文案.md、07A_Listing转化蓝图.yaml、07C_Listing校验结果.json、01_product_profile.yaml、03_product_facts.yaml 和 visual_playbook 出主图+6副图方案；逐图消费买家疑问与事实证据，遵守主图无叠字、叠字合规和黑名单
【MCP】not_required（若补充竞品词信号则写 used: <实际数据源>）
```
