from __future__ import annotations

from pathlib import Path

import xarray as xr

from world_twin.twin_engine import engine as engine_module
from world_twin.twin_engine.engine import TwinEngine


def test_read_era5_summary_extracts_supported_vars(monkeypatch) -> None:
    dataset = xr.Dataset(
        {
            "t2m": (("time", "lat", "lon"), [[[290.0, 290.0], [290.0, 290.0]]]),
            "tp": (("time", "lat", "lon"), [[[0.4, 0.4], [0.4, 0.4]]]),
        },
        coords={"time": [0], "lat": [0.0, 1.0], "lon": [0.0, 1.0]},
    )
    dataset["t2m"].attrs["units"] = "K"
    dataset["tp"].attrs["units"] = "m"

    monkeypatch.setattr(engine_module.xr, "open_dataset", lambda *args, **kwargs: dataset)

    summary = TwinEngine()._read_era5_summary(Path("dummy-era5.nc"))

    assert summary["available"] is True
    assert summary["source"] == "era5_netcdf"
    assert summary["temperature_var"] == "t2m"
    assert summary["precipitation_var"] == "tp"
    assert abs(float(summary["temperature_c_mean"]) - 16.85) < 0.01
    assert abs(float(summary["precipitation_mm_mean"]) - 400.0) < 0.01


def test_read_era5_summary_fallback_on_open_error(monkeypatch) -> None:
    def _raise_open(*args, **kwargs):
        raise OSError("cannot open")

    monkeypatch.setattr(engine_module.xr, "open_dataset", _raise_open)

    summary = TwinEngine()._read_era5_summary(Path("missing-era5.nc"))

    assert summary["available"] is False
    assert summary["source"] == "fallback"
    assert summary["temperature_c_mean"] is None
    assert summary["precipitation_mm_mean"] is None
    assert isinstance(summary["notes"], list)
    assert summary["notes"]
