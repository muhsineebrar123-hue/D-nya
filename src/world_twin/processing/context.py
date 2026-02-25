from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Literal

from world_twin.models.roi import ROI
from world_twin.twin_engine.engine import TwinEngine


@dataclass(slots=True)
class ProcessingContext:
    job_id: str
    params: dict[str, Any]
    roi: ROI | None
    compute_profile: Literal["fast", "balanced", "heavy"]
    outputs_root: str
    twin_engine: TwinEngine
    log: Callable[[str], None]
    set_progress: Callable[[float, str], None]
