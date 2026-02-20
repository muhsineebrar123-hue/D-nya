from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from world_twin.models.adapters._xarray import require_xarray
from world_twin.models.adapters.base import ForcingField, ModelAdapter


@dataclass(frozen=True)
class MITgcmConfig:
    output_path: Path


class MITgcmAdapter(ModelAdapter):
    name = "mitgcm"

    def __init__(self, cfg: MITgcmConfig):
        self.cfg = cfg

    def available_fields(self) -> list[str]:
        return ["THETA", "SALT", "UVEL", "VVEL", "ETAN"]

    def load_field(self, field: str) -> ForcingField:
        xr = require_xarray()
        ds = xr.open_dataset(self.cfg.output_path)
        if field not in ds:
            raise KeyError(f"{field} not found in MITgcm output: {self.cfg.output_path}")
        data = ds[field]
        return ForcingField(name=field, data=data, attrs=dict(data.attrs))

