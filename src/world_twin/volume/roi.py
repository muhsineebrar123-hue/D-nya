from __future__ import annotations

import numpy as np

from world_twin.models.roi import RoiBBox
from world_twin.volume.grid3d import Grid3D
from world_twin.volume.state3d import State3D


def _slice_for_coord(coord: np.ndarray, a: float, b: float) -> slice:
    if coord.size < 2:
        return slice(a, b)
    ascending = bool(coord[0] <= coord[-1])
    lo, hi = (a, b) if a <= b else (b, a)
    return slice(lo, hi) if ascending else slice(hi, lo)


def _grid_from_selection(old_grid: Grid3D, *, x: np.ndarray, y: np.ndarray, z: np.ndarray) -> Grid3D:
    dx, dy, dz = old_grid.spacing_xyz
    x0 = float(x[0] - (0.5 * dx))
    y0 = float(y[0] - (0.5 * dy))
    z0 = float(z[0] - (0.5 * dz))
    nz = int(z.size)
    ny = int(y.size)
    nx = int(x.size)
    return Grid3D(
        origin_xyz=(x0, y0, z0),
        spacing_xyz=(dx, dy, dz),
        shape_zyx=(nz, ny, nx),
        crs=old_grid.crs,
    )


def apply_bbox_roi(state: State3D, roi: RoiBBox) -> State3D:
    ds = state.to_xarray()
    min_lon, min_lat, max_lon, max_lat = roi.bounds
    ds2 = ds.sel(
        x=_slice_for_coord(np.asarray(ds["x"].values), min_lon, max_lon),
        y=_slice_for_coord(np.asarray(ds["y"].values), min_lat, max_lat),
    )

    if roi.z_bounds is not None:
        ds2 = ds2.sel(
            z=_slice_for_coord(
                np.asarray(ds2["z"].values),
                float(roi.z_bounds[0]),
                float(roi.z_bounds[1]),
            )
        )
    if roi.t_bounds is not None:
        ds2 = ds2.sel(
            t=_slice_for_coord(
                np.asarray(ds2["t"].values),
                float(roi.t_bounds[0]),
                float(roi.t_bounds[1]),
            )
        )

    if int(ds2.sizes.get("x", 0)) == 0 or int(ds2.sizes.get("y", 0)) == 0:
        raise ValueError("ROI selection produced empty x/y dimensions.")
    if int(ds2.sizes.get("z", 0)) == 0:
        raise ValueError("ROI selection produced empty z dimension.")
    if int(ds2.sizes.get("t", 0)) == 0:
        raise ValueError("ROI selection produced empty t dimension.")

    new_grid = _grid_from_selection(
        state.grid,
        x=np.asarray(ds2["x"].values),
        y=np.asarray(ds2["y"].values),
        z=np.asarray(ds2["z"].values),
    )
    ds2.attrs = dict(ds2.attrs)
    ds2.attrs["grid"] = new_grid.to_dict()
    ds2.attrs["roi"] = roi.model_dump(mode="json")
    return State3D.from_xarray(ds2)
