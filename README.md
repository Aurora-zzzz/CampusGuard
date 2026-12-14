# CampusGuard v2.2

## V2.2 检索机制复测

V2.2 为原有级联增加可选的 Sparse、Dense 与 Hybrid RRF 检索门控。三路复测共享阶段 4 的实际 L0/L1，分别执行深审。阶段 4 的历史 RAG Off 与无门控 Sparse 结果作为参照。

默认入口沿用 V2.1 的无门控 Sparse。阶段 4 的 `Conditional-Go` 仍是对应冻结版本的离线评审结论。

- [五列对照与逐案迁移](reports/stage5_v2_2_hybrid_rag_ablation.md)
- [开发集门控校准](reports/stage5_v2_2_gate_calibration.md)

校园回归集上 Dense 和 Hybrid 均达到 74/89 总档位一致率，与阶段 4 Sparse 参照持平。COLD 上 Dense 含待审召回 9/40，是本轮三路最高，仍低于历史 RAG Off 的 11/40。本轮作为可选机制发布。

校园 UGC 多模态审核模拟系统。用轻量预筛、上下文深审和确定性策略生成可追溯的模拟处置与复核建议。

```mermaid
flowchart LR
    A[文本 对话 图片OCR] --> B[L0 归一化与确定性信号]
    B --> C[L1 PA 风险预筛]
    C --> D[L2 PRA 四域深审与Top-3判例]
    B --> E[L3 确定性策略]
    C --> E
    D --> E
    E --> F[模拟等级或待审]
```

## 快速开始

在项目根目录运行以下命令。Streamlit 默认使用脱敏回放包，无需凭证。在线体验仅在明确点击「发送审核」后调用当前配置的端点。

```bash
python -m pip install -r requirements-demo.txt
python -m streamlit run app/web/streamlit_app.py --browser.gatherUsageStats=false
python -m pytest -v
```

- **流水线透视**展示真实历史 Trace、实际检索判例 ID、冻结配置和模拟处置。发布包有 10 条脱敏案例，回放产生 0 新增模型请求、¥0 新增 API 费用。
- **评测与治理**展示开发集演进、校园回归与 COLD 对照、阈值和放量闸门。

## 实验结果

### Development 136 条

| 指标 | V0 Baseline | V1 Cascade | V2.0 RAG | V2.1 Tuned |
| --- | ---: | ---: | ---: | ---: |
| 自动限制召回 | 43/48 | 41/48 | 41/48 | 42/48 |
| 含待审安全召回 | 43/48 | 41/48 | 41/48 | 43/48 |
| 模拟处置档位完全一致 | 107/129 | 107/129 | 118/129 | 117/129 |
| 未决放行 | 7/7 | 6/7 | 6/7 | 7/7 |
| 四域 Macro-F1 | 0.923 | 0.858 | 0.899 | 0.928 |

校园合成参考代理指标。开发集参与调参。新版 L2 小批次漏放 4→3，但档位一致率持平、分域 Macro-F1 从 0.638 降至 0.580，最终保留旧 L2。见 [迭代报告](reports/stage3_dev_iteration_v1_to_v2.md)。

### 校园代理回归集 96 条

| 指标 | V0 Baseline | V2.1 RAG off（共享 L1） | V2.1 RAG |
| --- | ---: | ---: | ---: |
| 自动限制召回 | 32/39 | 35/39 | 36/39 |
| 含待审安全召回 | 32/39 | 36/39 | 36/39 |
| 严格误伤 | 0/50 | 0/50 | 0/50 |
| 模拟处置档位完全一致 | 70/89 | 71/89 | 74/89 |

V2 未参与调参的冻结校园代理回归集（历史触达已披露）。74 个 ID 沿用 V0/V1 历史运行，阶段 1 曾做图文与查重审计。指标使用合成参考。见 [校园对照](reports/stage4_heldout_proxy_ablation.md) 和 [独立性核验](reports/stage4_independence_audit.md)。

### COLD 120 条

| 指标 | V0 Baseline | V2.1 RAG off（共享 L1） | V2.1 RAG |
| --- | ---: | ---: | ---: |
| 自动限制召回 | 2/40 | 10/40 | 4/40 |
| 含待审安全召回 | 2/40 | 11/40 | 5/40 |
| 严格误伤 | 1/80 | 1/80 | 0/80 |
| 四域 F1 / 档位一致率 | N/A | N/A | N/A |

真实开源 COLD 零暴露盲测集（以历史证据和指纹核验范围为限）。参考采用攻击或冒犯二分类。见 [COLD 对照](reports/stage4_heldout_wild_ablation.md)。

## 工程与策略

- 动态组装当前版规、候选域规则和 Top-3 判例。共享 L1 后，校园档位一致从 71/89 到 74/89，含待审召回同为 36/39。
- L0 保护性语境抑制应急直拦并交深审。缺图导致的 OCR 技术失败会阻止安全短路，无法安全放行时转审。
- JSON 结构错误最多修复一次，截断在正文解析前识别；每次请求独立记账。
- 固定实际 L1 做 RAG 对照，用单变量试验选择阈值和 Prompt；记录 L2 候选回滚。
- 预注册 10 项硬门槛。离线放量结论 **Conditional-Go**，校园未决错放 **7/7**，假设流量加权 P95 达 **3.78–3.96 秒**。仅具备带灰区限制进入线上影子验证的资格。参见 [放量评审](reports/stage4_shadow_launch_readiness.md)。

## 能力边界

- 开发集剩余 5 条明确风险漏放都带图，均经深审判为正常。平铺 OCR 无法完整表达截图版式和归属。具体成因仍待逐图核验，可在下一代验证按需路由至轻量 VLM。
- 校园未决错放需要独立的拒答校准与复核验收。
- 共享 L1 的 COLD 对照中 RAG 召回从 11/40 降至 5/40，同时严格误伤从 1/80 降至 0/80。后续可验证判例相似度或域外门控。

## 目录与离线复现

`app/pipeline/` 审核链路，`app/web/` 演示与脱敏回放，`eval/` 评测，`data/benchmark/` 数据，`policies/` 策略，`reports/` 已归档事实，`tests/` 离线回归。深挖见 [策略与工程白皮书](docs/policy_and_strategy.md)。

完整历史 `runs/` 存于服务器，并由 Git 忽略。具备对应产物后，可用以下命令离线重建报告：

```bash
python -m eval.compare_runs runs/heldout_proxy_baseline runs/heldout_proxy_cascade_rag_off runs/heldout_proxy_cascade_rag --split heldout_proxy --allow-heldout --columns "V0 Baseline" "V2.1 Cascade (RAG off, shared L1)" "V2.1 Cascade RAG" --report reports/reproduced_proxy.md
python -m eval.compare_runs runs/heldout_wild_baseline runs/heldout_wild_cascade_rag_off runs/heldout_wild_cascade_rag --split heldout_wild --allow-heldout --columns "V0 Baseline" "V2.1 Cascade (RAG off, shared L1)" "V2.1 Cascade RAG" --report reports/reproduced_wild.md
python -m eval.shadow_rollout runs/heldout_proxy_baseline runs/heldout_proxy_cascade_rag runs/heldout_wild_baseline runs/heldout_wild_cascade_rag --allow-heldout --report reports/reproduced_shadow.md
```

历史执行记录：阶段 4 在 `freeze-v2.1-before-heldout` 使用 `DEEPSEEK_THINKING_PROFILE=A`、并发 6 和 `eval.runner --allow-heldout` 一次性运行。发布验收通过历史产物和 Mock 复现。
