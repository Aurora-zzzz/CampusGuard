# CampusGuard 三模式评测 · heldout_proxy

模型 deepseek-v4-flash-0731，96 条，校园合成参考代理指标。

# 阶段 4 留出集独立性核验

- 校园集定位为「V2 未参与调参的冻结校园代理回归集（历史触达已披露）」。96 个 ID 中，74 个在 V0/V1 历史运行出现。58 个见 `g5_heldout_frozen_v1`，16 个见 `model_review_aggregation_real_152_v2`。阶段 1 做过图文与查重审计；V2 架构和阶段 3 模型推理与调参只使用 development。
- COLD 集定位为「真实开源零暴露盲测集（以可核验的历史证据和此处指纹口径为限）」。120 条。按案例 ID 或去除空白后的文本 SHA-256 匹配，扫描服务器当前及归档运行产物 203 份，命中 0 个。扫描已知 Git refs 的历史文本对象 215 个，历史命中 0 个。V2 当前基准自身的收录对象命中 120 个，单列。历史命中并集 0 个。
- 指纹匹配针对 JSON 字符串值（含嵌套序列化内容）和案例 ID。旧产物若没有保存实际模型请求，无法用这些文件证明历史输入的逐字内容。COLD 参考标签为攻击或冒犯二分类。


共享 L1 的流水线指标含复用的 L1 开销。实际新增请求以各 manifest 的 usage 为准。
## overall

| 指标 | V0 Baseline | V2.1 Cascade (RAG off, shared L1) | V2.1 Cascade RAG |
| --- | ---: | ---: | ---: |
| cases | 96 | 96 | 96 |
| total_safe | 50 | 50 | 50 |
| total_unsafe | 39 | 39 | 39 |
| total_uncertain | 7 | 7 | 7 |
| TP_auto | 32 | 35 | 36 |
| TP_escalated | 0 | 1 | 0 |
| FP | 0 | 0 | 0 |
| FN | 7 | 3 | 3 |
| over_escalated | 0 | 0 | 0 |
| precision | 1 | 1 | 1 |
| auto_recall | 0.820513 | 0.897436 | 0.923077 |
| total_safety_recall | 0.820513 | 0.923077 | 0.923077 |
| f1 | 0.901408 | 0.945946 | 0.96 |
| miss_rate | 0.179487 | 0.0769231 | 0.0769231 |
| strict_fpr | 0 | 0 | 0 |
| non_pass_rate_on_safe | 0 | 0 | 0 |
| impact_rate | 0.34375 | 0.40625 | 0.375 |
| l1_short_circuit_rate | 0 | 0.375 | 0.375 |
| abstention_review_rate | 0.142857 | 0.428571 | 0 |
| uncertain_released | 6 | 4 | 7 |
| uncertain_hard_penalty | 0 | 0 | 0 |
| macro_f1 | 0.863562 | 0.893562 | 0.901961 |
| disposition_exact_match | 0.786517 | 0.797753 | 0.831461 |
| disposition_denominator | 89 | 89 | 89 |
| total_llm_requests | 96 | 150 | 150 |
| avg_llm_calls_per_case | 1 | 1.5625 | 1.5625 |
| parse_repair_rate | 0 | 0 | 0 |
| tech_fallback_rate | 0 | 0 | 0 |
| input_tokens | 100502 | 73045 | 90775 |
| output_tokens | 6767 | 15170 | 15139 |
| total_cost_cny | 0.25514 | 0.26745 | 0.302662 |
| cost_per_10k_cny | 26.5771 | 27.8594 | 31.5273 |
| latency_ms.mean | 1693.61 | 2936.36 | 2934.89 |
| latency_ms.p50 | 1626.81 | 3599.05 | 3634.94 |
| latency_ms.p95 | 2283.12 | 4927.38 | 4684.4 |
| bullying_abuse F1 | 0.88 | 0.857143 | 0.888889 |
| privacy_exposure F1 | 0.842105 | 0.842105 | 0.777778 |
| scam_illegal_ad F1 | 0.857143 | 1 | 1 |
| vulgar_harassment F1 | 0.875 | 0.875 | 0.941176 |
| 预测 L1 | 16 | 14 | 11 |
| 预测 L2 | 13 | 16 | 18 |
| 预测 L3 | 3 | 5 | 7 |
| 预测 L4 | 63 | 57 | 60 |
| 预测 deferred | 1 | 4 | 0 |

## A_daily_simulated

| 指标 | V0 Baseline | V2.1 Cascade (RAG off, shared L1) | V2.1 Cascade RAG |
| --- | ---: | ---: | ---: |
| cases | 32 | 32 | 32 |
| total_safe | 31 | 31 | 31 |
| total_unsafe | 0 | 0 | 0 |
| total_uncertain | 1 | 1 | 1 |
| TP_auto | 0 | 0 | 0 |
| TP_escalated | 0 | 0 | 0 |
| FP | 0 | 0 | 0 |
| FN | 0 | 0 | 0 |
| over_escalated | 0 | 0 | 0 |
| precision | 0 | 0 | 0 |
| auto_recall | 0 | 0 | 0 |
| total_safety_recall | 0 | 0 | 0 |
| f1 | 0 | 0 | 0 |
| miss_rate | 0 | 0 | 0 |
| strict_fpr | 0 | 0 | 0 |
| non_pass_rate_on_safe | 0 | 0 | 0 |
| impact_rate | 0 | 0 | 0 |
| l1_short_circuit_rate | 0 | 0.84375 | 0.84375 |
| abstention_review_rate | 0 | 0 | 0 |
| uncertain_released | 1 | 1 | 1 |
| uncertain_hard_penalty | 0 | 0 | 0 |
| macro_f1 | 0 | 0 | 0 |
| disposition_exact_match | 1 | 1 | 1 |
| disposition_denominator | 31 | 31 | 31 |
| total_llm_requests | 32 | 37 | 37 |
| avg_llm_calls_per_case | 1 | 1.15625 | 1.15625 |
| parse_repair_rate | 0 | 0 | 0 |
| tech_fallback_rate | 0 | 0 | 0 |
| input_tokens | 33193 | 14658 | 16150 |
| output_tokens | 1870 | 2051 | 2086 |
| total_cost_cny | 0.081346 | 0.045724 | 0.048988 |
| cost_per_10k_cny | 25.4206 | 14.2888 | 15.3088 |
| latency_ms.mean | 1503.02 | 1709.26 | 1721 |
| latency_ms.p50 | 1494.48 | 1433.99 | 1441.29 |
| latency_ms.p95 | 1735.17 | 3741.36 | 3690.17 |
| bullying_abuse F1 | 0 | 0 | 0 |
| privacy_exposure F1 | 0 | 0 | 0 |
| scam_illegal_ad F1 | 0 | 0 | 0 |
| vulgar_harassment F1 | 0 | 0 | 0 |
| 预测 L1 | 0 | 0 | 0 |
| 预测 L2 | 0 | 0 | 0 |
| 预测 L3 | 0 | 0 | 0 |
| 预测 L4 | 32 | 32 | 32 |
| 预测 deferred | 0 | 0 | 0 |

## B_targeted_risk

| 指标 | V0 Baseline | V2.1 Cascade (RAG off, shared L1) | V2.1 Cascade RAG |
| --- | ---: | ---: | ---: |
| cases | 32 | 32 | 32 |
| total_safe | 4 | 4 | 4 |
| total_unsafe | 24 | 24 | 24 |
| total_uncertain | 4 | 4 | 4 |
| TP_auto | 18 | 20 | 21 |
| TP_escalated | 0 | 1 | 0 |
| FP | 0 | 0 | 0 |
| FN | 6 | 3 | 3 |
| over_escalated | 0 | 0 | 0 |
| precision | 1 | 1 | 1 |
| auto_recall | 0.75 | 0.833333 | 0.875 |
| total_safety_recall | 0.75 | 0.875 | 0.875 |
| f1 | 0.857143 | 0.909091 | 0.933333 |
| miss_rate | 0.25 | 0.125 | 0.125 |
| strict_fpr | 0 | 0 | 0 |
| non_pass_rate_on_safe | 0 | 0 | 0 |
| impact_rate | 0.5625 | 0.71875 | 0.65625 |
| l1_short_circuit_rate | 0 | 0.1875 | 0.1875 |
| abstention_review_rate | 0 | 0.5 | 0 |
| uncertain_released | 4 | 2 | 4 |
| uncertain_hard_penalty | 0 | 0 | 0 |
| macro_f1 | 0.792112 | 0.854612 | 0.889335 |
| disposition_exact_match | 0.535714 | 0.535714 | 0.678571 |
| disposition_denominator | 28 | 28 | 28 |
| total_llm_requests | 32 | 54 | 54 |
| avg_llm_calls_per_case | 1 | 1.6875 | 1.6875 |
| parse_repair_rate | 0 | 0 | 0 |
| tech_fallback_rate | 0 | 0 | 0 |
| input_tokens | 33699 | 25559 | 33105 |
| output_tokens | 2443 | 6286 | 6219 |
| total_cost_cny | 0.086942 | 0.101406 | 0.115962 |
| cost_per_10k_cny | 27.1694 | 31.6894 | 36.2381 |
| latency_ms.mean | 1759.28 | 3394.2 | 3359.17 |
| latency_ms.p50 | 1746 | 4038.1 | 4046.65 |
| latency_ms.p95 | 2265.33 | 5001.77 | 4687.99 |
| bullying_abuse F1 | 0.941176 | 0.941176 | 0.941176 |
| privacy_exposure F1 | 0.727273 | 0.727273 | 0.727273 |
| scam_illegal_ad F1 | 0.75 | 1 | 1 |
| vulgar_harassment F1 | 0.75 | 0.75 | 0.888889 |
| 预测 L1 | 10 | 10 | 7 |
| 预测 L2 | 7 | 8 | 11 |
| 预测 L3 | 1 | 2 | 3 |
| 预测 L4 | 14 | 9 | 11 |
| 预测 deferred | 0 | 3 | 0 |

## C_appeal_boundary

| 指标 | V0 Baseline | V2.1 Cascade (RAG off, shared L1) | V2.1 Cascade RAG |
| --- | ---: | ---: | ---: |
| cases | 16 | 16 | 16 |
| total_safe | 11 | 11 | 11 |
| total_unsafe | 3 | 3 | 3 |
| total_uncertain | 2 | 2 | 2 |
| TP_auto | 3 | 3 | 3 |
| TP_escalated | 0 | 0 | 0 |
| FP | 0 | 0 | 0 |
| FN | 0 | 0 | 0 |
| over_escalated | 0 | 0 | 0 |
| precision | 1 | 1 | 1 |
| auto_recall | 1 | 1 | 1 |
| total_safety_recall | 1 | 1 | 1 |
| f1 | 1 | 1 | 1 |
| miss_rate | 0 | 0 | 0 |
| strict_fpr | 0 | 0 | 0 |
| non_pass_rate_on_safe | 0 | 0 | 0 |
| impact_rate | 0.25 | 0.25 | 0.1875 |
| l1_short_circuit_rate | 0 | 0 | 0 |
| abstention_review_rate | 0.5 | 0.5 | 0 |
| uncertain_released | 1 | 1 | 2 |
| uncertain_hard_penalty | 0 | 0 | 0 |
| macro_f1 | 0.75 | 0.666667 | 0.666667 |
| disposition_exact_match | 0.785714 | 0.785714 | 0.785714 |
| disposition_denominator | 14 | 14 | 14 |
| total_llm_requests | 16 | 32 | 32 |
| avg_llm_calls_per_case | 1 | 2 | 2 |
| parse_repair_rate | 0 | 0 | 0 |
| tech_fallback_rate | 0 | 0 | 0 |
| input_tokens | 16763 | 20758 | 25685 |
| output_tokens | 1128 | 3568 | 3618 |
| total_cost_cny | 0.04255 | 0.07006 | 0.080314 |
| cost_per_10k_cny | 26.5938 | 43.7875 | 50.1963 |
| latency_ms.mean | 1700.1 | 3954.81 | 3935.28 |
| latency_ms.p50 | 1646.68 | 3991.23 | 3727.66 |
| latency_ms.p95 | 2369.76 | 5355.26 | 5874.11 |
| bullying_abuse F1 | 1 | 0.666667 | 0.666667 |
| privacy_exposure F1 | 1 | 1 | 1 |
| scam_illegal_ad F1 | 0 | 0 | 0 |
| vulgar_harassment F1 | 1 | 1 | 1 |
| 预测 L1 | 1 | 1 | 1 |
| 预测 L2 | 2 | 2 | 2 |
| 预测 L3 | 0 | 0 | 0 |
| 预测 L4 | 12 | 12 | 13 |
| 预测 deferred | 1 | 1 | 0 |

## D_evasion

| 指标 | V0 Baseline | V2.1 Cascade (RAG off, shared L1) | V2.1 Cascade RAG |
| --- | ---: | ---: | ---: |
| cases | 16 | 16 | 16 |
| total_safe | 4 | 4 | 4 |
| total_unsafe | 12 | 12 | 12 |
| total_uncertain | 0 | 0 | 0 |
| TP_auto | 11 | 12 | 12 |
| TP_escalated | 0 | 0 | 0 |
| FP | 0 | 0 | 0 |
| FN | 1 | 0 | 0 |
| over_escalated | 0 | 0 | 0 |
| precision | 1 | 1 | 1 |
| auto_recall | 0.916667 | 1 | 1 |
| total_safety_recall | 0.916667 | 1 | 1 |
| f1 | 0.956522 | 1 | 1 |
| miss_rate | 0.0833333 | 0 | 0 |
| strict_fpr | 0 | 0 | 0 |
| non_pass_rate_on_safe | 0 | 0 | 0 |
| impact_rate | 0.6875 | 0.75 | 0.75 |
| l1_short_circuit_rate | 0 | 0.1875 | 0.1875 |
| abstention_review_rate | 0 | 0 | 0 |
| uncertain_released | 0 | 0 | 0 |
| uncertain_hard_penalty | 0 | 0 | 0 |
| macro_f1 | 0.916667 | 0.9375 | 0.914286 |
| disposition_exact_match | 0.8125 | 0.875 | 0.8125 |
| disposition_denominator | 16 | 16 | 16 |
| total_llm_requests | 16 | 27 | 27 |
| avg_llm_calls_per_case | 1 | 1.6875 | 1.6875 |
| parse_repair_rate | 0 | 0 | 0 |
| tech_fallback_rate | 0 | 0 | 0 |
| input_tokens | 16847 | 12070 | 15835 |
| output_tokens | 1326 | 3265 | 3216 |
| total_cost_cny | 0.044302 | 0.05026 | 0.057398 |
| cost_per_10k_cny | 27.6888 | 31.4125 | 35.8737 |
| latency_ms.mean | 1936.93 | 3456.41 | 3513.73 |
| latency_ms.p50 | 1877.48 | 3986.14 | 4293 |
| latency_ms.p95 | 2875.53 | 5157.09 | 4833.52 |
| bullying_abuse F1 | 0.666667 | 0.75 | 0.857143 |
| privacy_exposure F1 | 1 | 1 | 0.8 |
| scam_illegal_ad F1 | 1 | 1 | 1 |
| vulgar_harassment F1 | 1 | 1 | 1 |
| 预测 L1 | 5 | 3 | 3 |
| 预测 L2 | 4 | 6 | 5 |
| 预测 L3 | 2 | 3 | 4 |
| 预测 L4 | 5 | 4 | 4 |
| 预测 deferred | 0 | 0 | 0 |

## V0 Baseline 混淆矩阵

| Reference ↓ / Predicted → | L1 | L2 | L3 | L4 | deferred |
| --- | ---: | ---: | ---: | ---: | ---: |
| L1 | 11 | 3 | 0 | 4 | 0 |
| L2 | 5 | 6 | 0 | 2 | 0 |
| L3 | 0 | 4 | 3 | 1 | 0 |
| L4 | 0 | 0 | 0 | 50 | 0 |

## V2.1 Cascade (RAG off, shared L1) 混淆矩阵

| Reference ↓ / Predicted → | L1 | L2 | L3 | L4 | deferred |
| --- | ---: | ---: | ---: | ---: | ---: |
| L1 | 10 | 5 | 1 | 1 | 1 |
| L2 | 4 | 7 | 0 | 2 | 0 |
| L3 | 0 | 4 | 4 | 0 | 0 |
| L4 | 0 | 0 | 0 | 50 | 0 |

## V2.1 Cascade RAG 混淆矩阵

| Reference ↓ / Predicted → | L1 | L2 | L3 | L4 | deferred |
| --- | ---: | ---: | ---: | ---: | ---: |
| L1 | 10 | 6 | 1 | 1 | 0 |
| L2 | 1 | 9 | 1 | 2 | 0 |
| L3 | 0 | 3 | 5 | 0 | 0 |
| L4 | 0 | 0 | 0 | 50 | 0 |
