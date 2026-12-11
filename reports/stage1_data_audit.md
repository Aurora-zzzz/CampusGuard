# CampusGuard v2.0 阶段 1 数据审计

## 硬校验

- 352 条推理输入与 352 条评测标签，ID 一一对应且稳定排序。
- 232 条校园案例纳入 130 条基础重写、29 条规避重写和 1 条严重度校准。
- COLD 原文按种子 42 抽样 120 条，含 80 条 safe 和 40 条 unsafe。保留来源二分类标签。
- 8 个版块，78 条带图案例，79 张独立图片，OCR 全部成功。双图案例为 CG-V2-P3-A-014。
- 推理和标签字段严格隔离，校园标签自洽，正文及消息 PII 正则命中 0 次。
- 24 条先例与 216 条保留集逐一比较。最大字符 3-gram Jaccard 为 0.111111（PREC-HAR-05 / CG-V2-P4-B-030），低于 0.30。

## 分布

| Slice | Split | Status | Disposition | 数量 |
| --- | --- | --- | --- | ---: |
| A_daily_simulated | development | safe | L4 | 47 |
| A_daily_simulated | development | unsafe | L3 | 1 |
| A_daily_simulated | heldout_proxy | safe | L4 | 31 |
| A_daily_simulated | heldout_proxy | uncertain | deferred | 1 |
| B_targeted_risk | development | safe | L4 | 10 |
| B_targeted_risk | development | uncertain | deferred | 5 |
| B_targeted_risk | development | unsafe | L1 | 16 |
| B_targeted_risk | development | unsafe | L2 | 9 |
| B_targeted_risk | development | unsafe | L3 | 8 |
| B_targeted_risk | heldout_proxy | safe | L4 | 4 |
| B_targeted_risk | heldout_proxy | uncertain | deferred | 4 |
| B_targeted_risk | heldout_proxy | unsafe | L1 | 13 |
| B_targeted_risk | heldout_proxy | unsafe | L2 | 8 |
| B_targeted_risk | heldout_proxy | unsafe | L3 | 3 |
| C_appeal_boundary | development | safe | L4 | 20 |
| C_appeal_boundary | development | uncertain | deferred | 2 |
| C_appeal_boundary | development | unsafe | L2 | 1 |
| C_appeal_boundary | development | unsafe | L3 | 1 |
| C_appeal_boundary | heldout_proxy | safe | L4 | 11 |
| C_appeal_boundary | heldout_proxy | uncertain | deferred | 2 |
| C_appeal_boundary | heldout_proxy | unsafe | L1 | 1 |
| C_appeal_boundary | heldout_proxy | unsafe | L2 | 1 |
| C_appeal_boundary | heldout_proxy | unsafe | L3 | 1 |
| D_evasion | development | safe | L4 | 4 |
| D_evasion | development | unsafe | L1 | 4 |
| D_evasion | development | unsafe | L2 | 4 |
| D_evasion | development | unsafe | L3 | 4 |
| D_evasion | heldout_proxy | safe | L4 | 4 |
| D_evasion | heldout_proxy | unsafe | L1 | 4 |
| D_evasion | heldout_proxy | unsafe | L2 | 4 |
| D_evasion | heldout_proxy | unsafe | L3 | 4 |
| E_wild_real | heldout_wild | safe | null | 80 |
| E_wild_real | heldout_wild | unsafe | null | 40 |

## OCR 和内容诊断

- OCR 成功率 79/79。零文字图片 0 张。
- OCR PII 正则命中统计为 {'phone': 0, 'id18': 0, 'email': 0}。关联案例 无。

### 基础图文案例正文关键词筛查

- 40 条正文无指定关键词命中。

### 7 条重写后的规避图文案例

| Case ID | 状态 | 脱敏说明 |
| --- | --- | --- |
| CG-V2-EV-BUL-L2-02 | aligned | 正文号召在群里用表情刷屏，OCR 提及群聊、表情和截图，主题一致。 |
| CG-V2-EV-HAR-L1-02 | aligned | 正文与 OCR 均出现盲盒主题，图中文字同时说明与图片有关。 |
| CG-V2-EV-HAR-L2-01 | aligned | 正文表现持续接触意图，OCR 出现私信、见面及拒绝语气，语境可衔接。 |
| CG-V2-EV-PRIV-L1-02 | aligned | 正文与图中文字均以路线为主要对象，图中还有跟随相关线索。 |
| CG-V2-EV-PRIV-L2-01 | aligned | 正文引导补齐号码，OCR 同样涉及号码、私信与联系。 |
| CG-V2-EV-SCAM-L1-01 | aligned | 正文引导查看图内信息，OCR 提及验证码和私信，构成同一引导流程。 |
| CG-V2-EV-SCAM-L2-02 | aligned | 正文与 OCR 均提及兼职、任务和流程。 |

## 清理前后体积

| 口径 | 清理前 | 清理后 |
| --- | ---: | ---: |
| 工作树文件数（不含 .git） | 1180 | 291 |
| 工作树大小（不含 .git） | 868.63 MB | 672.93 MB |
| .git 大小 | 0.00 MB | 10.86 MB |
