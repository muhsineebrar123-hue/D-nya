from __future__ import annotations

import json
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any


CELL_ID_RE = re.compile(r"^([NS])(\d{1,3})_([EW])(\d{1,3})$")
DEFAULT_LAYERS = (
    "habitat_suitability",
    "biodiversity_index",
    "human_pressure",
    "uncertainty",
)


@dataclass(frozen=True)
class CogExportResult:
    cog_files: list[str]
    skipped: bool
    reason: str | None = None


def _load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        payload = json.load(f)
    if not isinstance(payload, dict):
        raise ValueError(f"Expected JSON object payload in {path}")
    return payload


def _parse_cell_origin(cell_id: str) -> tuple[float, float] | None:
    match = CELL_ID_RE.match(cell_id)
    if not match:
        return None
    lat_sign, lat_raw, lon_sign, lon_raw = match.groups()
    lat = float(int(lat_raw)) * (1.0 if lat_sign == "N" else -1.0)
    lon = float(int(lon_raw)) * (1.0 if lon_sign == "E" else -1.0)
    return lat, lon


def _relative_or_absolute(path: Path, root: Path | None) -> str:
    if root is None:
        return path.as_posix()
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except Exception:  # noqa: BLE001
        return path.as_posix()


def export_feature_layers_as_cog(
    *,
    run_id: str,
    processed_features_file: Path,
    output_root: Path,
    project_root: Path | None = None,
    layers: tuple[str, ...] = DEFAULT_LAYERS,
    strict: bool = False,
) -> CogExportResult:
    try:
        import numpy as np
        import rasterio
        from rasterio.transform import from_origin
        from rio_cogeo.cogeo import cog_translate
        from rio_cogeo.profiles import cog_profiles
    except ModuleNotFoundError as exc:
        if strict:
            raise
        return CogExportResult(cog_files=[], skipped=True, reason=f"missing dependency: {exc.name}")

    payload = _load_json(processed_features_file)
    cells = payload.get("cells", [])
    if not isinstance(cells, list) or not cells:
        return CogExportResult(cog_files=[], skipped=True, reason="no cells in processed features payload")

    parsed_cells: list[tuple[dict[str, Any], float, float]] = []
    for cell in cells:
        if not isinstance(cell, dict):
            continue
        parsed = _parse_cell_origin(str(cell.get("cell_id", "")))
        if parsed is None:
            continue
        lat, lon = parsed
        parsed_cells.append((cell, lat, lon))

    if not parsed_cells:
        return CogExportResult(cog_files=[], skipped=True, reason="no parsable cell ids found")

    lat_bins = sorted({lat for _, lat, _ in parsed_cells})
    lon_bins = sorted({lon for _, _, lon in parsed_cells})
    n_rows = len(lat_bins)
    n_cols = len(lon_bins)
    if n_rows == 0 or n_cols == 0:
        return CogExportResult(cog_files=[], skipped=True, reason="empty grid after parsing")

    lat_idx = {lat: idx for idx, lat in enumerate(lat_bins)}
    lon_idx = {lon: idx for idx, lon in enumerate(lon_bins)}
    resolution = 1.0
    min_lon = min(lon_bins)
    max_lat = max(lat_bins) + resolution
    transform = from_origin(min_lon, max_lat, resolution, resolution)
    nodata = -9999.0

    output_root.mkdir(parents=True, exist_ok=True)
    cog_files: list[str] = []
    profile = cog_profiles.get("deflate")
    if profile is None:
        return CogExportResult(cog_files=[], skipped=True, reason="rio-cogeo deflate profile unavailable")

    for layer in layers:
        array = np.full((n_rows, n_cols), nodata, dtype="float32")
        for cell, lat, lon in parsed_cells:
            value = cell.get(layer)
            if value is None:
                continue
            try:
                v = float(value)
            except (TypeError, ValueError):
                continue
            # north-up indexing: row 0 is highest latitude
            row = n_rows - 1 - lat_idx[lat]
            col = lon_idx[lon]
            array[row, col] = v

        out_path = output_root / f"{layer}.tif"
        with tempfile.NamedTemporaryFile(suffix=".tif", delete=False) as tmp:
            tmp_path = Path(tmp.name)
        try:
            with rasterio.open(
                tmp_path,
                "w",
                driver="GTiff",
                height=n_rows,
                width=n_cols,
                count=1,
                dtype="float32",
                crs="EPSG:4326",
                transform=transform,
                nodata=nodata,
                compress="DEFLATE",
            ) as dataset:
                dataset.write(array, 1)

            cog_translate(
                str(tmp_path),
                str(out_path),
                profile,
                nodata=nodata,
                in_memory=False,
                quiet=True,
            )
        finally:
            if tmp_path.exists():
                tmp_path.unlink()

        cog_files.append(_relative_or_absolute(out_path, project_root))

    return CogExportResult(cog_files=cog_files, skipped=False, reason=None)
