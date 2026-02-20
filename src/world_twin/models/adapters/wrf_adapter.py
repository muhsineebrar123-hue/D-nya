from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from world_twin.models.adapters._xarray import require_xarray
from world_twin.models.adapters.base import ForcingField, ModelAdapter


@dataclass(frozen=True)
class WRFConfig:
    wrfout_path: Path


class WRFAdapter(ModelAdapter):
    name = "wrf"

    def __init__(self, cfg: WRFConfig):
        self.cfg = cfg

    def available_fields(self) -> list[str]:
        return ["T2", "RAINNC", "U10", "V10", "PSFC"]

    def load_field(self, field: str) -> ForcingField:
        xr = require_xarray()
        ds = xr.open_dataset(self.cfg.wrfout_path)
        if field not in ds:
            raise KeyError(f"{field} not found in WRF output: {self.cfg.wrfout_path}")
        data = ds[field]
        return ForcingField(name=field, data=data, attrs=dict(data.attrs))

