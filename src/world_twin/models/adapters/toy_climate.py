from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from world_twin.models.adapters.base import ForcingField


@dataclass(frozen=True)
class ToyClimateAdapter:
    lat_count: int
    lon_count: int
    warming_per_century_c: float = 2.0
    band: str = "mid"

    def available_fields(self) -> list[str]:
        return ["temp_c", "precip_mm"]

    def load_field(self, field: str, *, year: int, month: int) -> ForcingField:
        seasonal = math.sin(2.0 * math.pi * (month - 1) / 12.0)
        years_from_2000 = year - 2000
        warming = (years_from_2000 / 100.0) * self.warming_per_century_c
        band = self.band.lower()
        if band == "low":
            warming *= 0.6
        elif band == "high":
            warming *= 1.4

        lats = np.linspace(-90.0, 90.0, self.lat_count, dtype=np.float64)
        lons = np.linspace(-180.0, 180.0, self.lon_count, dtype=np.float64)
        lat2d, lon2d = np.meshgrid(lats, lons, indexing="ij")

        if field == "temp_c":
            data = 30.0 - 0.5 * np.abs(lat2d) + 8.0 * seasonal + warming
        elif field == "precip_mm":
            data = 50.0 + 20.0 * np.cos(np.deg2rad(lon2d)) + 10.0 * seasonal
        else:
            raise KeyError(f"Unsupported toy climate field: {field}")

        return ForcingField(
            name=field,
            data=data.astype(np.float32),
            attrs={"units": "synthetic", "year": year, "month": month, "band": self.band},
        )

