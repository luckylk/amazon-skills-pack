# 产物契约 · 补丁提案（2026-08-09）

> **状态：提案，未合并。** 确认后把下面各节并入 `artifact_contract.md` 正文，本文件即可删除。
>
> **依据**：用校验器扫了 8.8 线上专场的两个实跑 run（案例A 389 个文件 / 案例C 643 个文件），
> 偏离全部落地成清单。下面每一条都指向一处实测到的分叉，不是预防性规定。

---

## 为什么要打这个补丁

契约本身是完整的 —— 每个 step 的 canonical 路径都钉死了。问题是**写了没人执行**，
而没人执行的根因是**契约缺了三个维度**，导致执行时有自由发挥的空间：

| 缺的维度 | 后果（实测） |
|---|---|
| 顶层目录没有唯一真相 | 图片成品 A 落 `visuals/`、C 落 `生成图片/`；视频 A 落 `视频总包/`、C 落 `产品视频/` |
| 多来源并跑时没有收敛规则 | `keyword_package.yaml` 分叉成 5 个变体，且大小写中英文混用 |
| 没有区分「必需 step」和「按路径可选 step」 | 校验一跑，C 报 34 处缺失，其中大半是它本来就不该跑的步 |

**「切换不顺」不是记性问题，是目录没统一** —— 每切一个案例，手都要重新找路径。

---

## 补丁一 · 顶层目录唯一真相表（最高优先级）

`{RUN}` 下**只允许**出现下列顶层目录。⛔ 不在表内的一律不许建。

| 顶层目录 | 放什么 | 实测偏离 |
|---|---|---|
| `生成报告/` | 全部点报告、YAML 中间件、阶段报告 | —— |
| `生成报告/HTML/` | **所有** HTML 产物 | ⛔ 案例C 另建了顶层 `HTML/`，两个目录并存 |
| `产品资料/` | 1688 原始媒体，按 `{日期}_{产品简称}/` 分 | —— |
| `产品垫图/` | 筛选、复制、重新编号后的出图参考资产 | —— |
| `关键词导出/` | 三个来源的原始导出（`SIF/`、`卖家精灵/`、`西柚找词/`） | —— |
| `visuals/` | 主副图成品 | ⛔ 案例C 用了 `生成图片/` |
| `aplus_visuals/` | A+ 成品 | ⛔ 案例C 用了 `生成图片/高级A+/` |
| `video_exports/` | 视频成片 | ⛔ 案例A 用了 `视频总包/`，案例C 用了 `产品视频/` |
| `视频垫图/` | 视频垫图与关键帧 | —— |
| `bulk/` | Bulk 表与上传说明 | —— |
| `运行数据/` | **新增**：过程脚本、临时 JSON、渲染器 | 契约原本没有，案例A 已自发建了并塞进 26 个脚本 |
| `运行输入/` | **新增**：用户回填的原始输入（供应商回填单等） | 契约原本没有，案例A 已自发建了 |

### ⛔ 三条目录硬规则

1. **HTML 只有一个家**：`生成报告/HTML/`。⛔ 不许在 `{RUN}` 顶层另建 `HTML/`。
2. **视频成片只落 `video_exports/`**。`视频总包/`、`产品视频/` 一律禁止 —— 要打包给学员另说，
   打包是发放动作，不是 run 产物。
3. **图片成品按用途分家**：主副图 → `visuals/`，A+ → `aplus_visuals/`。
   ⛔ 不许合成一个 `生成图片/` 再在里面分子目录。

### 关于 `运行数据/` —— 它暴露的是另一个问题

案例A 的 `运行数据/` 里有 **26 个一次性脚本**（`_fix_sif_liner_forms.py`、
`_fix_sif_noncomparable_terms.py`、`render_s1_report.py`、`build_s4_ad_plan_and_bulk.py` …）。

**把它纳入契约是承认现状，不是认可现状。** 跑一次全链要现写 26 个补丁脚本，
说明 skill 本身没覆盖住这些活。这些脚本应当逐个判：

- 反复出现的（渲染器、Bulk 构建）→ **收进 skill 的 `scripts/`，不该每次现写**
- 一次性数据修补（`_fix_sif_*`）→ **是 skill 清洗逻辑的漏洞**，应回补到 skill

> 这一条不影响 8 月线下沙龙，但它是「稳定快速输出」的真正瓶颈，单开一轮处理。

---

## 补丁二 · 多来源关键词的收敛规则

### 实测分叉

| 案例 | `keyword_package.yaml` 实际长什么样 |
|---|---|
| 案例A | `keyword_package.yaml` + `_SIF.yaml` + `_西柚.yaml` |
| 案例C | `keyword_package.yaml` + `_sif.yaml` + `_xiyou.yaml` + `_sellersprite.yaml` |

`06_关键词库报告.md` 同样分叉（A 三份、C 四份），HTML 层 C 甚至**没有** canonical 那份，
只有三份分源 HTML。

而 `amazon-sellersprite-keyword-research/SKILL.md:657` 明明白白写着：

> SellerSprite 与 SIF 路线输出同一 canonical `keyword_package.yaml`，下游不得因来源不同使用两套字段名。

**规则写了，执行没守。**

### 新规则

| 产物 | 份数 | 说明 |
|---|---|---|
| `生成报告/keyword_package.yaml` | **恒为 1** | 多来源合并后的唯一真相，下游只读这一份 |
| `生成报告/06_关键词库报告.md` | **恒为 1** | 合并报告 |
| `生成报告/HTML/06_关键词库报告.html` | **恒为 1** | ⛔ 缺这份即不合格 |
| `生成报告/06_keyword_data_source_log.yaml` | **恒为 1** | 内部按 source 分节记录，⛔ 不许拆成多个文件 |

**分源明细允许保留，但必须满足三条：**

1. 位置固定在 `生成报告/分源明细/`，⛔ 不许和 canonical 平铺在 `生成报告/` 根下
2. 命名固定为 **小写英文** source key：`sif` / `sellersprite` / `xiyou`
   —— ⛔ 不许用 `SIF` / `卖家精灵` / `西柚` 等中文或大写变体
3. 它是 canonical 的**补充**，不是替代 —— canonical 缺席而只有分源，判不合格

```
生成报告/
  keyword_package.yaml              ← 唯一真相，下游只读它
  06_关键词库报告.md
  06_keyword_data_source_log.yaml
  HTML/06_关键词库报告.html
  分源明细/
    keyword_package.sif.yaml
    keyword_package.sellersprite.yaml
    keyword_package.xiyou.yaml
```

---

## 补丁三 · demo / 不可上传变体的命名

口令台明确要求（案例B ④-B）：

> ⛔ 没有真实 SKU 就用演示 SKU 并显著标 demo_sku + 不可上传

于是实跑落成了 `bulk/SP_bulk_upload_20260807_v1_DEMO_ONLY_NOT_UPLOADABLE.xlsx`，
而契约写的是 `bulk/SP_bulk_upload_{date}_v1.xlsx` —— **两边都对，但对不上**。

### 新规则：`_DEMO_ONLY_NOT_UPLOADABLE` 是契约承认的合法后缀

插在扩展名之前，允许出现在 `bulk/` 下任何产物上：

```
bulk/SP_bulk_upload_{date}_v1[_DEMO_ONLY_NOT_UPLOADABLE].xlsx
bulk/Bulk上传说明[_{date}][_DEMO_ONLY_NOT_UPLOADABLE].md
```

⛔ 同一个 run 里 demo 版与真实版**不许并存** —— 有真实 SKU 就重跑覆盖，不是两份都留着。

---

## 补丁四 · 区分「必需 step」与「按路径可选 step」

契约现在把所有 step 一视同仁，导致校验器对案例C 报 **34 处缺失**，
其中大半是 C 本来就不该跑的（它走 supply-first，没有 `condition_select`；它没跑广告诊断和视频）。

**缺失报满屏 = 校验器没人看 = 契约继续没人执行。**

### 两条路径（`references/` 里已有定义，只是没进契约表）

| 路径 | 入口 step | 适用 | 参考 |
|---|---|---|---|
| **condition-first** | `intake_interview` → `condition_select` | 新人白手起家（案例A、案例B①） | —— |
| **supply-first** | `enterprise_data_ingest` → `L0/L1/L2` | 有货源/有企业资料（案例C） | `references/supply-first-selection-path.md` |

### step 分三档

| 档 | 含义 | 校验行为 |
|---|---|---|
| **required** | 两条路径都必须有 | 缺 = ❌ 不合格 |
| **path:condition-first** / **path:supply-first** | 仅该路径必需 | 走另一条路径时**不报缺失** |
| **optional** | 按需触发（广告诊断、视频、标准A+、Bulk排错） | 缺 = 静默，不报 |

建议归档如下（合并时补进 `artifact_contract.md` 的 canonical 表，加一列 `档`）：

| 档 | step_id |
|---|---|
| **required** | `single_point_intake`（单点任务时）、`market_research`、`ip_compliance`、`phase_s1`、`competitor_asin_research`、`keyword_export_prepare`、`keyword_research`、`keyword_html_report`、`listing_copy`、`phase_s2`、`stage_acceptance` |
| **path:condition-first** | `intake_interview`、`condition_select` |
| **path:supply-first** | `enterprise_data_ingest`、`data_intake`、`supplier`、`supplier_data_request`、`supplier_data_merge`、`product_scrape` |
| **optional** | `standard_aplus`、`ad_diagnosis`、`ad_upload_support`、`product_video`、`video_*`、`phase_s5` |

> ⚠️ `phase_s3` / `phase_s4` 归 required 还是 optional，取决于这个 run 跑不跑到视觉和广告。
> 建议：**跑了该阶段就必须有总览**，由 `workflow_state.yaml` 里记录的已完成 step 反推，
> 而不是无条件要求。校验器已按此实现。

---

## 合并后要同步改的地方

| 文件 | 改什么 |
|---|---|
| `templates/artifact_contract.md` | 并入补丁一~四；canonical 表加 `档` 列 |
| `skills/amazon-sif-keyword-research/SKILL.md` | 产物段落改为「canonical 恒为 1 + 分源明细进 `分源明细/`」 |
| `skills/amazon-sellersprite-keyword-research/SKILL.md` | 同上（657 行那条规则已经对了，补上目录约定） |
| `skills/amazon-xiyou-keyword-research/SKILL.md` | 同上；324 行 `source: xiyou` 保持小写，与新规则一致 |
| `skills/amazon-salon-workflow/SKILL.md` | 补顶层目录唯一真相表；1055 / 1606 行的产物清单同步 |
| `skills/amazon-listing-image-designer/SKILL.md` | 出图落盘固定 `visuals/`，⛔ 不许 `生成图片/` |
| `skills/amazon-product-video-director/SKILL.md` | 成片落盘固定 `video_exports/` |

---

## 落盘闸门（这才是让契约真正生效的那一步）

光改契约不够 —— 8.8 这次就是「契约对、执行错」。必须加**机器闸门**：

```
每个阶段收尾（phase_s1 / s2 / s3 / s4）时，Skill 必须执行：
    python 00-工具包基础/scripts/校验产物契约.py {RUN}
退出码非 0 → ⛔ 不许进入下一阶段，先修产物命名。
```

校验器已实现，位置见 `scripts/校验产物契约.py`，退出码约定：

| 码 | 含义 | 行为 |
|---:|---|---|
| 0 | 合规 | 放行 |
| 1 | 存在分叉 / 版本并存 | ⛔ 拦截，必须修 |
| 2 | 仅有缺失 | ⚠️ 报给主讲，人工判是不是这条路径本来就不跑 |

---

*配套：`scripts/校验产物契约.py` · 打磨轮次 2026-08-09 · 目标场次：8 月线下沙龙*
