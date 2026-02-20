from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


CELL_ID_RE = re.compile(r"^([NS])(\d{1,3})_([EW])(\d{1,3})$")


@dataclass(frozen=True)
class StacBuildResult:
    catalog_path: Path
    collection_path: Path
    item_paths: list[Path]


def _load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        payload = json.load(f)
    if not isinstance(payload, dict):
        raise ValueError(f"Expected object JSON payload in {path}")
    return payload


def _parse_cell_origin(cell_id: str) -> tuple[float, float] | None:
    match = CELL_ID_RE.match(cell_id)
    if not match:
        return None
    lat_sign, lat_raw, lon_sign, lon_raw = match.groups()
    lat = float(int(lat_raw)) * (1.0 if lat_sign == "N" else -1.0)
    lon = float(int(lon_raw)) * (1.0 if lon_sign == "E" else -1.0)
    return lat, lon


def _bbox_from_cells(cells: list[dict[str, Any]], resolution_deg: float = 1.0) -> list[float]:
    lats: list[float] = []
    lons: list[float] = []
    for cell in cells:
        parsed = _parse_cell_origin(str(cell.get("cell_id", "")))
        if parsed is None:
            continue
        lat, lon = parsed
        lats.append(lat)
        lons.append(lon)

    if not lats or not lons:
        return [-180.0, -90.0, 180.0, 90.0]

    min_lat = min(lats)
    max_lat = max(lats) + resolution_deg
    min_lon = min(lons)
    max_lon = max(lons) + resolution_deg
    return [round(min_lon, 6), round(min_lat, 6), round(max_lon, 6), round(max_lat, 6)]


def _bbox_polygon(bbox: list[float]) -> dict[str, Any]:
    min_lon, min_lat, max_lon, max_lat = bbox
    return {
        "type": "Polygon",
        "coordinates": [
            [
                [min_lon, min_lat],
                [max_lon, min_lat],
                [max_lon, max_lat],
                [min_lon, max_lat],
                [min_lon, min_lat],
            ]
        ],
    }


def _safe_datetime(value: str | None) -> str:
    if value:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        except ValueError:
            pass
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _relative_or_absolute(path: Path, root: Path | None) -> str:
    if root is None:
        return path.as_posix()
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except Exception:  # noqa: BLE001
        return path.as_posix()


def build_processed_features_stac(
    *,
    run_id: str,
    processed_features_file: Path,
    stac_root: Path,
    project_root: Path | None = None,
    cog_assets: dict[str, str] | None = None,
) -> StacBuildResult:
    payload = _load_json(processed_features_file)
    cells = payload.get("cells", [])
    if not isinstance(cells, list):
        cells = []

    generated_at = _safe_datetime(payload.get("generated_at") if isinstance(payload.get("generated_at"), str) else None)
    bbox = _bbox_from_cells([cell for cell in cells if isinstance(cell, dict)])
    geometry = _bbox_polygon(bbox)
    cell_count = len(cells)
    features_href = _relative_or_absolute(processed_features_file, project_root)

    item_id = f"{run_id}-processed-features"
    collection_id = "processed-features"

    items_dir = stac_root / "items"
    items_dir.mkdir(parents=True, exist_ok=True)
    item_path = items_dir / f"{item_id}.json"
    collection_path = stac_root / "collection.json"
    catalog_path = stac_root / "catalog.json"

    item_assets: dict[str, Any] = {
        "processed_features": {
            "href": features_href,
            "type": "application/json",
            "title": "Processed features payload",
            "roles": ["data"],
        }
    }
    for logical_name, href in sorted((cog_assets or {}).items()):
        item_assets[logical_name] = {
            "href": href,
            "type": "image/tiff; application=geotiff; profile=cloud-optimized",
            "title": f"{logical_name} raster layer",
            "roles": ["data"],
        }

    item_payload = {
        "stac_version": "1.0.0",
        "stac_extensions": [],
        "type": "Feature",
        "id": item_id,
        "bbox": bbox,
        "geometry": geometry,
        "properties": {
            "datetime": generated_at,
            "world_twin:run_id": run_id,
            "world_twin:cell_count": cell_count,
        },
        "links": [
            {"rel": "self", "href": f"./{item_path.name}", "type": "application/geo+json"},
            {"rel": "root", "href": "../catalog.json", "type": "application/json"},
            {"rel": "parent", "href": "../collection.json", "type": "application/json"},
            {"rel": "collection", "href": "../collection.json", "type": "application/json"},
        ],
        "assets": item_assets,
        "collection": collection_id,
    }

    collection_payload = {
        "stac_version": "1.0.0",
        "stac_extensions": [],
        "type": "Collection",
        "id": collection_id,
        "title": "Processed Features",
        "description": "Normalized world-twin processed features snapshots.",
        "license": "other",
        "extent": {
            "spatial": {"bbox": [bbox]},
            "temporal": {"interval": [[generated_at, generated_at]]},
        },
        "links": [
            {"rel": "self", "href": "./collection.json", "type": "application/json"},
            {"rel": "root", "href": "./catalog.json", "type": "application/json"},
            {"rel": "parent", "href": "./catalog.json", "type": "application/json"},
            {"rel": "item", "href": f"./items/{item_path.name}", "type": "application/geo+json"},
        ],
    }

    catalog_payload = {
        "stac_version": "1.0.0",
        "stac_extensions": [],
        "type": "Catalog",
        "id": f"world-twin-{run_id}",
        "description": f"World twin run catalog for {run_id}",
        "links": [
            {"rel": "self", "href": "./catalog.json", "type": "application/json"},
            {"rel": "child", "href": "./collection.json", "type": "application/json", "title": "Processed Features"},
        ],
    }

    for path, content in (
        (item_path, item_payload),
        (collection_path, collection_payload),
        (catalog_path, catalog_payload),
    ):
        with path.open("w", encoding="utf-8") as f:
            json.dump(content, f, ensure_ascii=True, indent=2)

    return StacBuildResult(
        catalog_path=catalog_path,
        collection_path=collection_path,
        item_paths=[item_path],
    )
