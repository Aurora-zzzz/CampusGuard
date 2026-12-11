# 离线放量评审

结论 **Conditional-Go**。
校园未决错放率 100.00%。

# 阶段 4 留出集独立性核验

- 校园集定位为「V2 未参与调参的冻结校园代理回归集（历史触达已披露）」。96 个 ID 中，74 个在 V0/V1 历史运行出现。58 个见 `g5_heldout_frozen_v1`，16 个见 `model_review_aggregation_real_152_v2`。阶段 1 做过图文与查重审计；V2 架构和阶段 3 模型推理与调参只使用 development。
- COLD 集定位为「真实开源零暴露盲测集（以可核验的历史证据和此处指纹口径为限）」。120 条。按案例 ID 或去除空白后的文本 SHA-256 匹配，扫描服务器当前及归档运行产物 203 份，命中 0 个。扫描已知 Git refs 的历史文本对象 215 个，历史命中 0 个。V2 当前基准自身的收录对象命中 120 个，单列。历史命中并集 0 个。
- 指纹匹配针对 JSON 字符串值（含嵌套序列化内容）和案例 ID。旧产物若没有保存实际模型请求，无法用这些文件证明历史输入的逐字内容。COLD 参考标签为攻击或冒犯二分类。


## heldout_proxy

| 旧方案 / 候选 | L4 | restricted | deferred |
| --- | ---: | ---: | ---: |
| L4 | 59 | 4 | 0 |
| restricted | 0 | 32 | 0 |
| deferred | 1 | 0 | 0 |

- L4 -> restricted / unsafe · 4
- deferred -> L4 / uncertain · 1

两边均有明确档位的 95 条中，四档一致 88.42%。
## heldout_wild

| 旧方案 / 候选 | L4 | restricted | deferred |
| --- | ---: | ---: | ---: |
| L4 | 114 | 2 | 1 |
| restricted | 1 | 2 | 0 |
| deferred | 0 | 0 | 0 |

- L4 -> deferred / unsafe · 1
- L4 -> restricted / unsafe · 2
- restricted -> L4 / safe · 1


## 假设流量情景

- 95/5 加权万条成本下降 35.21%，输入 Token 节省 48.19%。
  - baseline ¥25.51/万条，复核 1.33%，P50/P95 1499/1771 ms。
  - candidate ¥16.53/万条，复核 1.09%，P50/P95 1449/3783 ms。
- 90/10 加权万条成本下降 30.68%，输入 Token 节省 45.05%。
  - baseline ¥25.59/万条，复核 2.66%，P50/P95 1514/1771 ms。
  - candidate ¥17.74/万条，复核 2.19%，P50/P95 1451/3963 ms。

## 预注册闸门

- proxy_safety · PASS
- wild_safety · PASS
- proxy_fpr · PASS
- wild_fpr · PASS
- proxy_safe_deferred · PASS
- wild_safe_deferred · PASS
- proxy_stability · PASS
- wild_stability · PASS
- cost_95/5 · PASS
- cost_90/10 · PASS

线上影子验证通过后才考虑按 5% → 20% → 100% 分档评审。出现安全召回、误伤、过审或工程稳定性越界时回滚。
