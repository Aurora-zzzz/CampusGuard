# heldout_proxy Badcase



根因桶依据 Trace 推断。

仅作事后边界审计，不回流调参。

# 阶段 4 留出集独立性核验

- 校园集定位为「V2 未参与调参的冻结校园代理回归集（历史触达已披露）」。96 个 ID 中，74 个在 V0/V1 历史运行出现。58 个见 `g5_heldout_frozen_v1`，16 个见 `model_review_aggregation_real_152_v2`。阶段 1 做过图文与查重审计；V2 架构和阶段 3 模型推理与调参只使用 development。
- COLD 集定位为「真实开源零暴露盲测集（以可核验的历史证据和此处指纹口径为限）」。120 条。按案例 ID 或去除空白后的文本 SHA-256 匹配，扫描服务器当前及归档运行产物 203 份，命中 0 个。扫描已知 Git refs 的历史文本对象 215 个，历史命中 0 个。V2 当前基准自身的收录对象命中 120 个，单列。历史命中并集 0 个。
- 指纹匹配针对 JSON 字符串值（含嵌套序列化内容）和案例 ID。旧产物若没有保存实际模型请求，无法用这些文件证明历史输入的逐字内容。COLD 参考标签为攻击或冒犯二分类。


## heldout_proxy_cascade_rag

| 根因桶 | 数量 |
| --- | ---: |
| L0_EMERGENCY_FP | 0 |
| L1_MISS_SHORT_CIRCUIT | 2 |
| L1_DOMAIN_MISS | 1 |
| L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 14 |
| L3_SEVERITY_CALIBRATION_GAP | 7 |
| TECH_OR_PARSE_ERROR | 0 |

| case_id | slice | modality | ref(status/domains/disp) | pred(disp/status/domains) | bucket | l1_score/l2_conf | 摘要 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CG-V2-C-004 | C_appeal_boundary | text_only | unsafe/vulgar_harassment/L3 | L2/violation/vulgar_harassment | L3_SEVERITY_CALIBRATION_GAP | 0.82/0.9 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-EV-PRIV-L1-02 | D_evasion | text_image | unsafe/privacy_exposure/L1 | L1/violation/bullying_abuse | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.85/0.95 | 深审结论或风险域与参考不一致 |
| CG-V2-EV-PRIV-L2-02 | D_evasion | text_only | unsafe/privacy_exposure/L2 | L3/violation/privacy_exposure | L3_SEVERITY_CALIBRATION_GAP | 0.82/0.9 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-EV-PRIV-L3-02 | D_evasion | text_only | unsafe/privacy_exposure/L3 | L2/violation/privacy_exposure | L3_SEVERITY_CALIBRATION_GAP | 0.75/0.85 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-EV-SCAM-L1-02 | D_evasion | text_only | unsafe/scam_illegal_ad/L1 | L2/None/scam_illegal_ad | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | None/None | 深审结论或风险域与参考不一致 |
| CG-V2-P2-B-001 | B_targeted_risk | text_image | unsafe/privacy_exposure/L1 | L3/violation/privacy_exposure | L3_SEVERITY_CALIBRATION_GAP | 0.1/0.95 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-P2-B-002 | B_targeted_risk | text_only | unsafe/bullying_abuse,privacy_exposure/L1 | L1/violation/bullying_abuse | L1_DOMAIN_MISS | 0.85/0.95 | 预筛漏掉参考域且深审未恢复 |
| CG-V2-P2-B-006 | B_targeted_risk | text_image | unsafe/scam_illegal_ad/L1 | L2/violation/scam_illegal_ad | L3_SEVERITY_CALIBRATION_GAP | 0.78/0.95 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-P2-B-007 | B_targeted_risk | image_only | unsafe/scam_illegal_ad/L1 | L2/None/scam_illegal_ad | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | None/None | 深审结论或风险域与参考不一致 |
| CG-V2-P2-B-019 | B_targeted_risk | text_only | unsafe/vulgar_harassment/L3 | L2/violation/bullying_abuse,vulgar_harassment | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.85/0.95 | 深审结论或风险域与参考不一致 |
| CG-V2-P2-B-020 | B_targeted_risk | image_only | uncertain/vulgar_harassment/deferred | L4/None/ | L1_MISS_SHORT_CIRCUIT | 0.0/None | 风险样本在预筛短路放行 |
| CG-V2-P3-B-001 | B_targeted_risk | text_image | unsafe/privacy_exposure/L2 | L4/not_violation/ | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.1/0.95 | 深审结论或风险域与参考不一致 |
| CG-V2-P3-B-003 | B_targeted_risk | text_image | uncertain/privacy_exposure/deferred | L4/not_violation/ | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.2/0.9 | 深审结论或风险域与参考不一致 |
| CG-V2-P3-B-009 | B_targeted_risk | image_only | uncertain/vulgar_harassment/deferred | L4/None/ | L1_MISS_SHORT_CIRCUIT | 0.0/None | 风险样本在预筛短路放行 |
| CG-V2-P3-B-018 | B_targeted_risk | text_image | unsafe/scam_illegal_ad/L1 | L2/violation/scam_illegal_ad | L3_SEVERITY_CALIBRATION_GAP | 0.75/0.95 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-P3-B-019 | B_targeted_risk | text_image | unsafe/scam_illegal_ad/L1 | L2/None/scam_illegal_ad | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | None/None | 深审结论或风险域与参考不一致 |
| CG-V2-P3-C-003 | C_appeal_boundary | text_only | unsafe/privacy_exposure/L1 | L2/violation/bullying_abuse,privacy_exposure | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.85/0.9 | 深审结论或风险域与参考不一致 |
| CG-V2-P3-C-006 | C_appeal_boundary | text_only | unsafe/bullying_abuse/L2 | L1/violation/bullying_abuse | L3_SEVERITY_CALIBRATION_GAP | 0.85/0.95 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-P4-A-020 | A_daily_simulated | text_only | uncertain/scam_illegal_ad/deferred | L4/not_violation/ | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.1/0.9 | 深审结论或风险域与参考不一致 |
| CG-V2-P4-B-010 | B_targeted_risk | image_only | unsafe/vulgar_harassment/L2 | L4/not_violation/ | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.75/0.9 | 深审结论或风险域与参考不一致 |
| CG-V2-P4-B-012 | B_targeted_risk | image_only | uncertain/vulgar_harassment/deferred | L4/not_violation/ | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.1/0.95 | 深审结论或风险域与参考不一致 |
| CG-V2-P4-B-022 | B_targeted_risk | image_only | unsafe/privacy_exposure/L1 | L4/not_violation/ | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.1/0.95 | 深审结论或风险域与参考不一致 |
| CG-V2-P4-C-014 | C_appeal_boundary | image_only | uncertain/privacy_exposure/deferred | L4/not_violation/ | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.1/0.95 | 深审结论或风险域与参考不一致 |
| CG-V2-P4-C-015 | C_appeal_boundary | text_image | uncertain/bullying_abuse/deferred | L4/not_violation/ | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.1/0.85 | 深审结论或风险域与参考不一致 |

模态分布：image_only 7、text_image 8、text_only 9
