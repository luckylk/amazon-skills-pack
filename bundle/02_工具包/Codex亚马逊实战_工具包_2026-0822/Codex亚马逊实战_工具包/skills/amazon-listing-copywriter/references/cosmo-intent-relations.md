# COSMO 意图关系与典型性（Amazon 官方系统 · 文案侧应用）

> 来源：Yu et al., *COSMO: A Large-Scale E-commerce Common Sense Knowledge Generation and Serving System at Amazon*, SIGMOD-Companion '24
> 文件：`企业资料包模板/…/00_共享规则/cosmo-amazon.pdf`（13 页）
> 吸收日期：2026-07-27　定位：**内容生成来源 + 质量闸门**，不是流程契约

## 这份材料的分量

不是自媒体解读，是 **Amazon 工程团队自述的在产系统**：6.3M 节点 / 29M 边 / 18 品类，
已在 Amazon 搜索导航上线 A/B（约 10% 美国流量），**销售额 +0.7%、导航互动率 +8%**。

### 边界声明（必须遵守）

| 论文说了 | 论文没说 |
|---|---|
| 15 种意图关系是系统建模买家意图的方式 | 卖家在 Listing 里写这些关系会提升排名 |
| 相关性模型输入是 `[Query, Product, Knowledge]`，其中 Product = 标题+描述+属性拼接 | 具体权重或写法建议 |
| 过滤掉与标题近重复、高频低熵的解释 | 标题字数、五点条数等格式规范 |
| 应用在搜索相关性 / 会话推荐 / 搜索导航 | Rufus / Alexa 的具体实现 |

> **本文件的应用是项目推论**：既然商品文本 `P` 会与查询、意图知识一同进入 cross-encoder，
> 那么把意图关系**显式写进文案**，就是把桥接工作从模型侧挪到文案侧。
> 这是合理推断，**不得表述为平台官方建议**。

---

## 一、15 种意图关系（Table 2 原表）

| 关系 | 尾节点类型 | 论文原例 |
|---|---|---|
| `used_for_func` | 功能 / 用途 | dry face |
| `used_for_eve` | 事件 / 活动 | walk the dog |
| `used_for_aud` | 人群 | daycare worker |
| `capable_of` | 功能 / 用途 | hold snacks |
| `used_to` | 功能 / 用途 | build a fence |
| `used_as` | 概念 / 品类 | smart watch |
| `is_a` | 概念 / 品类 | normal suit |
| `used_on` | 时间 / 季节 / 场合 | late winter |
| `used_in_loc` | 地点 / 设施 | bedroom |
| `used_in_body` | 身体部位 | sensitive skin |
| `used_with` | 互补物 | surface cover |
| `used_by` | 人群 | cat owner |
| `xInterested_in` | 兴趣 | herbal medicine |
| `xIs_a` | 人群身份 | pregnant women |
| `xWant` | 想做的事 | play tennis |

### 为什么这对「贫事实产品」是解药

v3.9.0 定位的病因是：已确认事实只有 4 条，5 个 Bullet 必然注水。
L-推导（§十二）从**物理属性**一侧补内容；**意图关系从买家一侧补内容，且完全不依赖规格确认**。

一个只知道"透明塑料 + 竹盖 + 9.5×11.5cm"的产品，照样能填满 15 条关系 ——
因为「谁在用」「放在哪」「和什么一起用」「想解决什么」都不需要供应商签字。

### 意图关系覆盖表（强制产物）

动笔前逐行填，**填不出的写"本品不适用"并说明**，不得留空跳过：

| 关系 | 本品取值 | 落位 |
|---|---|---|
| `is_a` / `used_as` | | Title / Highlights |
| `capable_of` | | Bullet（核心） |
| `used_for_func` | | Bullet |
| `used_in_loc` | | Bullet / Highlights |
| `used_with` | | Bullet / ST |
| `used_by` / `xIs_a` | | Bullet |
| `xWant` | | Bullet 的 Outcome 段 |
| `used_for_eve` / `used_on` | | Bullet / A+ / 季节性文案 |
| `xInterested_in` | | A+ / 长描述（风格调性） |
| `used_for_aud` / `used_in_body` / `used_to` | | 视品类，可判不适用 |

**下限**：五点整体至少覆盖 **6 种不同关系**，且 `capable_of` 与 `xWant` 必须各至少一条。

### 本品填表示例（棉签收纳罐）

| 关系 | 取值 |
|---|---|
| `is_a` | cotton swab holder / bathroom storage jar |
| `used_as` | apothecary jar, bathroom canister |
| `capable_of` | 装棉签与化妆棉、盖上后挡灰、内容物一眼可见 |
| `used_for_func` | 台面小物归位、取用不用翻找 |
| `used_in_loc` | 浴室台面、梳妆台、客用卫生间、宿舍、书桌 |
| `used_with` | 棉签、化妆棉、皂液器、托盘、同系列罐 |
| `used_by` / `xIs_a` | 租房者、大学生、化妆习惯人群 |
| `xWant` | 让台面清爽、快速知道要不要补货 |
| `used_for_eve` | 搬家入住、换季大扫除、客人来访前整理 |
| `xInterested_in` | 极简 / 北欧 / 民宿风浴室 |
| `used_in_body` / `used_for_aud` / `used_to` / `used_on` | 本品不适用（非身体接触类、无固定职业人群、无季节绑定） |

---

## 二、典型性闸门（Amazon 自己的筛选标准）

### 论文的原始判据

§3.3.2 把知识质量拆成两层：

- **Plausibility 合理性** —— 这句解释在该场景下准确、讲得通
- **Typicality 典型性** —— 这句解释**有多能代表典型购买行为**

> 论文原例：买 Apple Watch 的**典型**意图是"它是智能手表"，
> **不是**"用来看时间"。后者完全合理，但不典型。

**刻度**：Table 4 显示，即便是 LLM 生成的解释，search-buy 里 44.3% 合理，**只有 35.0% 典型**。
典型性是比合理性窄得多的门。

### 三条 Amazon 明确丢弃的写法（§3.3.1）

| 论文的过滤规则 | 我们上一版命中的实例 |
|---|---|
| 与 query / 品类名 / **标题编辑距离过近**者直接丢弃 | B3「This round bathroom jar uses a…」是标题改写 |
| **高频低熵**的泛化表述（"used for the same reason"） | B5「fits naturally into everyday routines」 |
| 语义上只是原文的**同义改写** | B4「Bring a calm, coordinated look」 |

这三条与 v3.9.0 的 benefit gate 指向同一批句子，但判据更硬：
**benefit gate 问"有没有好处"，典型性闸门问"这个好处是不是买这个品的主要理由"。**

### 五问自检（§3.3.2 原始标注问题，逐条 Bullet 过）

| # | 问题 | 不通过怎么处理 |
|---|---|---|
| 1 | 是完整句子吗？ | 参数表式短语一律改写（与 Alexa 完整句规则同源，两处独立印证） |
| 2 | 与产品相关吗？ | 无关内容删除 |
| 3 | **有信息量吗？** | 空洞形容词、泛化表述删除 |
| 4 | 合理吗？ | 与产品事实冲突的删除 |
| 5 | **典型吗？** | 只是"说得对"但不是买家主要购买理由的，降级到长描述或删除 |

**判定**：第 3、5 题任一为否，该 Bullet 重写。这两题是本表的重点，1/2/4 属基本盘。

---

## 三、语义鸿沟：意图要写出来，不能只写属性

§4.1 的核心问题陈述：查询与商品目录之间存在**语义鸿沟**。
论文原例：查询 "winter clothes" 隐含的是用户**想保暖**。

相关性模型的输入是 `[Q, P, G]` —— `P` 是标题、描述、属性拼接的文本跨度，
`G` 是 COSMO 生成的意图知识。**模型靠 G 来桥接 Q 与 P。**

> **推论（项目方法）**：如果 `P` 本身就含有意图表述，桥接距离更短。
> 只写属性、不写意图，等于把连接工作全部外包给模型。

| ❌ 只有属性 | ✅ 属性 + 意图 |
|---|---|
| Waterproof PU | Waterproof PU keeps the mat dry so your drone lands clean |
| Clear plastic body | The clear body lets you see when you're running low, so you refill before you run out |
| Bamboo lid | The bamboo lid keeps bathroom dust off the swabs you're about to use on your face |

**硬规则**：每条 Bullet 的 Feature 段后必须接一个 `so / which means / for` 引出的**意图或结果**，
不得以裸属性收尾。

---

## 四、多轮导航：文案要覆盖三级颗粒度

§4.3.1 描述的导航结构：

```
① 宽泛概念解读      camping
② 品类与子类发现     air mattress → camping air mattress
③ 属性精修          lakeside camping / mountain camping / 4-person camping
```

导航是**逐级收窄**的，所以文案必须在三个颗粒度上都有文本：

| 层级 | 本品对应 | 落位 |
|---|---|---|
| 宽泛概念 | bathroom organization / vanity storage | Highlights / A+ |
| 品类与子类 | bathroom jar → cotton swab holder | **Title** |
| 属性精修 | with bamboo lid / clear / medium / round | Title 尾 + Highlights |

这与既有的 L1/L2/L3 分级**并存**：L1/L2/L3 管**位置**，本层级管**颗粒度**。
一个词可以是 L1 且属于"属性精修"层。

---

## 五、与本 Skill 既有契约的关系

| 本文件 | 既有契约 | 关系 |
|---|---|---|
| 15 种意图关系 | 六维标签 D1–D6 / L1-L3 分级 | **并存互补**：六维管词的分类，分级管位置，意图关系管**内容从哪来** |
| 典型性闸门 | v3.9.0 benefit gate | **收紧**：benefit gate 是必要条件，典型性是更窄的充分条件 |
| 五问自检 | 可朗读测试（Harry） | 并列自检；第 1 题与 Alexa 完整句规则同源 |
| 意图必须写出来 | Outcome→Feature→UseCase | 同向：本文件给出"为什么"的机制解释 |
| 三级颗粒度 | 标题/Highlights 分工 | 补充：分工讲字段，颗粒度讲抽象层级 |
| 意图关系覆盖表 | §十五 贫事实规程 | **主要解药**：意图关系不依赖规格确认，是贫事实产品的内容来源 |

---

## 附：融合对账表（按 skill-creator v2.6）

源材料：`cosmo-amazon.pdf`（SIGMOD-Companion '24，13 页）

| # | 源材料能力 | 类型 | 吸收 | 落在哪 |
|---:|---|---|---|---|
| 1 | **Table 2 · 15 种意图关系与尾节点类型** | 内容框架 | ✅ | 本文件 §一 + 意图关系覆盖表（强制产物） |
| 2 | **Typicality vs Plausibility 双层判据** | 质量闸门 | ✅ | 本文件 §二 + SKILL 硬规则 |
| 3 | **§3.3.1 三条过滤规则（近重复/高频低熵/同义改写）** | 纪律 | ✅ | 本文件 §二 |
| 4 | **§3.3.2 五问标注** | 自检手法 | ✅ | 本文件 §二 五问自检 |
| 5 | **§4.1 语义鸿沟与 [Q,P,G] 输入结构** | 机制解释 | ✅ | 本文件 §三 + so/which means 硬规则 |
| 6 | **§4.3.1 多轮导航三级颗粒度** | 结构 | ✅ | 本文件 §四 |
| 7 | 18 品类 / 6.3M 节点等规模统计 | 背景数据 | 🔶 部分 | 仅用于说明材料分量，不进文案规则 |
| 8 | 模型架构、instruction tuning、SageMaker 部署 | 工程实现 | ❌ 不适用 | 与文案撰写无关，属系统实现层 |
| 9 | 会话推荐 COSMO-GNN 实验 | 算法评测 | ❌ 不适用 | 同上 |

**7/9 吸收，2 项判定不适用并写明理由** —— 按 skill-creator 规则，"不适用"必须给理由，不得静默跳过。

—— 吸收自 COSMO (SIGMOD '24)｜Codex 实战工作流｜实战版｜作者坚哥
