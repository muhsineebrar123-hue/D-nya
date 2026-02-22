from __future__ import annotations

import json
import platform
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any

from world_twin.artifacts.checksums import sha256_file
from world_twin.artifacts.ids import make_run_ids
from world_twin.artifacts.store import ArtifactStore
from world_twin.io.json_canonical import canonical_dumps
from world_twin.models.state import TwinRunRequest, TwinRunResponse
from world_twin.qa.card import build_qa_card
from world_twin.simulation.engine import SimulationEngine
from world_twin.twin_engine.context import CycleContext
from world_twin.twin_engine.tasks import build_features, load_scenario_request, simulate_forward


def _git_sha() -> str:
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        )
        sha = completed.stdout.strip()
        return sha if sha else "unknown"
    except Exception:  # noqa: BLE001
        return "unknown"


def _is_dirty() -> bool:
    try:
        subprocess.run(["git", "diff", "--quiet"], check=True, capture_output=True)
        return False
    except Exception:  # noqa: BLE001
        return True


class TwinEngine:
    def __init__(self, simulation_engine: SimulationEngine | None = None) -> None:
        self.simulation_engine = simulation_engine or SimulationEngine()

    def run_cycle(self, request: TwinRunRequest) -> TwinRunResponse:
        scenario_path = Path(request.scenario_path)
        era5_path = Path(request.inputs.era5_path)
        if not scenario_path.exists():
            raise FileNotFoundError(f"Scenario file not found: {scenario_path.as_posix()}")
        if not era5_path.exists():
            raise FileNotFoundError(f"ERA5 file not found: {era5_path.as_posix()}")

        scenario_sha = sha256_file(scenario_path)
        era5_sha = sha256_file(era5_path)
        code_sha = _git_sha()
        grid_signature = {
            "ny": self.simulation_engine.grid.lat_cells,
            "nx": self.simulation_engine.grid.lon_cells,
            "crs": "EPSG:4326",
        }

        ids = make_run_ids(
            scenario_sha=scenario_sha,
            seed=request.seed,
            overrides_patch=request.overrides_patch,
            era5_sha=era5_sha,
            grid_signature=grid_signature,
            code_sha=code_sha,
        )
        store = ArtifactStore(outputs_root=request.outputs.outputs_root)
        paths = store.run_paths(ids.run_id)
        store.ensure_dirs(paths)

        context = CycleContext(
            ids=ids,
            paths=paths,
            ny=self.simulation_engine.grid.lat_cells,
            nx=self.simulation_engine.grid.lon_cells,
            crs="EPSG:4326",
        )

        started_at = datetime.now(timezone.utc).isoformat()
        start_perf = perf_counter()
        scenario_request = load_scenario_request(
            scenario_path=request.scenario_path,
            seed=request.seed,
            overrides_patch=request.overrides_patch,
        )
        result = simulate_forward(self.simulation_engine, scenario_request)
        features = build_features(result, ny=context.ny, nx=context.nx, crs=context.crs)

        store.atomic_write_text(paths.features_json, canonical_dumps(features))
        feature_sha = sha256_file(paths.features_json)

        run_log = [
            f"run_id={ids.run_id}",
            f"semantic_id={ids.semantic_id}",
            f"scenario={request.scenario_path}",
            f"seed={request.seed}",
            f"feature_sha={feature_sha}",
        ]
        store.atomic_write_text(paths.run_log, "\n".join(run_log))

        finished_at = datetime.now(timezone.utc).isoformat()
        manifest: dict[str, Any] = {
            "ids": {
                "semantic_id": ids.semantic_id,
                "run_id": ids.run_id,
            },
            "scenario": {
                "path": request.scenario_path.replace("\\", "/"),
                "sha256": scenario_sha,
            },
            "rng": {
                "seed": request.seed,
                "member_index": 0,
            },
            "overrides": {
                "json_patch": request.overrides_patch,
            },
            "inputs": {
                "era5": {
                    "path": request.inputs.era5_path.replace("\\", "/"),
                    "sha256": era5_sha,
                }
            },
            "grid": {
                "type": "uniform_latlon",
                "ny": context.ny,
                "nx": context.nx,
                "cell_deg": [360.0 / context.nx, 180.0 / context.ny],
                "crs": context.crs,
                "origin": [-180.0, 90.0],
                "row_order": "north_to_south",
            },
            "state_schema": {
                "N": {"shape": [context.ny * context.nx, 3], "dtype": "float64"},
                "Z": {"shape": [context.ny * context.nx, 3, 2], "dtype": "float64"},
                "V": {"shape": [context.ny * context.nx, 3, 2], "dtype": "float64"},
            },
            "engine": {
                "components": ["initialization", "demography", "dispersal", "adaptation", "step"],
                "steps": scenario_request.steps,
            },
            "metrics": {
                "mean_habitat": result.mean_habitat,
                "mean_biodiversity": result.mean_biodiversity,
                "mean_human_pressure": result.mean_human_pressure,
                "mean_uncertainty": result.mean_uncertainty,
                "total_intervention_cost": result.total_intervention_cost,
                "applied_interventions": result.applied_interventions,
            },
            "artifacts": {
                "features": {"path": paths.features_json.replace("\\", "/"), "sha256": feature_sha},
                "qa": {"path": paths.qa_json.replace("\\", "/")},
                "checksums": {"path": paths.checksums_json.replace("\\", "/")},
                "logs": {"path": paths.run_log.replace("\\", "/")},
            },
            "code": {
                "git_sha": code_sha,
                "dirty": _is_dirty(),
                "python": platform.python_version(),
            },
            "timestamps": {
                "started_at": started_at,
                "finished_at": finished_at,
            },
        }
        store.atomic_write_text(paths.manifest_json, canonical_dumps(manifest))
        manifest_sha = sha256_file(paths.manifest_json)

        runtime_seconds = perf_counter() - start_perf
        qa_card = build_qa_card(
            run_id=ids.run_id,
            semantic_id=ids.semantic_id,
            result=result,
            runtime_seconds=runtime_seconds,
            features_sha256=feature_sha,
            manifest_sha256=manifest_sha,
        )
        store.atomic_write_text(paths.qa_json, canonical_dumps(qa_card))
        qa_sha = sha256_file(paths.qa_json)

        checksums = {
            "scenario_sha256": scenario_sha,
            "era5_sha256": era5_sha,
            "features_sha256": feature_sha,
            "manifest_sha256": manifest_sha,
            "qa_sha256": qa_sha,
        }
        store.atomic_write_text(paths.checksums_json, canonical_dumps(checksums))
        return TwinRunResponse(
            run_id=ids.run_id,
            semantic_id=ids.semantic_id,
            artifact_root=paths.root.replace("\\", "/"),
            manifest_path=paths.manifest_json.replace("\\", "/"),
            features_path=paths.features_json.replace("\\", "/"),
            qa_path=paths.qa_json.replace("\\", "/"),
            checksums_path=paths.checksums_json.replace("\\", "/"),
        )

    def get_run_manifest(self, *, run_id: str, outputs_root: str = "outputs") -> dict[str, Any]:
        manifest_path = Path(outputs_root) / "runs" / run_id / "manifest.json"
        if not manifest_path.exists():
            raise FileNotFoundError(f"Run manifest not found: {manifest_path.as_posix()}")
        with manifest_path.open("r", encoding="utf-8") as f:
            payload = json.load(f)
        if not isinstance(payload, dict):
            raise ValueError("Run manifest must be a JSON object.")
        return payload
