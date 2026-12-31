"""Public wire JSON contracts shared by offline preview and hosted FSI-Skill-Core API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Region = Literal["SG", "HK", "US", "UK", "AU", "EU_CH", "GLOBAL"]
WeightTier = Literal["Critical", "High", "Moderate", "Low"]
TitleInflationFlag = Literal["aligned", "inflated", "under_titled", "insufficient_signal"]
Severity = Literal["Green", "Yellow", "Red"]
CoverageStatus = Literal[
    "VERIFIED",
    "GAP_MITIGABLE",
    "UNKNOWN_MUST_VERIFY",
    "UNCOVERED",
    "INSUFFICIENT_COHORT",
]


class RuleTrace(BaseModel):
    rule_id: str
    status: CoverageStatus
    severity: Severity
    evidence_spans: list[str] = Field(default_factory=list)
    source_basis: str
    action: str
    hm_clarification: str | None = None


class Attribution(BaseModel):
    source_id: str
    title: str
    license: str
    version: str
    url: str


class SkillMatch(BaseModel):
    skill_id: str
    name: str
    framework: str = ""
    level: int = Field(ge=1, le=6)
    confidence: float = Field(ge=0.0, le=1.0)
    matched_alias: str | None = None


class RoleMatch(BaseModel):
    role_id: str
    title: str
    region: Region
    framework: str
    overlap_pct: float = Field(ge=0.0, le=100.0)


class NormalizeResponse(BaseModel):
    matched_roles: list[RoleMatch]
    skills: list[SkillMatch]
    resolved_aliases: list[dict[str, str]]
    reg_exposure_tags: list[str]
    estimated_level: int = Field(default=3, ge=1, le=6)
    title_inflation_flag: TitleInflationFlag = "insufficient_signal"
    title_inflation_note: str = ""
    mpc_pitch_card: list[str] = Field(default_factory=list)
    applicable_licences: list[str] = Field(default_factory=list)
    optional_cn_ref_code: str | None = None
    attributions: list[Attribution]
    data_coverage_note: str = ""
    ruleset_version: str = ""
    db_sha256_prefix: str = ""
    rule_traces: list[RuleTrace] = Field(default_factory=list)
    uncovered_terms: list[str] = Field(default_factory=list)


class MissingSkill(BaseModel):
    skill_id: str
    name: str
    market_weight: float
    weight_tier: WeightTier = "Moderate"
    gap_levels: int
    trend: float


class ScreeningProbe(BaseModel):
    category: str
    question: str
    green_flag: str
    red_flag: str


class GenaiExposure(BaseModel):
    automation_risk_pct: float
    augmentation_pct: float
    source: str


class AdjacentRole(BaseModel):
    role_id: str
    title: str
    overlap_pct: float


class GapResponse(BaseModel):
    target_role: dict[str, str]
    transferability_score: float = Field(ge=0.0, le=100.0)
    missing_skills: list[MissingSkill]
    genai_exposure: GenaiExposure | None
    reg_control_gaps: list[str]
    calibration_questions: list[str]
    anti_bs_probes: list[ScreeningProbe] = Field(default_factory=list)
    crm_rediscovery_boolean: str = ""
    eeo_template_version: str = "preview-none"
    eeo_disposition_note: str = ""
    adjacent_inspiration: list[AdjacentRole]
    attributions: list[Attribution]
    data_coverage_note: str = ""
    ruleset_version: str = ""
    db_sha256_prefix: str = ""
    rule_traces: list[RuleTrace] = Field(default_factory=list)
    uncovered_terms: list[str] = Field(default_factory=list)


class UnicornAlert(BaseModel):
    is_unicorn: bool
    severity: Severity
    reason: str
    data_coverage_note: str = ""
    tradeoff_options: list[str] = Field(default_factory=list)


class SourcerHandoff(BaseModel):
    hidden_adjacent_titles: list[AdjacentRole]
    anti_personas: list[str]
    boolean_string: str


class EnhanceResponse(BaseModel):
    primary_role: RoleMatch | None
    inferred_level: int = Field(ge=1, le=6)
    explicit_skills: list[SkillMatch]
    inferred_skills: list[str]
    unicorn_alert: UnicornAlert | None = None
    compliance_lint_flags: list[str]
    applicable_licences: list[str]
    sourcer_handoff: SourcerHandoff
    attributions: list[Attribution]
    data_coverage_note: str = ""
    ruleset_version: str = ""
    db_sha256_prefix: str = ""
    rule_traces: list[RuleTrace] = Field(default_factory=list)
    uncovered_terms: list[str] = Field(default_factory=list)
