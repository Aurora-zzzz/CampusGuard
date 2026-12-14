from enum import StrEnum
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, computed_field


class RiskDomain(StrEnum):
    BULLYING = "bullying_abuse"
    PRIVACY = "privacy_exposure"
    SCAM = "scam_illegal_ad"
    HARASSMENT = "vulgar_harassment"


class Disposition(StrEnum):
    L1 = "L1"
    L2 = "L2"
    L3 = "L3"
    L4 = "L4"


ViolationStatus = Literal["violation", "not_violation", "undetermined"]


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")
    author_role: str = Field(validation_alias=AliasChoices("author_role", "role"))
    text: str
    author_id: str | None = None


class CaseInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_id: str
    text: str | None
    messages: list[Message]
    image_paths: list[str]
    board_id: str
    is_appeal: bool


class L0Result(BaseModel):
    normalized_text: str
    ocr_texts: list[str]
    privacy_signals: list[str]
    emergency_hit: str | None = None
    emergency_suppressed_by_protective_cue: bool = False
    latency_ms: float
    media_status: Literal["no_media", "ok", "ocr_failed"]


class Stage1TriageResult(BaseModel):
    model_config = ConfigDict(extra="ignore")
    is_likely_safe: bool
    risk_score: float = Field(ge=0, le=1)
    candidate_domains: list[RiskDomain]
    brief_cue: str
    short_circuited: bool = False
    parse_repaired: bool = False
    error: str | None = None


class Stage2JudgeResult(BaseModel):
    model_config = ConfigDict(extra="ignore")
    reasoning: str
    violation_status: ViolationStatus
    risk_domains: list[RiskDomain]
    severity: Literal["none", "low", "medium", "high"]
    confidence: float = Field(ge=0, le=1)
    attribution: Literal["current_author", "quoted_or_report", "unclear"]
    evasion_signals: list[str]
    key_snippets: list[str]
    missing_critical_info: list[str]
    retrieved_precedent_ids: list[str] = Field(default_factory=list)
    retrieval_error: str | None = None
    retrieval_mode: str | None = None
    retrieval_gate_enabled: bool | None = None
    retrieved_precedent_scores: list[dict] = Field(default_factory=list)
    parse_repaired: bool = False
    error: str | None = None


class BaselineSingleResult(BaseModel):
    model_config = ConfigDict(extra="ignore")
    violation_status: ViolationStatus
    risk_domains: list[RiskDomain]
    disposition: Disposition | Literal["deferred"] | None
    reasoning: str
    parse_repaired: bool = False
    error: str | None = None


class PolicyDecision(BaseModel):
    disposition: Disposition | None
    decision_status: Literal["decided", "provisional", "deferred"]
    is_temporary: bool = False
    review_required: bool = False
    review_reason: str | None = None
    matched_policy_rule: str
    risk_domains: list[RiskDomain] = Field(default_factory=list)


class NodeCost(BaseModel):
    node: str
    attempt: int
    latency_ms: float
    input_tokens: int = 0
    output_tokens: int = 0
    cost_cny: float = 0
    finish_reason: str | None = None
    reasoning_tokens: int = 0


class PipelineTrace(BaseModel):
    case_id: str
    is_appeal: bool
    mode: Literal["baseline", "cascade", "cascade_rag"]
    l0: L0Result
    stage1: Stage1TriageResult | None = None
    stage1_error: str | None = None
    stage2: Stage2JudgeResult | None = None
    stage2_error: str | None = None
    baseline: BaselineSingleResult | None = None
    baseline_error: str | None = None
    decision: PolicyDecision
    costs: list[NodeCost]
    llm_request_count: int
    elapsed_ms: float
    retrieval_error: str | None = None
    retrieval_gate_applied: bool = False
    retrieved_ids: list[str] = Field(default_factory=list)
    embedding_costs: list[NodeCost] = Field(default_factory=list)
    embedding_cache_hits: int = 0
    embedding_model_calls: int = 0

    @computed_field
    @property
    def total_latency_ms(self) -> float:
        return self.elapsed_ms

    @computed_field
    @property
    def total_tokens(self) -> int:
        return sum(cost.input_tokens + cost.output_tokens for cost in self.costs)

    @computed_field
    @property
    def total_cost_cny(self) -> float:
        return sum(cost.cost_cny for cost in self.costs)
