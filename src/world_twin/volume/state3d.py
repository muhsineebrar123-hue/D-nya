from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import xarray as xr

from world_twin.volume.grid3d import Grid3D


@dataclass
class State3D:
    """Container for minimal 4D state with (t, z, y, x) layout."""

    grid: Grid3D
    t: np.ndarray
    fields: dict[str, np.ndarray] = field(default_factory=dict)
    attrs: dict[str, Any] = field(default_factory=dict)

    def validate(self) -> None:
        if self.t.ndim != 1:
            raise ValueError(f"t must be 1D, got shape={self.t.shape}")

        nt = int(self.t.shape[0])
        nz, ny, nx = self.grid.shape_zyx
        expected_4d = (nt, nz, ny, nx)
        expected_3d = (nz, ny, nx)

        for name, arr in self.fields.items():
            if arr.ndim == 4 and arr.shape != expected_4d:
                raise ValueError(f"Field '{name}' expected shape {expected_4d}, got {arr.shape}")
            if arr.ndim == 3 and arr.shape != expected_3d:
                raise ValueError(f"Field '{name}' expected shape {expected_3d}, got {arr.shape}")
            if arr.ndim not in {3, 4}:
                raise ValueError(f"Field '{name}' must be 3D or 4D, got ndim={arr.ndim}")

    def to_xarray(self) -> xr.Dataset:
        self.validate()
        coords = self.grid.coords()
        nt = int(self.t.shape[0])
        nz, ny, nx = self.grid.shape_zyx

        data_vars: dict[str, xr.DataArray] = {}
        for name, arr in self.fields.items():
            arr4 = np.broadcast_to(arr, (nt, nz, ny, nx)).copy() if arr.ndim == 3 else arr
            data_vars[name] = xr.DataArray(arr4, dims=("t", "z", "y", "x"))

        ds = xr.Dataset(
            data_vars=data_vars,
            coords={"t": self.t, "z": coords["z"], "y": coords["y"], "x": coords["x"]},
            attrs={**self.attrs},
        )
        ds.attrs["grid"] = self.grid.to_dict()
        return ds

    @staticmethod
    def from_xarray(ds: xr.Dataset) -> "State3D":
        if "grid" not in ds.attrs:
            raise ValueError("Dataset attrs missing 'grid' metadata.")

        grid = Grid3D.from_dict(dict(ds.attrs["grid"]))
        fields: dict[str, np.ndarray] = {}
        for name, da in ds.data_vars.items():
            fields[name] = da.transpose("t", "z", "y", "x").values

        return State3D(
            grid=grid,
            t=ds["t"].values,
            fields=fields,
            attrs=dict(ds.attrs),
        )
