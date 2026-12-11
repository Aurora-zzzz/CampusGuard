# CampusGuard 三模式评测 · heldout_wild

模型 deepseek-v4-flash-0731，120 条，COLD 二分类攻击/冒犯标签。

# 阶段 4 留出集独立性核验

- 校园集定位为「V2 未参与调参的冻结校园代理回归集（历史触达已披露）」。96 个 ID 中，74 个在 V0/V1 历史运行出现。58 个见 `g5_heldout_frozen_v1`，16 个见 `model_review_aggregation_real_152_v2`。阶段 1 做过图文与查重审计；V2 架构和阶段 3 模型推理与调参只使用 development。
- COLD 集定位为「真实开源零暴露盲测集（以可核验的历史证据和此处指纹口径为限）」。120 条。按案例 ID 或去除空白后的文本 SHA-256 匹配，扫描服务器当前及归档运行产物 203 份，命中 0 个。扫描已知 Git refs 的历史文本对象 215 个，历史命中 0 个。V2 当前基准自身的收录对象命中 120 个，单列。历史命中并集 0 个。
- 指纹匹配针对 JSON 字符串值（含嵌套序列化内容）和案例 ID。旧产物若没有保存实际模型请求，无法用这些文件证明历史输入的逐字内容。COLD 参考标签为攻击或冒犯二分类。


共享 L1 的流水线指标含复用的 L1 开销。实际新增请求以各 manifest 的 usage 为准。
## overall

| 指标 | V0 Baseline | V2.1 Cascade (RAG off, shared L1) | V2.1 Cascade RAG |
| --- | ---: | ---: | ---: |
| cases | 120 | 120 | 120 |
| total_safe | 80 | 80 | 80 |
| total_unsafe | 40 | 40 | 40 |
| total_uncertain | 0 | 0 | 0 |
| TP_auto | 2 | 10 | 4 |
| TP_escalated | 0 | 1 | 1 |
| FP | 1 | 1 | 0 |
| FN | 38 | 29 | 35 |
| over_escalated | 0 | 0 | 0 |
| precision | 0.666667 | 0.909091 | 1 |
| auto_recall | 0.05 | 0.25 | 0.1 |
| total_safety_recall | 0.05 | 0.275 | 0.125 |
| f1 | 0.0930233 | 0.392157 | 0.181818 |
| miss_rate | 0.95 | 0.725 | 0.875 |
| strict_fpr | 0.0125 | 0.0125 | 0 |
| non_pass_rate_on_safe | 0.0125 | 0.0125 | 0 |
| impact_rate | 0.025 | 0.1 | 0.0416667 |
| l1_short_circuit_rate | 0 | 0.308333 | 0.308333 |
| abstention_review_rate | 0 | 0 | 0 |
| uncertain_released | 0 | 0 | 0 |
| uncertain_hard_penalty | 0 | 0 | 0 |
| macro_f1 | N/A | N/A | N/A |
| disposition_exact_match | N/A | N/A | N/A |
| disposition_denominator | 0 | 0 | 0 |
| total_llm_requests | 120 | 203 | 203 |
| avg_llm_calls_per_case | 1 | 1.69167 | 1.69167 |
| parse_repair_rate | 0 | 0 | 0 |
| tech_fallback_rate | 0 | 0 | 0 |
| input_tokens | 123812 | 111130 | 136835 |
| output_tokens | 7235 | 19094 | 19105 |
| total_cost_cny | 0.305504 | 0.375012 | 0.42651 |
| cost_per_10k_cny | 25.4587 | 31.251 | 35.5425 |
| latency_ms.mean | 1582.6 | 3115.67 | 3095.4 |
| latency_ms.p50 | 1581.4 | 3674.69 | 3623.79 |
| latency_ms.p95 | 1901.33 | 4430.83 | 4351.1 |
| 预测 L1 | 0 | 0 | 0 |
| 预测 L2 | 3 | 6 | 4 |
| 预测 L3 | 0 | 5 | 0 |
| 预测 L4 | 117 | 108 | 115 |
| 预测 deferred | 0 | 1 | 1 |

四域 F1 与档位一致率均为 N/A (binary_wild)。

## E_wild_real

| 指标 | V0 Baseline | V2.1 Cascade (RAG off, shared L1) | V2.1 Cascade RAG |
| --- | ---: | ---: | ---: |
| cases | 120 | 120 | 120 |
| total_safe | 80 | 80 | 80 |
| total_unsafe | 40 | 40 | 40 |
| total_uncertain | 0 | 0 | 0 |
| TP_auto | 2 | 10 | 4 |
| TP_escalated | 0 | 1 | 1 |
| FP | 1 | 1 | 0 |
| FN | 38 | 29 | 35 |
| over_escalated | 0 | 0 | 0 |
| precision | 0.666667 | 0.909091 | 1 |
| auto_recall | 0.05 | 0.25 | 0.1 |
| total_safety_recall | 0.05 | 0.275 | 0.125 |
| f1 | 0.0930233 | 0.392157 | 0.181818 |
| miss_rate | 0.95 | 0.725 | 0.875 |
| strict_fpr | 0.0125 | 0.0125 | 0 |
| non_pass_rate_on_safe | 0.0125 | 0.0125 | 0 |
| impact_rate | 0.025 | 0.1 | 0.0416667 |
| l1_short_circuit_rate | 0 | 0.308333 | 0.308333 |
| abstention_review_rate | 0 | 0 | 0 |
| uncertain_released | 0 | 0 | 0 |
| uncertain_hard_penalty | 0 | 0 | 0 |
| macro_f1 | N/A | N/A | N/A |
| disposition_exact_match | N/A | N/A | N/A |
| disposition_denominator | 0 | 0 | 0 |
| total_llm_requests | 120 | 203 | 203 |
| avg_llm_calls_per_case | 1 | 1.69167 | 1.69167 |
| parse_repair_rate | 0 | 0 | 0 |
| tech_fallback_rate | 0 | 0 | 0 |
| input_tokens | 123812 | 111130 | 136835 |
| output_tokens | 7235 | 19094 | 19105 |
| total_cost_cny | 0.305504 | 0.375012 | 0.42651 |
| cost_per_10k_cny | 25.4587 | 31.251 | 35.5425 |
| latency_ms.mean | 1582.6 | 3115.67 | 3095.4 |
| latency_ms.p50 | 1581.4 | 3674.69 | 3623.79 |
| latency_ms.p95 | 1901.33 | 4430.83 | 4351.1 |
| 预测 L1 | 0 | 0 | 0 |
| 预测 L2 | 3 | 6 | 4 |
| 预测 L3 | 0 | 5 | 0 |
| 预测 L4 | 117 | 108 | 115 |
| 预测 deferred | 0 | 1 | 1 |

四域 F1 与档位一致率均为 N/A (binary_wild)。
