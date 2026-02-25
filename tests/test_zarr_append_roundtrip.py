import numpy as np

from world_twin.volume import Grid3D, State3D
from world_twin.volume.io import append_state_zarr, init_state_zarr, read_state_zarr


def _build_state(grid: Grid3D, *, t_start: int, nt: int, seed: int) -> State3D:
    rng = np.random.default_rng(seed)
    t = np.arange(t_start, t_start + nt, dtype=np.float64)
    nz, ny, nx = grid.shape_zyx
    tracer = rng.random(size=(nt, nz, ny, nx), dtype=np.float32)
    temp = (273.15 + 5.0 * rng.random(size=(nt, nz, ny, nx), dtype=np.float32)).astype(np.float32)
    return State3D(grid=grid, t=t, fields={"tracer": tracer, "temp": temp}, attrs={"sim": "append-test"})


def test_zarr_append_roundtrip(tmp_path):
    grid = Grid3D(
        origin_xyz=(0.0, 0.0, 0.0),
        spacing_xyz=(1.0, 1.0, 1.0),
        shape_zyx=(4, 8, 16),
        crs=None,
    )
    state_a = _build_state(grid, t_start=0, nt=2, seed=111)
    state_b = _build_state(grid, t_start=2, nt=1, seed=222)

    store = tmp_path / "state_append.zarr"
    init_state_zarr(
        state_a,
        store,
        chunks={"t": 1, "z": 2, "y": 4, "x": 8},
        zarr_version=3,
    )
    append_state_zarr(
        state_b,
        store,
        append_dim="t",
    )

    loaded = read_state_zarr(store, consolidated=True)

    expected_t = np.concatenate([state_a.t, state_b.t])
    expected_tracer = np.concatenate([state_a.fields["tracer"], state_b.fields["tracer"]], axis=0)
    expected_temp = np.concatenate([state_a.fields["temp"], state_b.fields["temp"]], axis=0)

    np.testing.assert_allclose(loaded.t, expected_t)
    np.testing.assert_allclose(loaded.fields["tracer"], expected_tracer)
    np.testing.assert_allclose(loaded.fields["temp"], expected_temp)
    assert loaded.attrs.get("sim") == "append-test"
