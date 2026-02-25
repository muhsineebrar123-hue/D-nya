import numpy as np

from world_twin.volume import Grid3D, State3D
from world_twin.volume.io import read_state_zarr, write_state_zarr


def test_zarr_roundtrip(tmp_path):
    grid = Grid3D(
        origin_xyz=(0.0, 0.0, 0.0),
        spacing_xyz=(1.0, 1.0, 1.0),
        shape_zyx=(4, 8, 16),
        crs=None,
    )

    nt = 3
    t = np.arange(nt, dtype=np.float64)
    nz, ny, nx = grid.shape_zyx

    rng = np.random.default_rng(123)
    rho = rng.normal(size=(nt, nz, ny, nx)).astype(np.float32)
    temp = (273.15 + 10.0 * rng.random(size=(nt, nz, ny, nx))).astype(np.float32)

    state = State3D(
        grid=grid,
        t=t,
        fields={"rho": rho, "temp": temp},
        attrs={"sim": "b-physical-mvp"},
    )

    store = tmp_path / "state.zarr"
    write_state_zarr(
        state,
        store,
        chunks={"t": 1, "z": 2, "y": 4, "x": 8},
        consolidated=True,
        zarr_version=3,
    )

    loaded = read_state_zarr(store, consolidated=True)

    np.testing.assert_allclose(loaded.t, state.t)
    np.testing.assert_allclose(loaded.fields["rho"], state.fields["rho"])
    np.testing.assert_allclose(loaded.fields["temp"], state.fields["temp"])
    assert loaded.attrs.get("sim") == "b-physical-mvp"
