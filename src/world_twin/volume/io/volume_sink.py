from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import xarray as xr

from world_twin.volume.io.zarr_writer import append_state_zarr, get_resume_info
from world_twin.volume.state3d import State3D


@dataclass
class VolumeSink:
    store_path: Path
    index_path: Path
    zarr_version: int = 3

    def ensure_index(self) -> None:
        if not self.index_path.exists():
            raise FileNotFoundError(f"fields_index.json missing at {self.index_path}")

    def validate_index_vs_store(self) -> None:
        self.ensure_index()
        payload = json.loads(self.index_path.read_text(encoding="utf-8"))
        expected = {f["name"] for f in payload.get("fields", [])}
        info = get_resume_info(self.store_path)
        consolidated = False if info.zarr_format == 3 else None
        ds = xr.open_zarr(str(self.store_path), consolidated=consolidated, chunks=None)
        try:
            actual = set(ds.data_vars.keys())
        finally:
            ds.close()

        if expected != actual:
            missing = sorted(expected - actual)
            extra = sorted(actual - expected)
            raise AssertionError(
                "fields_index mismatch. "
                f"missing_in_store={missing} extra_in_store={extra}"
            )

    def append(self, state_step: State3D, *, chunks: dict[str, int] | None = None) -> None:
        self.ensure_index()
        append_state_zarr(
            state_step,
            self.store_path,
            append_dim="t",
            chunks=chunks,
            consolidated=None,
            zarr_version=self.zarr_version,
            allow_resume=True,
            validate_time_monotonic=True,
            allow_equal_time=False,
        )
