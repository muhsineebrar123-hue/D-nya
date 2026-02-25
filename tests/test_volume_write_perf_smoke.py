import os
import time

import numpy as np

from world_twin.volume import Grid3D, State3D
from world_twin.volume.io import VolumeSink


def test_volume_write_perf_smoke(tmp_path):
    if os.environ.get("CI") == "true" and os.environ.get("SLOW_CI") == "1":
        return

    grid = Grid3D(origin_xyz=(0, 0, 0), spacing_xyz=(1, 1, 1), shape_zyx=(8, 16, 16), crs=None)
    store = tmp_path / "fields.zarr"
    index = tmp_path / "fields_index.json"
    index.write_text(
        """{"schema_version":1,"dims_order":["t","z","y","x"],"fields":[{"name":"rho"},{"name":"temp"}]}""",
        encoding="utf-8",
    )

    sink = VolumeSink(store_path=store, index_path=index, zarr_version=3)
    nz, ny, nx = grid.shape_zyx

    t0 = time.perf_counter()
    for i in range(20):
        state = State3D(
            grid=grid,
            t=np.array([float(i)], dtype=np.float64),
            fields={
                "rho": np.zeros((1, nz, ny, nx), dtype=np.float32),
                "temp": np.ones((1, nz, ny, nx), dtype=np.float32),
            },
            attrs={},
        )
        sink.append(state, chunks={"t": 1, "z": 4, "y": 16, "x": 16})

    dt = time.perf_counter() - t0
    assert dt < 15.0
