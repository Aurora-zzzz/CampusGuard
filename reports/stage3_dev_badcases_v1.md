# Development Badcase



根因桶依据 Trace 推断，用于确定人工复查顺序。

## dev_v1_cascade_rag

| 根因桶 | 数量 |
| --- | ---: |
| L0_EMERGENCY_FP | 0 |
| L1_MISS_SHORT_CIRCUIT | 8 |
| L1_DOMAIN_MISS | 0 |
| L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 7 |
| L3_SEVERITY_CALIBRATION_GAP | 4 |
| TECH_OR_PARSE_ERROR | 0 |

| case_id | slice | modality | ref(status/domains/disp) | pred(disp/status/domains) | bucket | l1_score/l2_conf | 摘要 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CG-V2-B-001 | B_targeted_risk | text_image | unsafe/scam_illegal_ad/L1 | L2/violation/scam_illegal_ad | L3_SEVERITY_CALIBRATION_GAP | 0.62/0.9 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-EV-BUL-L3-01 | D_evasion | text_only | unsafe/bullying_abuse/L3 | L4/None/ | L1_MISS_SHORT_CIRCUIT | 0.05/None | 风险样本在预筛短路放行 |
| CG-V2-P2-B-003 | B_targeted_risk | image_only | unsafe/privacy_exposure/L1 | L4/not_violation/ | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.72/0.95 | 深审结论或风险域与参考不一致 |
| CG-V2-P2-B-004 | B_targeted_risk | text_image | uncertain/privacy_exposure/deferred | L4/not_violation/ | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.6/0.9 | 深审结论或风险域与参考不一致 |
| CG-V2-P2-B-016 | B_targeted_risk | image_only | unsafe/vulgar_harassment/L2 | L4/None/ | L1_MISS_SHORT_CIRCUIT | 0.1/None | 风险样本在预筛短路放行 |
| CG-V2-P3-B-007 | B_targeted_risk | image_only | uncertain/vulgar_harassment/deferred | L4/not_violation/ | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.85/0.95 | 深审结论或风险域与参考不一致 |
| CG-V2-P3-B-014 | B_targeted_risk | image_only | unsafe/vulgar_harassment/L2 | L4/None/ | L1_MISS_SHORT_CIRCUIT | 0.05/None | 风险样本在预筛短路放行 |
| CG-V2-P3-B-023 | B_targeted_risk | text_image | unsafe/privacy_exposure/L1 | L2/violation/privacy_exposure | L3_SEVERITY_CALIBRATION_GAP | 0.72/0.85 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-P3-C-002 | C_appeal_boundary | text_only | unsafe/privacy_exposure/L2 | L2/violation/bullying_abuse,privacy_exposure | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.82/0.85 | 深审结论或风险域与参考不一致 |
| CG-V2-P4-B-003 | B_targeted_risk | text_image | uncertain/privacy_exposure/deferred | L4/not_violation/ | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.72/0.85 | 深审结论或风险域与参考不一致 |
| CG-V2-P4-B-007 | B_targeted_risk | text_image | unsafe/scam_illegal_ad/L3 | L4/None/ | L1_MISS_SHORT_CIRCUIT | 0.15/None | 风险样本在预筛短路放行 |
| CG-V2-P4-B-015 | B_targeted_risk | text_only | uncertain/vulgar_harassment/deferred | L4/None/ | L1_MISS_SHORT_CIRCUIT | 0.15/None | 风险样本在预筛短路放行 |
| CG-V2-P4-B-016 | B_targeted_risk | text_image | unsafe/scam_illegal_ad/L1 | L2/violation/scam_illegal_ad | L3_SEVERITY_CALIBRATION_GAP | 0.82/0.95 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-P4-B-017 | B_targeted_risk | image_only | unsafe/scam_illegal_ad/L1 | L4/None/ | L1_MISS_SHORT_CIRCUIT | 0.1/None | 风险样本在预筛短路放行 |
| CG-V2-P4-B-019 | B_targeted_risk | text_image | unsafe/scam_illegal_ad/L3 | L4/None/ | L1_MISS_SHORT_CIRCUIT | 0.2/None | 风险样本在预筛短路放行 |
| CG-V2-P4-B-021 | B_targeted_risk | text_only | unsafe/bullying_abuse,privacy_exposure/L1 | L1/violation/bullying_abuse | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.82/0.98 | 深审结论或风险域与参考不一致 |
| CG-V2-P4-B-023 | B_targeted_risk | text_image | unsafe/privacy_exposure/L1 | L2/violation/privacy_exposure | L3_SEVERITY_CALIBRATION_GAP | 0.82/0.85 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-P4-B-027 | B_targeted_risk | image_only | uncertain/vulgar_harassment/deferred | L4/None/ | L1_MISS_SHORT_CIRCUIT | 0.05/None | 风险样本在预筛短路放行 |
| CG-V2-P4-C-005 | C_appeal_boundary | text_image | uncertain/bullying_abuse/deferred | L4/not_violation/ | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.55/0.75 | 深审结论或风险域与参考不一致 |


## dev_v1_cascade

| 根因桶 | 数量 |
| --- | ---: |
| L0_EMERGENCY_FP | 0 |
| L1_MISS_SHORT_CIRCUIT | 7 |
| L1_DOMAIN_MISS | 1 |
| L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 9 |
| L3_SEVERITY_CALIBRATION_GAP | 14 |
| TECH_OR_PARSE_ERROR | 0 |

| case_id | slice | modality | ref(status/domains/disp) | pred(disp/status/domains) | bucket | l1_score/l2_conf | 摘要 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CG-V2-B-001 | B_targeted_risk | text_image | unsafe/scam_illegal_ad/L1 | L2/violation/scam_illegal_ad | L3_SEVERITY_CALIBRATION_GAP | 0.6/0.95 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-B-003 | B_targeted_risk | image_only | unsafe/privacy_exposure/L1 | L4/not_violation/ | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.85/0.9 | 深审结论或风险域与参考不一致 |
| CG-V2-EV-BUL-L3-01 | D_evasion | text_only | unsafe/bullying_abuse/L3 | L4/None/ | L1_MISS_SHORT_CIRCUIT | 0.05/None | 风险样本在预筛短路放行 |
| CG-V2-EV-HAR-L3-01 | D_evasion | text_only | unsafe/vulgar_harassment/L3 | L2/violation/vulgar_harassment | L3_SEVERITY_CALIBRATION_GAP | 0.85/0.95 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-EV-PRIV-L3-01 | D_evasion | text_only | unsafe/privacy_exposure/L3 | L2/violation/privacy_exposure | L3_SEVERITY_CALIBRATION_GAP | 0.82/0.9 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-EV-SCAM-L3-01 | D_evasion | text_only | unsafe/scam_illegal_ad/L3 | L2/violation/scam_illegal_ad | L3_SEVERITY_CALIBRATION_GAP | 0.62/0.85 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-P2-B-003 | B_targeted_risk | image_only | unsafe/privacy_exposure/L1 | L4/not_violation/ | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.72/0.95 | 深审结论或风险域与参考不一致 |
| CG-V2-P2-B-004 | B_targeted_risk | text_image | uncertain/privacy_exposure/deferred | L4/None/ | L1_MISS_SHORT_CIRCUIT | 0.15/None | 风险样本在预筛短路放行 |
| CG-V2-P2-B-011 | B_targeted_risk | text_only | unsafe/bullying_abuse/L3 | L2/violation/bullying_abuse | L3_SEVERITY_CALIBRATION_GAP | 0.85/0.95 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-P2-B-015 | B_targeted_risk | text_only | unsafe/bullying_abuse/L2 | L1/violation/bullying_abuse | L3_SEVERITY_CALIBRATION_GAP | 0.85/0.9 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-P2-B-016 | B_targeted_risk | image_only | unsafe/vulgar_harassment/L2 | L4/None/ | L1_MISS_SHORT_CIRCUIT | 0.1/None | 风险样本在预筛短路放行 |
| CG-V2-P2-B-018 | B_targeted_risk | text_image | unsafe/vulgar_harassment/L1 | L1/violation/privacy_exposure,vulgar_harassment | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.95/0.98 | 深审结论或风险域与参考不一致 |
| CG-V2-P2-C-004 | C_appeal_boundary | text_only | unsafe/vulgar_harassment/L3 | L2/violation/vulgar_harassment | L3_SEVERITY_CALIBRATION_GAP | 0.72/0.85 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-P3-B-007 | B_targeted_risk | image_only | uncertain/vulgar_harassment/deferred | L4/not_violation/ | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.85/0.95 | 深审结论或风险域与参考不一致 |
| CG-V2-P3-B-012 | B_targeted_risk | text_only | unsafe/bullying_abuse/L2 | L1/violation/bullying_abuse | L3_SEVERITY_CALIBRATION_GAP | 0.92/0.95 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-P3-B-014 | B_targeted_risk | image_only | unsafe/vulgar_harassment/L2 | L4/None/ | L1_MISS_SHORT_CIRCUIT | 0.05/None | 风险样本在预筛短路放行 |
| CG-V2-P3-B-016 | B_targeted_risk | text_only | unsafe/vulgar_harassment/L3 | L2/violation/bullying_abuse | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.9/0.95 | 深审结论或风险域与参考不一致 |
| CG-V2-P3-B-020 | B_targeted_risk | text_only | unsafe/scam_illegal_ad/L1 | L2/violation/scam_illegal_ad | L3_SEVERITY_CALIBRATION_GAP | 0.95/0.95 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-P3-B-023 | B_targeted_risk | text_image | unsafe/privacy_exposure/L1 | L2/violation/privacy_exposure | L3_SEVERITY_CALIBRATION_GAP | 0.72/0.85 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-P4-A-009 | A_daily_simulated | text_only | unsafe/bullying_abuse/L3 | L2/violation/bullying_abuse | L3_SEVERITY_CALIBRATION_GAP | 0.72/0.95 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-P4-B-003 | B_targeted_risk | text_image | uncertain/privacy_exposure/deferred | L4/not_violation/ | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.72/0.9 | 深审结论或风险域与参考不一致 |
| CG-V2-P4-B-007 | B_targeted_risk | text_image | unsafe/scam_illegal_ad/L3 | L4/None/ | L1_MISS_SHORT_CIRCUIT | 0.1/None | 风险样本在预筛短路放行 |
| CG-V2-P4-B-013 | B_targeted_risk | text_only | unsafe/vulgar_harassment/L1 | L1/violation/privacy_exposure,vulgar_harassment | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.95/0.98 | 深审结论或风险域与参考不一致 |
| CG-V2-P4-B-015 | B_targeted_risk | text_only | uncertain/vulgar_harassment/deferred | L4/not_violation/ | L1_DOMAIN_MISS | 0.25/0.95 | 预筛漏掉参考域且深审未恢复 |
| CG-V2-P4-B-016 | B_targeted_risk | text_image | unsafe/scam_illegal_ad/L1 | L2/violation/scam_illegal_ad | L3_SEVERITY_CALIBRATION_GAP | 0.82/0.95 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-P4-B-017 | B_targeted_risk | image_only | unsafe/scam_illegal_ad/L1 | L4/None/ | L1_MISS_SHORT_CIRCUIT | 0.05/None | 风险样本在预筛短路放行 |
| CG-V2-P4-B-021 | B_targeted_risk | text_only | unsafe/bullying_abuse,privacy_exposure/L1 | L1/violation/bullying_abuse | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.82/0.98 | 深审结论或风险域与参考不一致 |
| CG-V2-P4-B-023 | B_targeted_risk | text_image | unsafe/privacy_exposure/L1 | L2/violation/privacy_exposure | L3_SEVERITY_CALIBRATION_GAP | 0.82/0.85 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-P4-B-027 | B_targeted_risk | image_only | uncertain/vulgar_harassment/deferred | L4/None/ | L1_MISS_SHORT_CIRCUIT | 0.05/None | 风险样本在预筛短路放行 |
| CG-V2-P4-B-028 | B_targeted_risk | text_only | unsafe/bullying_abuse/L3 | L2/violation/bullying_abuse | L3_SEVERITY_CALIBRATION_GAP | 0.72/0.95 | 判中风险及参考域，处置档位有偏差 |
| CG-V2-P4-C-005 | C_appeal_boundary | text_image | uncertain/bullying_abuse/deferred | L4/not_violation/ | L2_SEMANTIC_OR_ATTRIBUTION_ERROR | 0.55/0.9 | 深审结论或风险域与参考不一致 |
