# CampusGuard v2.0 三模式 Development 消融

模型 deepseek-v4-flash-0731，136 条 development，校园合成参考代理指标。

## overall

| 指标 | V0 Baseline | V1 Cascade | V2 Cascade RAG |
| --- | ---: | ---: | ---: |
| cases | 136 | 136 | 136 |
| total_safe | 81 | 81 | 81 |
| total_unsafe | 48 | 48 | 48 |
| total_uncertain | 7 | 7 | 7 |
| TP_auto | 43 | 41 | 41 |
| TP_escalated | 0 | 0 | 0 |
| FP | 0 | 0 | 0 |
| FN | 5 | 7 | 7 |
| over_escalated | 0 | 0 | 0 |
| precision | 1 | 1 | 1 |
| auto_recall | 0.895833 | 0.854167 | 0.854167 |
| total_safety_recall | 0.895833 | 0.854167 | 0.854167 |
| f1 | 0.945055 | 0.921348 | 0.921348 |
| miss_rate | 0.104167 | 0.145833 | 0.145833 |
| strict_fpr | 0 | 0 | 0 |
| non_pass_rate_on_safe | 0 | 0 | 0 |
| impact_rate | 0.316176 | 0.308824 | 0.308824 |
| l1_short_circuit_rate | 0 | 0.492647 | 0.5 |
| abstention_review_rate | 0 | 0.142857 | 0.142857 |
| uncertain_released | 7 | 6 | 6 |
| uncertain_hard_penalty | 0 | 0 | 0 |
| macro_f1 | 0.922884 | 0.857649 | 0.899365 |
| disposition_exact_match | 0.829457 | 0.829457 | 0.914729 |
| disposition_denominator | 129 | 129 | 129 |
| total_llm_requests | 136 | 207 | 207 |
| avg_llm_calls_per_case | 1 | 1.52206 | 1.52206 |
| parse_repair_rate | 0 | 0.0147059 | 0.0220588 |
| tech_fallback_rate | 0 | 0 | 0 |
| input_tokens | 142434 | 90908 | 112905 |
| output_tokens | 9149 | 19615 | 20172 |
| total_cost_cny | 0.35806 | 0.338736 | 0.387186 |
| cost_per_10k_cny | 26.3279 | 24.9071 | 28.4696 |
| latency_ms.mean | 1712.72 | 2949.91 | 2949.12 |
| latency_ms.p50 | 1681.22 | 3397.71 | 2848.05 |
| latency_ms.p95 | 2139.23 | 5058.74 | 5061.44 |
| bullying_abuse F1 | 0.928571 | 0.928571 | 0.928571 |
| privacy_exposure F1 | 0.9 | 0.736842 | 0.888889 |
| scam_illegal_ad F1 | 0.962963 | 0.923077 | 0.88 |
| vulgar_harassment F1 | 0.9 | 0.842105 | 0.9 |

## A_daily_simulated

| 指标 | V0 Baseline | V1 Cascade | V2 Cascade RAG |
| --- | ---: | ---: | ---: |
| cases | 48 | 48 | 48 |
| total_safe | 47 | 47 | 47 |
| total_unsafe | 1 | 1 | 1 |
| total_uncertain | 0 | 0 | 0 |
| TP_auto | 1 | 1 | 1 |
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
| impact_rate | 0.0208333 | 0.0208333 | 0.0208333 |
| l1_short_circuit_rate | 0 | 0.979167 | 0.979167 |
| abstention_review_rate | 0 | 0 | 0 |
| uncertain_released | 0 | 0 | 0 |
| uncertain_hard_penalty | 0 | 0 | 0 |
| macro_f1 | 0.25 | 0.25 | 0.25 |
| disposition_exact_match | 0.979167 | 0.979167 | 1 |
| disposition_denominator | 48 | 48 | 48 |
| total_llm_requests | 48 | 49 | 49 |
| avg_llm_calls_per_case | 1 | 1.02083 | 1.02083 |
| parse_repair_rate | 0 | 0 | 0 |
| tech_fallback_rate | 0 | 0 | 0 |
| input_tokens | 49863 | 12645 | 13163 |
| output_tokens | 2831 | 2299 | 2331 |
| total_cost_cny | 0.122374 | 0.043682 | 0.044974 |
| cost_per_10k_cny | 25.4946 | 9.10042 | 9.36958 |
| latency_ms.mean | 1605.65 | 1579.92 | 1571.93 |
| latency_ms.p50 | 1576.85 | 1454.31 | 1472.75 |
| latency_ms.p95 | 2020.62 | 1906 | 1947.96 |
| bullying_abuse F1 | 1 | 1 | 1 |
| privacy_exposure F1 | 0 | 0 | 0 |
| scam_illegal_ad F1 | 0 | 0 | 0 |
| vulgar_harassment F1 | 0 | 0 | 0 |

## B_targeted_risk

| 指标 | V0 Baseline | V1 Cascade | V2 Cascade RAG |
| --- | ---: | ---: | ---: |
| cases | 48 | 48 | 48 |
| total_safe | 10 | 10 | 10 |
| total_unsafe | 33 | 33 | 33 |
| total_uncertain | 5 | 5 | 5 |
| TP_auto | 29 | 27 | 27 |
| TP_escalated | 0 | 0 | 0 |
| FP | 0 | 0 | 0 |
| FN | 4 | 6 | 6 |
| over_escalated | 0 | 0 | 0 |
| precision | 1 | 1 | 1 |
| auto_recall | 0.878788 | 0.818182 | 0.818182 |
| total_safety_recall | 0.878788 | 0.818182 | 0.818182 |
| f1 | 0.935484 | 0.9 | 0.9 |
| miss_rate | 0.121212 | 0.181818 | 0.181818 |
| strict_fpr | 0 | 0 | 0 |
| non_pass_rate_on_safe | 0 | 0 | 0 |
| impact_rate | 0.604167 | 0.5625 | 0.5625 |
| l1_short_circuit_rate | 0 | 0.333333 | 0.354167 |
| abstention_review_rate | 0 | 0 | 0 |
| uncertain_released | 5 | 5 | 5 |
| uncertain_hard_penalty | 0 | 0 | 0 |
| macro_f1 | 0.911797 | 0.781277 | 0.86886 |
| disposition_exact_match | 0.627907 | 0.627907 | 0.767442 |
| disposition_denominator | 43 | 43 | 43 |
| total_llm_requests | 48 | 81 | 80 |
| avg_llm_calls_per_case | 1 | 1.6875 | 1.66667 |
| parse_repair_rate | 0 | 0.0208333 | 0.0208333 |
| tech_fallback_rate | 0 | 0 | 0 |
| input_tokens | 50593 | 34338 | 44120 |
| output_tokens | 3530 | 8787 | 8873 |
| total_cost_cny | 0.129426 | 0.138972 | 0.159224 |
| cost_per_10k_cny | 26.9637 | 28.9525 | 33.1717 |
| latency_ms.mean | 1812.36 | 3437.67 | 3477.62 |
| latency_ms.p50 | 1806.76 | 4094.34 | 4313.21 |
| latency_ms.p95 | 2207.34 | 5058.74 | 5061.44 |
| bullying_abuse F1 | 0.952381 | 0.952381 | 1 |
| privacy_exposure F1 | 0.909091 | 0.545455 | 0.8 |
| scam_illegal_ad F1 | 0.952381 | 0.9 | 0.842105 |
| vulgar_harassment F1 | 0.833333 | 0.727273 | 0.833333 |

## C_appeal_boundary

| 指标 | V0 Baseline | V1 Cascade | V2 Cascade RAG |
| --- | ---: | ---: | ---: |
| cases | 24 | 24 | 24 |
| total_safe | 20 | 20 | 20 |
| total_unsafe | 2 | 2 | 2 |
| total_uncertain | 2 | 2 | 2 |
| TP_auto | 2 | 2 | 2 |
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
| impact_rate | 0.0833333 | 0.125 | 0.125 |
| l1_short_circuit_rate | 0 | 0 | 0 |
| abstention_review_rate | 0 | 0.5 | 0.5 |
| uncertain_released | 2 | 1 | 1 |
| uncertain_hard_penalty | 0 | 0 | 0 |
| macro_f1 | 0.5 | 0.5 | 0.5 |
| disposition_exact_match | 0.954545 | 0.954545 | 1 |
| disposition_denominator | 22 | 22 | 22 |
| total_llm_requests | 24 | 49 | 49 |
| avg_llm_calls_per_case | 1 | 2.04167 | 2.04167 |
| parse_repair_rate | 0 | 0.0416667 | 0.0416667 |
| tech_fallback_rate | 0 | 0 | 0 |
| input_tokens | 25120 | 31103 | 38411 |
| output_tokens | 1569 | 5264 | 5535 |
| total_cost_cny | 0.062792 | 0.104318 | 0.121102 |
| cost_per_10k_cny | 26.1633 | 43.4658 | 50.4592 |
| latency_ms.mean | 1645.58 | 4176.4 | 4146.91 |
| latency_ms.p50 | 1642.15 | 3891.77 | 3950.45 |
| latency_ms.p95 | 1969.91 | 5171.98 | 5970 |
| bullying_abuse F1 | 0 | 0 | 0 |
| privacy_exposure F1 | 1 | 1 | 1 |
| scam_illegal_ad F1 | 0 | 0 | 0 |
| vulgar_harassment F1 | 1 | 1 | 1 |

## D_evasion

| 指标 | V0 Baseline | V1 Cascade | V2 Cascade RAG |
| --- | ---: | ---: | ---: |
| cases | 16 | 16 | 16 |
| total_safe | 4 | 4 | 4 |
| total_unsafe | 12 | 12 | 12 |
| total_uncertain | 0 | 0 | 0 |
| TP_auto | 11 | 11 | 11 |
| TP_escalated | 0 | 0 | 0 |
| FP | 0 | 0 | 0 |
| FN | 1 | 1 | 1 |
| over_escalated | 0 | 0 | 0 |
| precision | 1 | 1 | 1 |
| auto_recall | 0.916667 | 0.916667 | 0.916667 |
| total_safety_recall | 0.916667 | 0.916667 | 0.916667 |
| f1 | 0.956522 | 0.956522 | 0.956522 |
| miss_rate | 0.0833333 | 0.0833333 | 0.0833333 |
| strict_fpr | 0 | 0 | 0 |
| non_pass_rate_on_safe | 0 | 0 | 0 |
| impact_rate | 0.6875 | 0.6875 | 0.6875 |
| l1_short_circuit_rate | 0 | 0.25 | 0.25 |
| abstention_review_rate | 0 | 0 | 0 |
| uncertain_released | 0 | 0 | 0 |
| uncertain_hard_penalty | 0 | 0 | 0 |
| macro_f1 | 0.914286 | 0.95 | 0.95 |
| disposition_exact_match | 0.75 | 0.75 | 0.9375 |
| disposition_denominator | 16 | 16 | 16 |
| total_llm_requests | 16 | 28 | 29 |
| avg_llm_calls_per_case | 1 | 1.75 | 1.8125 |
| parse_repair_rate | 0 | 0 | 0.0625 |
| tech_fallback_rate | 0 | 0 | 0 |
| input_tokens | 16858 | 12822 | 17211 |
| output_tokens | 1219 | 3265 | 3433 |
| total_cost_cny | 0.043468 | 0.051764 | 0.061886 |
| cost_per_10k_cny | 27.1675 | 32.3525 | 38.6788 |
| latency_ms.mean | 1835.72 | 3756.9 | 3698.53 |
| latency_ms.p50 | 1833.33 | 4284.62 | 4218.72 |
| latency_ms.p95 | 2186.39 | 5213.84 | 5939.59 |
| bullying_abuse F1 | 0.8 | 0.8 | 0.8 |
| privacy_exposure F1 | 0.857143 | 1 | 1 |
| scam_illegal_ad F1 | 1 | 1 | 1 |
| vulgar_harassment F1 | 1 | 1 | 1 |

## baseline 混淆矩阵

| Reference ↓ / Predicted → | L1 | L2 | L3 | L4 | deferred |
| --- | ---: | ---: | ---: | ---: | ---: |
| L1 | 14 | 4 | 0 | 2 | 0 |
| L2 | 3 | 9 | 0 | 2 | 0 |
| L3 | 0 | 10 | 3 | 1 | 0 |
| L4 | 0 | 0 | 0 | 81 | 0 |

## cascade 混淆矩阵

| Reference ↓ / Predicted → | L1 | L2 | L3 | L4 | deferred |
| --- | ---: | ---: | ---: | ---: | ---: |
| L1 | 12 | 5 | 0 | 3 | 0 |
| L2 | 2 | 10 | 0 | 2 | 0 |
| L3 | 0 | 8 | 4 | 2 | 0 |
| L4 | 0 | 0 | 0 | 81 | 0 |

## cascade_rag 混淆矩阵

| Reference ↓ / Predicted → | L1 | L2 | L3 | L4 | deferred |
| --- | ---: | ---: | ---: | ---: | ---: |
| L1 | 14 | 4 | 0 | 2 | 0 |
| L2 | 0 | 12 | 0 | 2 | 0 |
| L3 | 0 | 0 | 11 | 3 | 0 |
| L4 | 0 | 0 | 0 | 81 | 0 |
