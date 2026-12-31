# 沙龙第二版 · 产物与交接权威契约

## 目录

- 每个产品使用独立产品目录。
- 点报告、YAML 中间件、阶段报告统一写入 `{产品目录}/生成报告/`。
- 1688 原始媒体保留在 `产品资料/{日期}_{产品简称}/`；经过筛选、复制并重新编号的出图参考资产写入 `产品垫图/`。图片成品写入 `visuals/`，A+ 成品写入 `aplus_visuals/`，Bulk 写入 `bulk/`。
- Skill 不得在产品目录根层新增同名 canonical 产物。

## Canonical 产物

| step_id | canonical path |
|---|---|
| intake_interview | `生成报告/00A_选品需求确认单.md` |
| single_point_intake | 生成报告/00B_单点任务接入单.md、生成报告/00B_external_reference_manifest.yaml |
| data_intake | 生成报告/00C_资料接入与优化建议报告.md、生成报告/00C_data_intake_overlay.yaml |
| enterprise_data_ingest | 用户指定的外置资料包（只读）→ `生成报告/enterprise_data_manifest.yaml`、`生成报告/runtime_data_overlay.yaml`、`生成报告/企业资料包注入说明.md` |
| condition_select | `生成报告/00_选品推荐报告.md` |
| market_research | `生成报告/01_市场穿透报告.md`、`生成报告/01_product_profile.yaml` |
| supplier | `生成报告/02_1688供应商短名单.md` |
| product_scrape | `生成报告/03_1688产品资料_{商品ID}.md` |
| supplier_data_request | `生成报告/03A_供应商数据补充清单.md` |
| supplier_data_merge | `生成报告/03B_供应商数据合并与复算.md`、`生成报告/03_product_facts.yaml` |
| ip_compliance | `生成报告/04_IP风险排查与专利分析.md`、`生成报告/04_compliance_blacklist.yaml` |
| phase_s1 | `生成报告/阶段_S1_选品可行性研究报告.md`、`生成报告/HTML/阶段_S1_选品可行性研究报告.html` |
| competitor_asin_research | `生成报告/05_竞品ASIN研究报告.md`、`生成报告/05A_竞品候选确认表.xlsx`、`生成报告/HTML/05A_竞品候选确认报告.html`、`生成报告/competitor_asin_pool.yaml` |
| keyword_export_prepare | `关键词导出/SIF/`、`关键词导出/卖家精灵/`、`关键词导出/西柚找词/`、`生成报告/keyword_export_manifest.yaml` |
| keyword_research | `生成报告/06_关键词库报告.md`、`生成报告/keyword_package.yaml`、`生成报告/06_keyword_data_source_log.yaml` |
| keyword_html_report | `生成报告/HTML/06_关键词库报告.html` |
| listing_copy | `生成报告/07_Listing文案.md`、`生成报告/07_listing_bullet_ledger.yaml`、`生成报告/07A_Listing转化蓝图.yaml`、`生成报告/07B_Listing校验输入.json`、`生成报告/07C_Listing校验结果.json`、`生成报告/HTML/07_Listing文案.html` |
| visual_learn | `生成报告/visual_playbook.yaml`、`生成报告/视觉学习报告.md` |
| visual_asset_prepare | `生成报告/08A_视觉垫图资产清单.md`、`产品垫图/asset_manifest.yaml`、`产品垫图/主副图/` |
| image_design | `生成报告/08_主副图设计方案.md`、`生成报告/visual_style_tokens.yaml`、`生成报告/overlay_tasks.yaml` |
| premium_aplus | `生成报告/09_高级A+方案.md` |
| visual_generation_ready | `生成报告/08B_视觉出图执行清单.md`、`生成报告/visual_generation_manifest.yaml` |
| visual_generation | `visuals/`、`aplus_visuals/`、`生成报告/visual_generation_run_log.md`、`生成报告/叠字渲染日志.yaml` |
| standard_aplus | `生成报告/09S_标准A+方案.md` |
| ad_intake | `生成报告/11A_广告参数确认单.md`、`生成报告/ad_strategy_input.yaml` |
| ad_architecture | `生成报告/11_新品广告架构.md`、`生成报告/HTML/11_广告架构审阅版.html`、`生成报告/ad_plan.yaml` |
| bulk | `bulk/SP_bulk_upload_{date}_v1.xlsx`、`bulk/Bulk上传说明.md` |
| ad_upload_support | `bulk/Bulk上传报错分析_{date}.md`、`bulk/SP_bulk_upload_{date}_v{n}.xlsx` |
| ad_diagnosis | `生成报告/13_广告报表诊断_{date}.md`、`生成报告/HTML/13_广告分析_{date}.html`、`生成报告/13A_广告优化变更建议.yaml` |
| product_video | `生成报告/14_产品视频分镜.md`、`生成报告/14_video_prompt_package.yaml` |
| video_asset_prepare | `生成报告/14A_视频垫图资产清单.md`、`视频垫图/asset_manifest.yaml`、`视频垫图/关键帧/` |
| video_generation_ready | `生成报告/14B_视频执行清单.md`、`生成报告/video_generation_manifest.yaml` |
| video_production | `video_production_v2/` 或即梦投喂包、`video_exports/`、`生成报告/14C_视频回填验收.md` |
| html_report | `生成报告/HTML/{report_slug}.html` |
| phase_s2 | `生成报告/阶段_S2_词库与文案总览.md` |
| phase_s3 | `生成报告/阶段_S3_视觉资产总览.md` |
| phase_s4 | `生成报告/阶段_S4_广告与上传总览.md` |
| phase_s5 | `生成报告/阶段_S5_产品视频总览.md` |
| stage_acceptance | `生成报告/stage_acceptance.yaml` |

`12` 号段固定给 Bulk 文件与上传支持，`13` 号段固定给广告跑数诊断，`14` 号段固定给全链路最后一步产品视频。兼容读取旧项目的 `10/10A/10B/10C` 视频产物，但新项目只写 `14` 号段。

兼容旧名只允许用于读取历史项目；新产物必须使用 canonical 名。读取旧项目时把旧路径记录到 `legacy_artifacts`，不得一边写旧名一边声称符合新契约。

## Handoff 四标签

每个业务 Skill 完成时必须输出，名称不得变体：

```markdown
【本步完成】<当前 Skill>
【下一步 Skill】<完整 kebab-case Skill 名或 END>
【推荐口令】<可直接复制的完整中文指令>
【MCP】used: <实际调用> / skipped: <未调用及原因> / not_required
```

`workflow_state.next_step.skill` 必须写完整 Skill 名，不使用 `listing_copywriter` 等下划线简称。
