from __future__ import annotations

import hashlib
import json
import os
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from world_twin.models.state import ScenarioRequest, ScenarioResult
from world_twin.simulation.grid import Grid


def _sha256_json(payload: Any) -> str:
    canonical = json.dumps(payload, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return f"sha256:{digest.hexdigest()}"


def _short_id(sha_value: str) -> str:
    return sha_value.replace("sha256:", "")[:16]


def _detect_code_sha(project_root: Path) -> str:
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


def _normalize_reference(value: str, *, project_root: Path) -> str:
    if "://" in value:
        return value
    path = Path(value)
    try:
        return path.resolve().relative_to(project_root.resolve()).as_posix()
    except Exception:  # noqa: BLE001
        return path.as_posix()


@dataclass
class RunArtifactMetadata:
    semantic_id: str
    run_id: str
    manifest_file: Path
    artifact_root: Path


class RunArtifactWriter:
    def __init__(self, output_root: Path | None = None, project_root: Path | None = None) -> None:
        self.project_root = project_root or Path.cwd()
        self.output_root = output_root or Path("artifacts/simulation_runs")

    def _feature_inputs(self, request: ScenarioRequest) -> tuple[dict[str, Any], dict[str, str]]:
        inputs: dict[str, Any] = {}
        checksums: dict[str, str] = {}

        if request.feature_run_id:
            inputs["feature_run_id"] = request.feature_run_id
        if request.feature_file:
            feature_path = Path(request.feature_file)
            normalized = _normalize_reference(feature_path.as_posix(), project_root=self.project_root)
            inputs["feature_file"] = normalized
            if feature_path.exists():
                checksums["feature_file"] = _sha256_file(feature_path)

        raw_stac_items = request.meta.get("stac_items") if isinstance(request.meta, dict) else None
        if isinstance(raw_stac_items, list):
            stac_items = [item for item in raw_stac_items if isinstance(item, str) and item]
            if stac_items:
                inputs["stac_items"] = stac_items
        return inputs, checksums

    def write(self, request: ScenarioRequest, result: ScenarioResult, grid: Grid) -> RunArtifactMetadata:
        cell_count = grid.size()
        group_count = 3
        trait_count = 2

        request_payload = request.model_dump(mode="json")
        request_checksum = _sha256_json(request_payload)

        semantic_payload = {
            "scenario": request_payload,
            "grid": {
                "lat_cells": grid.lat_cells,
                "lon_cells": grid.lon_cells,
                "cells": cell_count,
            },
            "state_schema": {
                "N_shape": [cell_count, group_count],
                "Z_shape": [cell_count, group_count, trait_count],
                "V_shape": [cell_count, group_count, trait_count],
                "dtype": "float64",
            },
        }
        semantic_id = _short_id(_sha256_json(semantic_payload))
        code_sha = _detect_code_sha(project_root=self.project_root)
        run_id = _short_id(_sha256_json({"semantic_id": semantic_id, "code_sha": code_sha}))

        run_dir = self.output_root / run_id
        run_dir.mkdir(parents=True, exist_ok=True)

        result_payload = result.model_dump(mode="json", exclude_none=True)
        result_file = run_dir / "result.json"
        with result_file.open("w", encoding="utf-8") as f:
            json.dump(result_payload, f, ensure_ascii=True, indent=2)
        result_checksum = _sha256_json(result_payload)

        feature_inputs, input_checksums = self._feature_inputs(request)
        artifact_refs = {
            "result_json": _normalize_reference(result_file.as_posix(), project_root=self.project_root),
        }

        manifest_payload = {
            "run_id": run_id,
            "semantic_id": semantic_id,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "scenario": {
                "scenario_id": request.scenario_id,
                "steps": request.steps,
                "interventions": request_payload.get("interventions", []),
                "overrides": request_payload.get("meta", {}),
            },
            "rng": {
                "seed": request.seed,
                "member_index": 0,
            },
            "grid": semantic_payload["grid"],
            "state_schema": semantic_payload["state_schema"],
            "inputs": feature_inputs,
            "engine": {
                "code_sha": code_sha,
                "components": [
                    "components.timeline.compile_timeline",
                    "components.step.step",
                    "components.scoring.score",
                ],
            },
            "metrics": {
                "mean_habitat": result.mean_habitat,
                "mean_biodiversity": result.mean_biodiversity,
                "mean_human_pressure": result.mean_human_pressure,
                "mean_uncertainty": result.mean_uncertainty,
                "total_intervention_cost": result.total_intervention_cost,
                "applied_interventions": result.applied_interventions,
            },
            "artifacts": artifact_refs,
            "checksums": {
                "request": request_checksum,
                "result": result_checksum,
                "inputs": input_checksums,
            },
        }
        manifest_file = run_dir / "manifest.json"
        with manifest_file.open("w", encoding="utf-8") as f:
            json.dump(manifest_payload, f, ensure_ascii=True, indent=2)

        return RunArtifactMetadata(
            semantic_id=semantic_id,
            run_id=run_id,
            manifest_file=manifest_file,
            artifact_root=run_dir,
        )
