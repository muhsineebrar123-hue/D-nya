from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np


@dataclass(frozen=True)
class Grid3D:
    """Minimal deterministic 3D grid definition with (z, y, x) ordering."""

    origin_xyz: tuple[float, float, float]
    spacing_xyz: tuple[float, float, float]
    shape_zyx: tuple[int, int, int]
    crs: str | None = None

    def coords(self) -> dict[str, np.ndarray]:
        x0, y0, z0 = self.origin_xyz
        dx, dy, dz = self.spacing_xyz
        nz, ny, nx = self.shape_zyx
        x = x0 + (np.arange(nx, dtype=np.float64) + 0.5) * dx
        y = y0 + (np.arange(ny, dtype=np.float64) + 0.5) * dy
        z = z0 + (np.arange(nz, dtype=np.float64) + 0.5) * dz
        return {"x": x, "y": y, "z": z}

    def to_dict(self) -> dict[str, Any]:
        return {
            "origin_xyz": list(self.origin_xyz),
            "spacing_xyz": list(self.spacing_xyz),
            "shape_zyx": list(self.shape_zyx),
            "crs": self.crs,
        }

    @staticmethod
    def from_dict(payload: dict[str, Any]) -> "Grid3D":
        return Grid3D(
            origin_xyz=tuple(payload["origin_xyz"]),
            spacing_xyz=tuple(payload["spacing_xyz"]),
            shape_zyx=tuple(payload["shape_zyx"]),
            crs=payload.get("crs"),
        )
