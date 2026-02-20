from __future__ import annotations


def require_xarray():
    try:
        import xarray as xr  # type: ignore
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(
            "xarray is required for this adapter. Install optional dependencies first."
        ) from exc
    return xr

