from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from world_twin.models.adapters._xarray import require_xarray
from world_twin.models.adapters.base import ForcingField, ModelAdapter


@dataclass(frozen=True)
class CESMConfig:
    history_nc: Path


class CESMAdapter(ModelAdapter):
    name = "cesm"

    def __init__(self, cfg: CESMConfig):
        self.cfg = cfg

    def available_fields(self) -> list[str]:
        return ["TREFHT", "PRECT", "PSL", "FSNT", "FLNT"]

    def load_field(self, field: str) -> ForcingField:
        xr = require_xarray()
        ds = xr.open_dataset(self.cfg.history_nc)
        if field not in ds:
            raise KeyError(f"{field} not found in CESM output: {self.cfg.history_nc}")
        data = ds[field]
        return ForcingField(name=field, data=data, attrs=dict(data.attrs))

