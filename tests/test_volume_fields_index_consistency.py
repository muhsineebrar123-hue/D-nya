import numpy as np

from world_twin.volume import Grid3D, State3D
from world_twin.volume.io import VolumeSink


def test_fields_index_mismatch_raises(tmp_path):
    grid = Grid3D(origin_xyz=(0, 0, 0), spacing_xyz=(1, 1, 1), shape_zyx=(2, 2, 2), crs=None)

    store = tmp_path / "fields.zarr"
    index = tmp_path / "fields_index.json"
    index.write_text(
        """{"schema_version":1,"dims_order":["t","z","y","x"],"fields":[{"name":"rho"},{"name":"temp"},{"name":"extra"}]}""",
        encoding="utf-8",
    )

    nz, ny, nx = grid.shape_zyx
    state = State3D(
        grid=grid,
        t=np.array([0.0], dtype=np.float64),
        fields={
            "rho": np.zeros((1, nz, ny, nx), dtype=np.float32),
            "temp": np.ones((1, nz, ny, nx), dtype=np.float32),
        },
        attrs={},
    )

    sink = VolumeSink(store_path=store, index_path=index, zarr_version=3)
    sink.append(state, chunks={"t": 1, "z": 1, "y": 2, "x": 2})

    try:
        sink.validate_index_vs_store()
        assert False, "Expected mismatch to raise"
    except AssertionError as e:
        assert "fields_index mismatch" in str(e)
