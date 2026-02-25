from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field
from world_twin.models.roi import ROI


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


class AdaptiveRiskRequest(BaseModel):
    scenario: ScenarioRequest
    region_id: str | None = Field(
        default=None,
        description="Optional region identifier for contextual reporting.",
    )
    candidate_species: str | None = Field(
        default=None,
        description="Optional species label for introduction impact analysis.",
    )
    introduction_intensity: float = Field(default=0.35, ge=0.0, le=1.0)
    migration_push_intensity: float = Field(default=0.45, ge=0.0, le=1.0)
    sea_level_rise_m: float = Field(default=0.5, ge=0.0, le=10.0)


class SpeciesIntroductionImpact(BaseModel):
    region_id: str
    candidate_species: str
    net_ecological_score_delta: float
    delta_habitat: float
    delta_biodiversity: float
    delta_human_pressure: float
    delta_uncertainty: float
    risk_level: Literal["low", "moderate", "high"]
    recommendation: str


class SpeciesEmergenceSignal(BaseModel):
    region_id: str
    emergence_score: float = Field(ge=0.0, le=1.0)
    class_label: Literal["unlikely", "watch", "probable"]
    rationale: str


class MigrationImpactSummary(BaseModel):
    region_id: str
    migration_pressure_score: float = Field(ge=0.0, le=1.0)
    displaced_population_index: float = Field(ge=0.0, le=1.0)
    receiving_region_stress_index: float = Field(ge=0.0, le=1.0)
    risk_level: Literal["low", "moderate", "high"]
    rationale: str


class AdaptiveRiskResult(BaseModel):
    scenario_id: str
    species_introduction: SpeciesIntroductionImpact
    species_emergence: SpeciesEmergenceSignal
    migration_impact: MigrationImpactSummary
    notes: list[str]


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


class TwinRunVolume(BaseModel):
    nz: int = Field(default=8, ge=1, le=128, description="Vertical layer count for volume3d runs.")
    steps: int | None = Field(default=None, ge=1, le=2000, description="Optional override for volume timesteps.")
    zarr_version: Literal[2, 3] = Field(default=3, description="Target Zarr format version.")
    chunk_t: int = Field(default=1, ge=1, le=256)
    chunk_z: int = Field(default=8, ge=1, le=256)
    chunk_y: int = Field(default=18, ge=1, le=4096)
    chunk_x: int = Field(default=36, ge=1, le=4096)
    append_supported: bool = Field(default=True, description="Whether writer should use append-by-time flow.")


class TwinRunRequest(BaseModel):
    scenario_path: str = Field(..., description="Path to scenario JSON file.")
    seed: int = Field(default=42, description="Random seed for deterministic simulation run.")
    overrides_patch: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Optional RFC6902-style JSON patch operations applied to scenario payload.",
    )
    mode: Literal["default", "classic", "volume3d"] = Field(default="default", description="Twin run execution mode.")
    roi: ROI | None = Field(default=None, description="Optional ROI selector for volume runs.")
    volume: TwinRunVolume = Field(default_factory=TwinRunVolume)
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
    volume_store_path: str | None = None
    volume_index_path: str | None = None
    roi_applied: bool = False
    roi: dict[str, Any] | None = None


class VolumeFieldResponse(BaseModel):
    run_id: str
    field: str
    t_index: int
    z_index: int
    shape: dict[str, int]
    y_coords: list[float]
    x_coords: list[float]
    values: list[list[float]]


class VolumeProfileResponse(BaseModel):
    run_id: str
    field: str
    t_index: int
    y_index: int
    x_index: int
    z_coords: list[float]
    values: list[float]


class VolumeCubeResponse(BaseModel):
    run_id: str
    field: str
    slices: dict[str, list[int]]
    shape: dict[str, int]
    t_coords: list[float]
    z_coords: list[float]
    y_coords: list[float]
    x_coords: list[float]
    values: list[list[list[list[float]]]]
