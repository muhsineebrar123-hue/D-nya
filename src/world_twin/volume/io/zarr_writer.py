from __future__ import annotations

from dataclasses import dataclass
import inspect
import json
from pathlib import Path

import xarray as xr

from world_twin.volume.state3d import State3D


@dataclass(frozen=True)
class ZarrResumeInfo:
    exists: bool
    zarr_format: int | None
    nt: int
    last_t: float | None


def _zarr_version_kwargs(version: int | None) -> dict[str, int]:
    if version is None:
        return {}
    params = inspect.signature(xr.Dataset.to_zarr).parameters
    if "zarr_format" in params:
        return {"zarr_format": version}
    if "zarr_version" in params:
        return {"zarr_version": version}
    return {}


def _store_exists(store_path: str | Path) -> bool:
    p = Path(store_path)
    return p.exists() and (
        (p / "zarr.json").exists() or (p / ".zgroup").exists() or (p / ".zmetadata").exists()
    )


def _detect_zarr_format(store_path: Path) -> int | None:
    zarr_json = store_path / "zarr.json"
    if zarr_json.exists():
        try:
            payload = json.loads(zarr_json.read_text(encoding="utf-8"))
            zarr_format = payload.get("zarr_format")
            if isinstance(zarr_format, int):
                return zarr_format
        except Exception:  # noqa: BLE001
            return 3
        return 3
    if (store_path / ".zgroup").exists() or (store_path / ".zmetadata").exists():
        return 2
    return None


def _effective_consolidated(
    store_path: Path,
    requested: bool | None,
    *,
    zarr_version: int | None = None,
) -> bool:
    detected = zarr_version if zarr_version is not None else _detect_zarr_format(store_path)
    if detected == 3:
        return False
    return True if requested is None else requested


def _encoding_for_chunks(
    ds: xr.Dataset,
    chunks: dict[str, int] | None,
) -> dict[str, dict[str, tuple[int, ...]]] | None:
    if not chunks:
        return None
    encoding: dict[str, dict[str, tuple[int, ...]]] = {}
    for name, da in ds.data_vars.items():
        encoding[name] = {"chunks": tuple(int(chunks.get(dim, da.sizes[dim])) for dim in da.dims)}
    return encoding


def get_resume_info(store_path: str | Path) -> ZarrResumeInfo:
    exists = _store_exists(store_path)
    if not exists:
        return ZarrResumeInfo(exists=False, zarr_format=None, nt=0, last_t=None)

    p = Path(store_path)
    zarr_format = _detect_zarr_format(p)
    consolidated = False if zarr_format == 3 else None
    ds = xr.open_zarr(str(p), consolidated=consolidated, chunks=None)
    try:
        nt = int(ds.sizes.get("t", 0))
        if nt > 0 and "t" in ds:
            last_t = float(ds["t"].isel(t=nt - 1).values)
        else:
            last_t = None
    finally:
        ds.close()
    return ZarrResumeInfo(exists=True, zarr_format=zarr_format, nt=nt, last_t=last_t)


def _validate_append_time(*, last_t: float | None, new_t0: float, allow_equal: bool) -> None:
    if last_t is None:
        return
    if allow_equal:
        if new_t0 < last_t:
            raise ValueError(f"Append time must be >= last_t. new_t0={new_t0}, last_t={last_t}")
    else:
        if new_t0 <= last_t:
            raise ValueError(f"Append time must be > last_t. new_t0={new_t0}, last_t={last_t}")


def write_state_zarr(
    state: State3D,
    store_path: str | Path,
    *,
    mode: str = "w",
    chunks: dict[str, int] | None = None,
    consolidated: bool | None = True,
    zarr_version: int = 3,
) -> None:
    """Persist State3D as a Zarr dataset."""

    ds = state.to_xarray()
    p = Path(store_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    effective_consolidated = _effective_consolidated(
        store_path=p,
        requested=consolidated,
        zarr_version=zarr_version,
    )
    ds.to_zarr(
        store=str(p),
        mode=mode,
        consolidated=effective_consolidated,
        encoding=_encoding_for_chunks(ds=ds, chunks=chunks),
        **_zarr_version_kwargs(zarr_version),
    )


def init_state_zarr(
    state: State3D,
    store_path: str | Path,
    *,
    chunks: dict[str, int] | None = None,
    zarr_version: int = 3,
) -> None:
    ds = state.to_xarray()
    p = Path(store_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    effective_consolidated = _effective_consolidated(
        store_path=p,
        requested=True,
        zarr_version=zarr_version,
    )
    ds.to_zarr(
        store=str(p),
        mode="w",
        consolidated=effective_consolidated,
        encoding=_encoding_for_chunks(ds=ds, chunks=chunks),
        **_zarr_version_kwargs(zarr_version),
    )


def append_state_zarr(
    state: State3D,
    store_path: str | Path,
    *,
    append_dim: str = "t",
    chunks: dict[str, int] | None = None,
    consolidated: bool | None = True,
    zarr_version: int = 3,
    allow_resume: bool = True,
    validate_time_monotonic: bool = True,
    allow_equal_time: bool = False,
) -> None:
    info = get_resume_info(store_path)
    if info.exists and not allow_resume:
        raise FileExistsError(f"Zarr store already exists at {store_path}")

    t0 = float(state.t[0]) if state.t.size > 0 else None
    if validate_time_monotonic and t0 is not None:
        _validate_append_time(last_t=info.last_t, new_t0=t0, allow_equal=allow_equal_time)

    if not info.exists:
        init_state_zarr(
            state,
            store_path,
            chunks=chunks,
            zarr_version=zarr_version,
        )
        return

    ds = state.to_xarray()
    p = Path(store_path)
    effective_version = info.zarr_format or zarr_version
    effective_consolidated = _effective_consolidated(
        store_path=p,
        requested=consolidated,
        zarr_version=effective_version,
    )
    ds.to_zarr(
        store=str(p),
        mode="a",
        append_dim=append_dim,
        consolidated=effective_consolidated,
        **_zarr_version_kwargs(effective_version),
    )


def read_state_zarr(
    store_path: str | Path,
    *,
    consolidated: bool | None = True,
) -> State3D:
    p = Path(store_path)
    effective_consolidated = _effective_consolidated(store_path=p, requested=consolidated)
    ds = xr.open_zarr(str(p), consolidated=effective_consolidated, chunks=None)
    ds = ds.load()
    return State3D.from_xarray(ds)
