from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class CellState(BaseModel):
    cell_id: str
    temperature_c: float = Field(..., description="Mean near-surface temperature")
    precipitation_mm: float = Field(..., description="Annualized precipitation")
    habitat_suitability: float = Field(ge=0.0, le=1.0)
    biodiversity_index: float = Field(ge=0.0, le=1.0)
    human_pressure: float = Field(ge=0.0, le=1.0)
    uncertainty: float = Field(ge=0.0, le=1.0)


class Intervention(BaseModel):
    type: Literal[
        "introduce_species",
        "climate_shock",
        "coastal_salinity",
        "migration_push",
        "quarantine",
        "restoration",
        "corridor_open",
        "corridor_close",
        "bio_control",
    ]
    intensity: float = Field(ge=0.0, le=1.0)
    start_step: int = Field(default=0, ge=0)
    duration_steps: int = Field(default=1, ge=1)
    side_effect_factor: float = Field(default=0.25, ge=0.0, le=1.0)
    cost_factor: float = Field(default=1.0, ge=0.0, le=10.0)


class ScenarioRequest(BaseModel):
    scenario_id: str
    seed: int = 42
    steps: int = Field(default=12, ge=1, le=240)
    interventions: list[Intervention] = Field(default_factory=list)
    feature_run_id: str | None = Field(
        default=None,
        description="Optional run_id under data/processed/<run_id>/features.json for deterministic initialization.",
    )
    feature_file: str | None = Field(
        default=None,
        description="Optional explicit path to processed features.json. Overrides feature_run_id when set.",
    )
    meta: dict[str, Any] = Field(
        default_factory=dict,
        description="Optional scenario metadata (e.g. climate band or research pack tags).",
    )


class ScenarioResult(BaseModel):
    scenario_id: str
    mean_habitat: float
    mean_biodiversity: float
    mean_human_pressure: float
    mean_uncertainty: float
    total_intervention_cost: float
    applied_interventions: int
    causal_trace: list[str]
    semantic_id: str | None = Field(
        default=None,
        description="Deterministic logical run identity for same scenario+seed+inputs.",
    )
    run_id: str | None = Field(
        default=None,
        description="Code-aware run identity used for artifact directory naming.",
    )
    manifest_file: str | None = Field(
        default=None,
        description="Path to persisted simulation manifest for this run.",
    )
    artifact_root: str | None = Field(
        default=None,
        description="Root directory containing run artifacts.",
    )


class TimelinePoint(BaseModel):
    step: int
    mean_habitat: float
    mean_biodiversity: float
    mean_human_pressure: float
    mean_uncertainty: float
    cumulative_intervention_cost: float


class ScenarioTimelineResult(BaseModel):
    scenario_id: str
    points: list[TimelinePoint]
    final: ScenarioResult


class CounterfactualRequest(BaseModel):
    base: ScenarioRequest
    variants: int = Field(default=50, ge=2, le=5000)


class CounterfactualResult(BaseModel):
    base_scenario_id: str
    variants: int
    mean_habitat: float
    p10_habitat: float
    p90_habitat: float
    mean_biodiversity: float
    p10_biodiversity: float
    p90_biodiversity: float
    notes: list[str]


class CompareRequest(BaseModel):
    baseline: ScenarioRequest
    candidate: ScenarioRequest
    habitat_weight: float = Field(default=0.35, ge=0.0, le=1.0)
    biodiversity_weight: float = Field(default=0.35, ge=0.0, le=1.0)
    human_pressure_weight: float = Field(default=0.2, ge=0.0, le=1.0)
    uncertainty_weight: float = Field(default=0.1, ge=0.0, le=1.0)
    cost_weight: float = Field(default=0.0, ge=0.0, le=1.0)


class CompareResult(BaseModel):
    baseline: ScenarioResult
    candidate: ScenarioResult
    delta_habitat: float
    delta_biodiversity: float
    delta_human_pressure: float
    delta_uncertainty: float
    baseline_intervention_cost: float
    candidate_intervention_cost: float
    delta_intervention_cost: float
    baseline_score: float
    candidate_score: float
    score_delta: float
    weights_used: dict[str, float]
    recommendation: str


class DataGapRecommendation(BaseModel):
    focus_layer: str
    rationale: str
    suggested_action: str


class DataGapResult(BaseModel):
    scenario_id: str
    uncertainty_score: float
    recommendations: list[DataGapRecommendation]


class IngestRequest(BaseModel):
    sources: list[Literal["gbif", "worldcover", "era5"]] = Field(default_factory=lambda: ["gbif", "worldcover"])
    bbox: list[float] | None = Field(
        default=None,
        description="min_lon,min_lat,max_lon,max_lat",
        min_length=4,
        max_length=4,
    )
    start_date: str | None = Field(default=None, description="YYYY-MM-DD")
    end_date: str | None = Field(default=None, description="YYYY-MM-DD")
    limit: int = Field(default=100, ge=1, le=1000)


class IngestItemResult(BaseModel):
    source: str
    status: Literal["ok", "skipped", "error"]
    records: int
    cache_file: str | None = None
    message: str


class IngestResponse(BaseModel):
    run_id: str
    output_dir: str
    items: list[IngestItemResult]


class TwinRunInputs(BaseModel):
    era5_path: str = Field(..., description="Path to ERA5 netCDF input file.")


class TwinRunOutputs(BaseModel):
    outputs_root: str = Field(default="outputs", description="Root directory for run artifacts.")


class TwinRunRequest(BaseModel):
    scenario_path: str = Field(..., description="Path to scenario JSON file.")
    seed: int = Field(default=42, description="Random seed for deterministic simulation run.")
    overrides_patch: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Optional RFC6902-style JSON patch operations applied to scenario payload.",
    )
    inputs: TwinRunInputs
    outputs: TwinRunOutputs = Field(default_factory=TwinRunOutputs)


class TwinRunResponse(BaseModel):
    run_id: str
    semantic_id: str
    artifact_root: str
    manifest_path: str
    features_path: str
    qa_path: str
    checksums_path: str
