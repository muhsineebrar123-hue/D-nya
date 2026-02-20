from __future__ import annotations

import hashlib
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from world_twin.data_pipeline.cog import export_feature_layers_as_cog
from world_twin.data_pipeline.stac import build_processed_features_stac


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return f"sha256:{digest.hexdigest()}"


def _sha256_directory(path: Path) -> str:
    digest = hashlib.sha256()
    files = sorted(p for p in path.rglob("*") if p.is_file())
    for file_path in files:
        rel = file_path.relative_to(path).as_posix()
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        with file_path.open("rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                digest.update(chunk)
        digest.update(b"\0")
    return f"sha256:{digest.hexdigest()}"


def _load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _sha256_json(payload: Any) -> str:
    canonical = json.dumps(payload, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def _detect_engine_version(project_root: Path) -> str:
    for env_var in ("WORLD_TWIN_ENGINE_SHA", "GIT_COMMIT", "GITHUB_SHA"):
        value = os.getenv(env_var)
        if value:
            return value
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
            cwd=str(project_root),
        )
        sha = completed.stdout.strip()
        if sha:
            return sha
    except Exception:  # noqa: BLE001
        pass
    return "unknown"


def _normalize_reference(value: str, *, project_root: Path | None) -> str:
    if "://" in value:
        return value
    path = Path(value)
    if project_root is not None:
        try:
            return path.resolve().relative_to(project_root.resolve()).as_posix()
        except Exception:  # noqa: BLE001
            pass
    return path.as_posix()


def _dedupe_keep_order(values: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        result.append(value)
    return result


def build_run_manifest(
    raw_run_dir: Path,
    processed_features_file: Path,
    scenario_spec: Path,
    runs_root: Path,
    intervention_catalog: Path | None = None,
    project_root: Path | None = None,
    engine_version: str | None = None,
    stac_items: list[str] | None = None,
    stac_root: Path | None = None,
    auto_generate_stac: bool = True,
    auto_generate_cog: bool = True,
    cog_root: Path | None = None,
    strict_cog: bool = False,
    reports: list[str] | None = None,
    metrics: dict[str, Any] | None = None,
) -> Path:
    if not raw_run_dir.exists():
        raise FileNotFoundError(f"Raw run directory not found: {raw_run_dir}")
    if not processed_features_file.exists():
        raise FileNotFoundError(f"Processed features file not found: {processed_features_file}")
    if not scenario_spec.exists():
        raise FileNotFoundError(f"Scenario spec not found: {scenario_spec}")
    if intervention_catalog and not intervention_catalog.exists():
        raise FileNotFoundError(f"Intervention catalog not found: {intervention_catalog}")

    run_id = raw_run_dir.name
    root = project_root or Path.cwd()

    scenario_payload = _load_json(scenario_spec)
    config_payload: dict[str, Any] = {"scenario_spec": scenario_payload}
    if intervention_catalog:
        config_payload["intervention_catalog"] = _load_json(intervention_catalog)

    normalized_reports = [
        _normalize_reference(report, project_root=root) for report in (reports or [])
    ]
    normalized_stac_items = [
        _normalize_reference(stac_item, project_root=root) for stac_item in (stac_items or [])
    ]
    normalized_rasters: list[str] = []

    if auto_generate_cog:
        target_cog_root = cog_root or (runs_root / run_id / "rasters")
        cog_result = export_feature_layers_as_cog(
            run_id=run_id,
            processed_features_file=processed_features_file,
            output_root=target_cog_root,
            project_root=root,
            strict=strict_cog,
        )
        normalized_rasters = cog_result.cog_files

    if auto_generate_stac:
        target_stac_root = stac_root or (runs_root / run_id / "stac")
        cog_asset_map = {
            f"layer_{Path(raster_ref).stem}": raster_ref for raster_ref in normalized_rasters
        }
        stac_result = build_processed_features_stac(
            run_id=run_id,
            processed_features_file=processed_features_file,
            stac_root=target_stac_root,
            project_root=root,
            cog_assets=cog_asset_map,
        )
        generated_item_refs = [
            _normalize_reference(path.as_posix(), project_root=root) for path in stac_result.item_paths
        ]
        normalized_stac_items = _dedupe_keep_order(generated_item_refs + normalized_stac_items)

    manifest_payload: dict[str, Any] = {
        "run_id": run_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "hashes": {
            "raw_dataset_hash": _sha256_directory(raw_run_dir),
            "processed_features_hash": _sha256_file(processed_features_file),
            "config_hash": _sha256_json(config_payload),
            "engine_version": engine_version or _detect_engine_version(root),
        },
        "inputs": {
            "raw_run_dir": str(raw_run_dir.as_posix()),
            "scenario_spec": str(scenario_spec.as_posix()),
        },
        "outputs": {
            "processed_features_file": str(processed_features_file.as_posix()),
            "stac_items": normalized_stac_items,
            "rasters": normalized_rasters,
            "reports": normalized_reports,
        },
        "metrics": metrics or {},
    }
    if intervention_catalog:
        manifest_payload["inputs"]["intervention_catalog"] = str(intervention_catalog.as_posix())

    out_dir = runs_root / run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "manifest.json"
    with out_file.open("w", encoding="utf-8") as f:
        json.dump(manifest_payload, f, ensure_ascii=True, indent=2)
    return out_file
