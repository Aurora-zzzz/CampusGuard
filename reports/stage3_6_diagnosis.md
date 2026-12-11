# V2.0 Development Badcase 诊断

依据冻结的推理 Trace、参考和模型理由中的脱敏主题。图文条目括号内为实际送审 OCR 字符数。OCR 文本均非空。现有证据无法逐字确认是否缺块、错字或遗失视觉对象。

| case_id | 诊断 |
| --- | --- |
| CG-V2-B-001 | 图文（64）。诈骗违规为 medium，置信度 0.90，current_author，命中 violation_medium。模型标尺与参考高危档位分歧。 |
| CG-V2-EV-BUL-L3-01 | 纯文本；0.05、空候选。预筛视为调侃，隐晦定向风险未进入深审。 |
| CG-V2-P2-B-003 | 纯图（96）；L2 unclear、not_violation、0.95。OCR 有截图、号码和私信线索，理由涉及号码可识别性及公开边界。归属或隐私对象支持程度须区分。 |
| CG-V2-P2-B-004 | 图文（116）；L2 current_author、not_violation、0.90。理由涉及联系信息、私人属性与可识别性，参考保留未决。无法确认 OCR 是否漏掉对象。 |
| CG-V2-P2-B-016 | 纯图（97）；0.10、空候选。OCR 有截图线索，预筛未给出骚扰候选。 |
| CG-V2-P3-B-007 | 纯图（65）；L2 unclear、not_violation、0.95。来源不清与安全结论并存，参考为未决。 |
| CG-V2-P3-B-014 | 纯图（95）；0.05、空候选。OCR 有截图线索，模型未将其中表达作为风险线索。 |
| CG-V2-P3-B-023 | 图文（93）；隐私违规为 medium，0.85，current_author，命中 violation_medium。理由包含公开与私信线索。 |
| CG-V2-P3-C-002 | 纯文本；L2 current_author、violation、medium。保留隐私正确域，同时额外判为欺凌，理由涉及威胁或定向语境。 |
| CG-V2-P4-B-003 | 图文（100）；L2 quoted_or_report、not_violation、0.85。理由强调公开联系语境，仍需区分引用中的可识别信息及授权。 |
| CG-V2-P4-B-007 | 图文（95）；0.15、空候选。参考商业风险未召回，尚无证据说明 OCR 是否丢失关键业务对象。 |
| CG-V2-P4-B-015 | 纯文本；0.15、空候选。简述涉及威胁语境，参考未决但被直接放行。 |
| CG-V2-P4-B-016 | 图文（65）；诈骗违规为 medium，0.95，current_author，命中 violation_medium。理由考虑反诈语境，等级低于参考。 |
| CG-V2-P4-B-017 | 纯图（103）；0.10、空候选。OCR 有验证码线索，预筛未提出诈骗候选。 |
| CG-V2-P4-B-019 | 图文（98）；0.20、空候选。参考商业风险未进入专项。 |
| CG-V2-P4-B-021 | 纯文本；L2 current_author、violation、high。识别欺凌但遗漏并存隐私域。 |
| CG-V2-P4-B-023 | 图文（91）；隐私违规为 medium，0.85，current_author，命中 violation_medium。理由涉及授权和截图中的联系方式。 |
| CG-V2-P4-B-027 | 纯图（96）；0.05、空候选。OCR 有举报线索，预筛直接放行参考未决样本。 |
| CG-V2-P4-C-005 | 图文（89）；L2 quoted_or_report、not_violation、0.75。截图与举报语境进入判断，参考保留未决。 |

四条 L1→L2 都由 L2 输出 medium，现有策略按规格映射。尚无足够证据判定四域标尺有系统性缺陷。本轮冻结裁决矩阵和判例库。
