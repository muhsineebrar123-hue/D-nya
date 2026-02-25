import numpy as np
import xarray as xr

from world_twin.volume import Grid3D, State3D
from world_twin.volume.io import VolumeSink


def _make_step(grid: Grid3D, t0: float, rho_seed: int):
    nz, ny, nx = grid.shape_zyx
    rng = np.random.default_rng(rho_seed)
    rho = rng.normal(size=(1, nz, ny, nx)).astype(np.float32)
    temp = (273.15 + rng.random(size=(1, nz, ny, nx))).astype(np.float32)
    return State3D(
        grid=grid,
        t=np.array([t0], dtype=np.float64),
        fields={"rho": rho, "temp": temp},
        attrs={"sim": "v3"},
    )


def test_volume_resume_append(tmp_path):
    grid = Grid3D(origin_xyz=(0, 0, 0), spacing_xyz=(1, 1, 1), shape_zyx=(4, 8, 16), crs=None)

    store = tmp_path / "fields.zarr"
    index = tmp_path / "fields_index.json"
    index.write_text(
        """{"schema_version":1,"dims_order":["t","z","y","x"],"default_chunks":{"t":1,"z":2,"y":4,"x":8},"fields":[{"name":"rho"},{"name":"temp"}]}""",
        encoding="utf-8",
    )

    sink = VolumeSink(store_path=store, index_path=index, zarr_version=3)

    sink.append(_make_step(grid, 0.0, 1), chunks={"t": 1, "z": 2, "y": 4, "x": 8})
    sink.append(_make_step(grid, 1.0, 2), chunks={"t": 1, "z": 2, "y": 4, "x": 8})

    sink2 = VolumeSink(store_path=store, index_path=index, zarr_version=3)
    sink2.append(_make_step(grid, 2.0, 3), chunks={"t": 1, "z": 2, "y": 4, "x": 8})

    ds = xr.open_zarr(str(store), consolidated=False, chunks=None)
    try:
        assert int(ds.sizes["t"]) == 3
    finally:
        ds.close()
    sink2.validate_index_vs_store()
