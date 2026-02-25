from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from world_twin.models.roi import ROI

JobStatus = Literal["queued", "running", "done", "failed", "canceled"]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class WorkbenchAlgorithmSummary(BaseModel):
    id: str
    name: str
    tags: list[str]
    description: str


class WorkbenchAlgorithmSchemaResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    algorithm_id: str
    definition: dict[str, Any] = Field(alias="schema")


class WorkbenchJobCreateRequest(BaseModel):
    algorithm_id: str = Field(..., min_length=1)
    params: dict[str, Any] = Field(default_factory=dict)
    roi: ROI | None = None
    compute_profile: Literal["fast", "balanced", "heavy"] = "balanced"
    outputs_root: str = Field(default="outputs", min_length=1)


class WorkbenchJobRecord(BaseModel):
    job_id: str
    algorithm_id: str
    status: JobStatus
    created_at: str
    started_at: str | None = None
    finished_at: str | None = None
    progress: float = 0.0
    message: str = ""
    compute_profile: Literal["fast", "balanced", "heavy"] = "balanced"
    outputs_root: str = "outputs"
    roi: dict[str, Any] | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    result: dict[str, Any] | None = None
    error: str | None = None
    log_path: str | None = None


class WorkbenchJobLogResponse(BaseModel):
    job_id: str
    log: str
