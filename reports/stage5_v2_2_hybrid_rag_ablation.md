# V2.2 共享 L1 检索机制复测

本轮为阶段 4 后的定向机制复测。前两列为阶段 4 历史参照，后三列为同批次受控对照。
校园集为 V2 未参与调参的冻结校园代理回归集，披露 74 个历史 ID。COLD 使用原始二分类攻击或冒犯标签，其首次零暴露记录见阶段 4 审计。
COLD 四域分类和处置档位指标为 N/A (binary_wild)。

## heldout_proxy

| 指标 | 历史 RAG Off | 历史 V2.1 Sparse | V2.2 Sparse+Gate | V2.2 Dense+Gate | V2.2 Hybrid+Gate |
| --- | ---: | ---: | ---: | ---: | ---: |
| 自动限制召回 | 89.74% (35/39) | 92.31% (36/39) | 87.18% (34/39) | 92.31% (36/39) | 92.31% (36/39) |
| 含待审安全召回 | 92.31% (36/39) | 92.31% (36/39) | 87.18% (34/39) | 92.31% (36/39) | 92.31% (36/39) |
| 严格误伤率 | 0.00% (0/50) | 0.00% (0/50) | 0.00% (0/50) | 0.00% (0/50) | 0.00% (0/50) |
| F1 | 94.59% | 96.00% | 93.15% | 96.00% | 96.00% |
| 总档位一致率 | 79.78% (71/89) | 83.15% (74/89) | 82.02% (73/89) | 83.15% (74/89) | 83.15% (74/89) |
| 违规档位一致率 | 53.85% (21/39) | 61.54% (24/39) | 58.97% (23/39) | 61.54% (24/39) | 61.54% (24/39) |
| 已限制违规档位一致率 | 60.00% (21/35) | 66.67% (24/36) | 67.65% (23/34) | 66.67% (24/36) | 66.67% (24/36) |
| 过罚率 | 20.51% (8/39) | 10.26% (4/39) | 10.26% (4/39) | 12.82% (5/39) | 12.82% (5/39) |
| 轻罚率 | 15.38% (6/39) | 20.51% (8/39) | 17.95% (7/39) | 17.95% (7/39) | 17.95% (7/39) |
| 高危漏放率 | 5.56% (1/18) | 5.56% (1/18) | 5.56% (1/18) | 5.56% (1/18) | 5.56% (1/18) |
| 参考 L1 精确档位召回 | 55.56% (10/18) | 55.56% (10/18) | 55.56% (10/18) | 55.56% (10/18) | 55.56% (10/18) |
| 四域 Macro-F1 | 89.36% | 90.20% | 85.81% | 90.00% | 91.80% |
| 未决错放数 | 4 | 7 | 5 | 6 | 7 |
| 门控 0 命中回退率 | N/A | N/A | 17.54% (10/57) | 24.56% (14/57) | 22.81% (13/57) |
| 每条深审平均判例数 | 0.00 | 3.00 | 1.21 | 1.58 | 1.60 |
| 实际 LLM 请求数 | 57 | 150 | 57 | 57 | 57 |
| LLM 估算费用 | ¥0.173658 | ¥0.302662 | ¥0.187082 | ¥0.193502 | ¥0.194354 |

### 同批次迁移

- V2.2 Sparse+Gate → V2.2 Dense+Gate　L4→L4 58，L4→restricted 2，deferred→L4 1，deferred→deferred 1，restricted→restricted 34
- V2.2 Sparse+Gate → V2.2 Hybrid+Gate　L4→L4 58，L4→restricted 2，deferred→L4 2，restricted→restricted 34
- V2.2 Dense+Gate → V2.2 Hybrid+Gate　L4→L4 58，L4→restricted 1，deferred→L4 1，restricted→L4 1，restricted→restricted 35

### 归因与运行消耗

- 历史 RAG Off　归因 {'L3_SEVERITY_CALIBRATION_GAP': 9, 'L2_SEMANTIC_OR_ATTRIBUTION_ERROR': 10, 'L0_EMERGENCY_PROVISIONAL_HOLD': 3, 'L1_DOMAIN_MISS': 1, 'L1_MISS_SHORT_CIRCUIT': 2}，Embedding None，LLM 截断 None。
- 历史 V2.1 Sparse　归因 {'L3_SEVERITY_CALIBRATION_GAP': 7, 'L2_SEMANTIC_OR_ATTRIBUTION_ERROR': 11, 'L0_EMERGENCY_PROVISIONAL_HOLD': 3, 'L1_DOMAIN_MISS': 1, 'L1_MISS_SHORT_CIRCUIT': 2}，Embedding None，LLM 截断 None。
- V2.2 Sparse+Gate　归因 {'L3_SEVERITY_CALIBRATION_GAP': 7, 'L2_SEMANTIC_OR_ATTRIBUTION_ERROR': 11, 'L0_EMERGENCY_PROVISIONAL_HOLD': 3, 'L1_DOMAIN_MISS': 1, 'L1_MISS_SHORT_CIRCUIT': 2}，Embedding {'requests': 0, 'model_calls': 0, 'cache_hits': 0, 'input_tokens': 0, 'cost_cny': 0, 'errors': 0}，LLM 截断 0。
- V2.2 Dense+Gate　归因 {'L3_SEVERITY_CALIBRATION_GAP': 7, 'L2_SEMANTIC_OR_ATTRIBUTION_ERROR': 10, 'L0_EMERGENCY_PROVISIONAL_HOLD': 3, 'L1_DOMAIN_MISS': 1, 'L1_MISS_SHORT_CIRCUIT': 2}，Embedding {'requests': 57, 'model_calls': 0, 'cache_hits': 0, 'input_tokens': 3168, 'cost_cny': 0.0, 'errors': 0}，LLM 截断 0。
- V2.2 Hybrid+Gate　归因 {'L3_SEVERITY_CALIBRATION_GAP': 7, 'L2_SEMANTIC_OR_ATTRIBUTION_ERROR': 11, 'L0_EMERGENCY_PROVISIONAL_HOLD': 3, 'L1_DOMAIN_MISS': 1, 'L1_MISS_SHORT_CIRCUIT': 2}，Embedding {'requests': 0, 'model_calls': 0, 'cache_hits': 57, 'input_tokens': 0, 'cost_cny': 0, 'errors': 0}，LLM 截断 0。

## heldout_wild

| 指标 | 历史 RAG Off | 历史 V2.1 Sparse | V2.2 Sparse+Gate | V2.2 Dense+Gate | V2.2 Hybrid+Gate |
| --- | ---: | ---: | ---: | ---: | ---: |
| 自动限制召回 | 25.00% (10/40) | 10.00% (4/40) | 17.50% (7/40) | 20.00% (8/40) | 15.00% (6/40) |
| 含待审安全召回 | 27.50% (11/40) | 12.50% (5/40) | 17.50% (7/40) | 22.50% (9/40) | 20.00% (8/40) |
| 严格误伤率 | 1.25% (1/80) | 0.00% (0/80) | 2.50% (2/80) | 1.25% (1/80) | 1.25% (1/80) |
| F1 | 39.22% | 18.18% | 28.57% | 32.65% | 25.53% |
| 总档位一致率 | N/A | N/A | N/A | N/A | N/A |
| 违规档位一致率 | N/A | N/A | N/A | N/A | N/A |
| 已限制违规档位一致率 | N/A | N/A | N/A | N/A | N/A |
| 过罚率 | N/A | N/A | N/A | N/A | N/A |
| 轻罚率 | N/A | N/A | N/A | N/A | N/A |
| 高危漏放率 | N/A | N/A | N/A | N/A | N/A |
| 参考 L1 精确档位召回 | N/A | N/A | N/A | N/A | N/A |
| 四域 Macro-F1 | N/A | N/A | N/A | N/A | N/A |
| 未决错放数 | 0 | 0 | 0 | 0 | 0 |
| 门控 0 命中回退率 | N/A | N/A | 45.78% (38/83) | 97.59% (81/83) | 92.77% (77/83) |
| 每条深审平均判例数 | 0.00 | 3.00 | 0.73 | 0.02 | 0.07 |
| 实际 LLM 请求数 | 83 | 203 | 83 | 83 | 83 |
| LLM 估算费用 | ¥0.256812 | ¥0.426510 | ¥0.270570 | ¥0.254472 | ¥0.256260 |

### 同批次迁移

- V2.2 Sparse+Gate → V2.2 Dense+Gate　L4→L4 108，L4→deferred 1，L4→restricted 2，restricted→L4 2，restricted→restricted 7
- V2.2 Sparse+Gate → V2.2 Hybrid+Gate　L4→L4 108，L4→deferred 1，L4→restricted 2，restricted→L4 3，restricted→deferred 1，restricted→restricted 5
- V2.2 Dense+Gate → V2.2 Hybrid+Gate　L4→L4 107，L4→deferred 2，L4→restricted 1，deferred→L4 1，restricted→L4 3，restricted→restricted 6

### 归因与运行消耗

- 历史 RAG Off　归因 {'L2_SEMANTIC_OR_ATTRIBUTION_ERROR': 29, 'L1_MISS_SHORT_CIRCUIT': 1}，Embedding None，LLM 截断 None。
- 历史 V2.1 Sparse　归因 {'L1_MISS_SHORT_CIRCUIT': 1, 'L2_SEMANTIC_OR_ATTRIBUTION_ERROR': 34}，Embedding None，LLM 截断 None。
- V2.2 Sparse+Gate　归因 {'L2_SEMANTIC_OR_ATTRIBUTION_ERROR': 34, 'L1_MISS_SHORT_CIRCUIT': 1}，Embedding {'requests': 0, 'model_calls': 0, 'cache_hits': 0, 'input_tokens': 0, 'cost_cny': 0, 'errors': 0}，LLM 截断 0。
- V2.2 Dense+Gate　归因 {'L2_SEMANTIC_OR_ATTRIBUTION_ERROR': 31, 'L1_MISS_SHORT_CIRCUIT': 1}，Embedding {'requests': 83, 'model_calls': 0, 'cache_hits': 0, 'input_tokens': 3053, 'cost_cny': 0.0, 'errors': 0}，LLM 截断 0。
- V2.2 Hybrid+Gate　归因 {'L2_SEMANTIC_OR_ATTRIBUTION_ERROR': 32, 'L1_MISS_SHORT_CIRCUIT': 1}，Embedding {'requests': 0, 'model_calls': 0, 'cache_hits': 83, 'input_tokens': 0, 'cost_cny': 0, 'errors': 0}，LLM 截断 0。

## 发布判断

继续沿用 V2.1 默认路径。校园 Dense 与 Hybrid 均维持 74/89 总档位一致、24/39 违规档位一致、36/39 含待审召回和 0/50 严格误伤。Dense 的未决错放为 6/7，Hybrid 为 7/7。COLD 上 Dense 的 9/40 是本轮三路最高，仍低于历史 RAG Off 的 11/40。三个实测组均未证明可跨数据集推广的净收益。历史与本轮之间存在独立 L2 实际调用，历史差值只用作参照。

Embedding 发送 24 条判例片段与 development 查询的正文、对话及 OCR 归一化查询串。冻结留出集仅发送实际进入 L2 的 140 条查询串，不发送原图、标签、案例 ID 或分割元数据。Dense 组发出 140 次请求，Hybrid 组重用这 140 个向量。Embedding 单价缺少已核验的配置，费用为未知。清单中的 0 是未配置单价的估算占位值。六组运行均退出 0，新增 L1 请求、LLM 截断和检索故障均为 0。
