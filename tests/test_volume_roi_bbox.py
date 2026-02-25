from __future__ import annotations

import numpy as np
import pytest

from world_twin.models.roi import RoiBBox
from world_twin.volume import Grid3D, State3D
from world_twin.volume.roi import apply_bbox_roi


def _state_fixture() -> State3D:
    grid = Grid3D(
        origin_xyz=(-180.0, -90.0, 0.0),
        spacing_xyz=(1.0, 1.0, 1.0),
        shape_zyx=(3, 4, 5),
        crs="EPSG:4326",
    )
    t = np.array([0.0, 1.0], dtype=np.float64)
    nz, ny, nx = grid.shape_zyx
    tracer = np.zeros((t.size, nz, ny, nx), dtype=np.float32)
    temp = np.ones((t.size, nz, ny, nx), dtype=np.float32)
    return State3D(grid=grid, t=t, fields={"tracer": tracer, "temp": temp}, attrs={})


def test_apply_bbox_roi_crops_xy_and_preserves_metadata() -> None:
    state = _state_fixture()
    coords = state.grid.coords()
    roi = RoiBBox(
        bounds=(
            float(coords["x"][1] - 0.1),
            float(coords["y"][1] - 0.1),
            float(coords["x"][3] + 0.1),
            float(coords["y"][2] + 0.1),
        )
    )

    cropped = apply_bbox_roi(state, roi)
    ds = cropped.to_xarray()
    assert int(ds.sizes["x"]) == 3
    assert int(ds.sizes["y"]) == 2
    assert int(ds.sizes["z"]) == 3
    assert int(ds.sizes["t"]) == 2
    assert ds.attrs["roi"]["type"] == "bbox"


def test_apply_bbox_roi_supports_z_and_t_bounds() -> None:
    state = _state_fixture()
    coords = state.grid.coords()
    roi = RoiBBox(
        bounds=(
            float(coords["x"][0] - 0.1),
            float(coords["y"][0] - 0.1),
            float(coords["x"][4] + 0.1),
            float(coords["y"][3] + 0.1),
        ),
        z_bounds=(float(coords["z"][1] - 0.1), float(coords["z"][2] + 0.1)),
        t_bounds=(0.2, 1.2),
    )
    cropped = apply_bbox_roi(state, roi)
    ds = cropped.to_xarray()
    assert int(ds.sizes["z"]) == 2
    assert int(ds.sizes["t"]) == 1


def test_apply_bbox_roi_rejects_empty_selection() -> None:
    state = _state_fixture()
    roi = RoiBBox(bounds=(170.0, 80.0, 179.0, 89.0))
    with pytest.raises(ValueError, match="empty x/y"):
        apply_bbox_roi(state, roi)

