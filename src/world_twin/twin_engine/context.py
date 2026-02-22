from __future__ import annotations

from dataclasses import dataclass

from world_twin.artifacts.ids import RunIds
from world_twin.artifacts.store import ArtifactPaths


@dataclass(frozen=True)
class CycleContext:
    ids: RunIds
    paths: ArtifactPaths
    ny: int
    nx: int
    crs: str = "EPSG:4326"

