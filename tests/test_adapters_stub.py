from __future__ import annotations

from pathlib import Path

import pytest

from world_twin.models.adapters import CESMAdapter, CESMConfig, ToyClimateAdapter


def test_toy_climate_adapter_returns_forcing_field() -> None:
    adapter = ToyClimateAdapter(lat_count=4, lon_count=6, band="mid")
    field = adapter.load_field("temp_c", year=2030, month=6)
    assert field.name == "temp_c"
    assert field.data.shape == (4, 6)


def test_heavy_adapter_raises_clear_error_without_xarray_fixture(tmp_path: Path) -> None:
    # Non-existing NetCDF file forces adapter call path and ensures error is explicit.
    adapter = CESMAdapter(CESMConfig(history_nc=tmp_path / "missing.nc"))
    with pytest.raises((RuntimeError, FileNotFoundError, OSError)):
        adapter.load_field("TREFHT")
