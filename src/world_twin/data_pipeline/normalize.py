from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def _cell_id(lat: float, lon: float, resolution_deg: float = 1.0) -> str:
    lat_bin = math.floor(lat / resolution_deg) * resolution_deg
    lon_bin = math.floor(lon / resolution_deg) * resolution_deg
    lat_prefix = "N" if lat_bin >= 0 else "S"
    lon_prefix = "E" if lon_bin >= 0 else "W"
    return f"{lat_prefix}{abs(int(lat_bin)):02d}_{lon_prefix}{abs(int(lon_bin)):03d}"


def _gbif_cell_counts(records: list[dict[str, Any]]) -> Counter[str]:
    counts: Counter[str] = Counter()
    for record in records:
        lat = record.get("decimalLatitude")
        lon = record.get("decimalLongitude")
        if lat is None or lon is None:
            continue
        try:
            cell = _cell_id(float(lat), float(lon))
            counts[cell] += 1
        except (TypeError, ValueError):
            continue
    return counts


def _worldcover_cell_counts(features: list[dict[str, Any]]) -> Counter[str]:
    counts: Counter[str] = Counter()
    for feature in features:
        bbox = feature.get("bbox")
        if not isinstance(bbox, list) or len(bbox) < 4:
            continue
        try:
            min_lon, min_lat, max_lon, max_lat = [float(v) for v in bbox[:4]]
        except (TypeError, ValueError):
            continue
        center_lat = (min_lat + max_lat) / 2.0
        center_lon = (min_lon + max_lon) / 2.0
        counts[_cell_id(center_lat, center_lon)] += 1
    return counts


def _default_cell_from_bbox(bbox: list[float] | None) -> str:
    if not bbox:
        return "N00_E000"
    min_lon, min_lat, max_lon, max_lat = bbox
    center_lat = (min_lat + max_lat) / 2.0
    center_lon = (min_lon + max_lon) / 2.0
    return _cell_id(center_lat, center_lon)


def _extract_era5_summary(era5_payload: list[dict[str, Any]]) -> tuple[float, float, bool]:
    if not era5_payload:
        return 15.0, 800.0, False
    entry = era5_payload[0]
    temp = entry.get("temperature_c_mean")
    precip = entry.get("precipitation_mm_total")
    if isinstance(temp, (float, int)) and isinstance(precip, (float, int)):
        return float(temp), float(precip), True
    return 15.0, 800.0, True


def build_features(raw_run_dir: Path, processed_root: Path | None = None) -> Path:
    if not raw_run_dir.exists():
        raise FileNotFoundError(f"Raw run directory not found: {raw_run_dir}")

    manifest = _load_json(raw_run_dir / "manifest.json", {})
    request = manifest.get("request", {}) if isinstance(manifest, dict) else {}
    gbif_records = _load_json(raw_run_dir / "gbif.json", [])
    worldcover_features = _load_json(raw_run_dir / "worldcover.json", [])
    era5_payload = _load_json(raw_run_dir / "era5.json", [])

    gbif_counts = _gbif_cell_counts(gbif_records if isinstance(gbif_records, list) else [])
    worldcover_counts = _worldcover_cell_counts(worldcover_features if isinstance(worldcover_features, list) else [])
    temp_c, precip_mm, era5_available = _extract_era5_summary(era5_payload if isinstance(era5_payload, list) else [])

    all_cells = set(gbif_counts.keys()) | set(worldcover_counts.keys())
    if not all_cells:
        all_cells = {_default_cell_from_bbox(request.get("bbox"))}

    cells: list[dict[str, Any]] = []
    for cell in sorted(all_cells):
        gbif_n = gbif_counts.get(cell, 0)
        wc_n = worldcover_counts.get(cell, 0)
        biodiversity = _clamp(math.log1p(gbif_n) / 5.0)
        habitat = _clamp(0.25 + biodiversity * 0.6 + min(wc_n, 5) * 0.04)
        human_pressure = _clamp(0.65 - biodiversity * 0.3 + (0.08 if wc_n == 0 else 0.0))
        uncertainty = _clamp(0.75 - min(gbif_n, 20) * 0.02 - (0.1 if era5_available else 0.0))
        cells.append(
            {
                "cell_id": cell,
                "gbif_observations": gbif_n,
                "worldcover_tiles": wc_n,
                "temperature_c": round(temp_c, 2),
                "precipitation_mm": round(precip_mm, 2),
                "habitat_suitability": round(habitat, 4),
                "biodiversity_index": round(biodiversity, 4),
                "human_pressure": round(human_pressure, 4),
                "uncertainty": round(uncertainty, 4),
            }
        )

    run_id = raw_run_dir.name
    processed_root = processed_root or Path("data/processed")
    out_dir = processed_root / run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "features.json"
    payload = {
        "run_id": run_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_dir": str(raw_run_dir.as_posix()),
        "contract_version": "1.0.0",
        "cells": cells,
        "summary": {
            "cell_count": len(cells),
            "gbif_records": int(sum(gbif_counts.values())),
            "worldcover_features": int(sum(worldcover_counts.values())),
            "era5_available": era5_available,
        },
    }
    with out_file.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=True, indent=2)
    return out_file


def main() -> None:
    parser = argparse.ArgumentParser(description="Build processed features from data/raw/<run_id> ingest outputs.")
    parser.add_argument("--run-id", required=True, help="Run identifier under data/raw.")
    parser.add_argument("--raw-root", default="data/raw", help="Root directory for raw ingest outputs.")
    parser.add_argument("--processed-root", default="data/processed", help="Root directory for processed outputs.")
    args = parser.parse_args()

    raw_root = Path(args.raw_root)
    raw_run_dir = raw_root / args.run_id
    out_path = build_features(raw_run_dir=raw_run_dir, processed_root=Path(args.processed_root))
    print(f"Features written: {out_path.as_posix()}")


if __name__ == "__main__":
    main()
