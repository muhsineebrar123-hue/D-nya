from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from world_twin.artifacts.manifest import build_workbench_layer_specs
from world_twin.models.roi import RoiBBox, RoiPolygon
from world_twin.models.state import TwinRunInputs, TwinRunOutputs, TwinRunRequest, TwinRunVolume
from world_twin.processing.context import ProcessingContext
from world_twin.processing.schemas import twin_volume3d_schema


_REPO_ROOT = Path(__file__).resolve().parents[4]
_DEFAULT_SCENARIO_PATH = _REPO_ROOT / "examples" / "workbench_scenario.json"
_DEFAULT_ERA5_PATH = _REPO_ROOT / "examples" / "workbench_era5.nc"
_DEFAULT_PROCESSED_ROOT = _REPO_ROOT / "data" / "processed"

_PROFILE_VOLUME_DEFAULTS: dict[str, dict[str, float | int]] = {
    "fast": {
        "nz": 4,
        "chunk_z": 4,
        "chunk_y": 9,
        "chunk_x": 18,
        "steps_multiplier": 0.75,
    },
    "balanced": {
        "nz": 8,
        "chunk_z": 8,
        "chunk_y": 18,
        "chunk_x": 36,
        "steps_multiplier": 1.0,
    },
    "heavy": {
        "nz": 16,
        "chunk_z": 16,
        "chunk_y": 36,
        "chunk_x": 72,
        "steps_multiplier": 1.5,
    },
}


class TwinVolume3DAlgorithm:
    id = "twin.volume3d.run"
    name = "Twin Volume3D Run"
    tags = ("twin", "volume3d", "local")
    description = "Runs local twin engine in volume3d mode and emits Zarr artifacts."

    def schema(self) -> dict[str, Any]:
        run_ids, run_metadata = self._feature_run_catalog()
        return twin_volume3d_schema(
            available_feature_run_ids=run_ids,
            feature_run_metadata=run_metadata,
        )

    @staticmethod
    def _list_feature_run_ids() -> list[str]:
        run_ids, _ = TwinVolume3DAlgorithm._feature_run_catalog()
        return run_ids

    @staticmethod
    def _read_feature_run_metadata(feature_file: Path) -> dict[str, Any]:
        metadata: dict[str, Any] = {"feature_file": feature_file.as_posix()}
        try:
            metadata["modified_at"] = datetime.fromtimestamp(
                feature_file.stat().st_mtime,
                tz=timezone.utc,
            ).isoformat()
        except OSError:
            pass

        try:
            with feature_file.open("r", encoding="utf-8") as f:
                payload = json.load(f)
        except Exception:  # noqa: BLE001
            return metadata

        if not isinstance(payload, dict):
            return metadata

        generated_at = payload.get("generated_at")
        if isinstance(generated_at, str) and generated_at.strip():
            metadata["generated_at"] = generated_at.strip()

        cell_count: int | None = None
        summary = payload.get("summary")
        if isinstance(summary, dict):
            summary_cell_count = summary.get("cell_count")
            if isinstance(summary_cell_count, (int, float)):
                cell_count = max(0, int(summary_cell_count))
        if cell_count is None:
            cells = payload.get("cells")
            if isinstance(cells, list):
                cell_count = len(cells)
        if cell_count is not None:
            metadata["cell_count"] = cell_count
        return metadata

    @staticmethod
    def _feature_run_catalog() -> tuple[list[str], dict[str, dict[str, Any]]]:
        if not _DEFAULT_PROCESSED_ROOT.exists():
            return [], {}

        run_ids: list[str] = []
        run_metadata: dict[str, dict[str, Any]] = {}
        for candidate in _DEFAULT_PROCESSED_ROOT.iterdir():
            if not candidate.is_dir():
                continue
            feature_file = candidate / "features.json"
            if not feature_file.exists():
                continue
            run_id = candidate.name
            run_ids.append(run_id)
            run_metadata[run_id] = TwinVolume3DAlgorithm._read_feature_run_metadata(feature_file)
        return sorted(run_ids), run_metadata

    @staticmethod
    def _resolve_required_path(raw_value: Any, *, default_path: Path, param_key: str) -> str:
        candidate = str(raw_value).strip() if isinstance(raw_value, str) else ""
        if not candidate:
            candidate = str(default_path)

        path = Path(candidate)
        if not path.is_absolute():
            path = (_REPO_ROOT / path).resolve()
        else:
            path = path.resolve()

        if not path.exists():
            raise ValueError(f"params.{param_key} not found: {path.as_posix()}")

        return str(path)

    @staticmethod
    def _coerce_json_object(raw_value: Any, *, param_key: str) -> dict[str, Any]:
        if raw_value is None:
            return {}
        if isinstance(raw_value, dict):
            return dict(raw_value)
        if isinstance(raw_value, str):
            candidate = raw_value.strip()
            if not candidate:
                return {}
            try:
                parsed = json.loads(candidate)
            except json.JSONDecodeError as exc:
                raise ValueError(f"params.{param_key} must be a JSON object.") from exc
            if not isinstance(parsed, dict):
                raise ValueError(f"params.{param_key} must be a JSON object.")
            return dict(parsed)
        raise ValueError(f"params.{param_key} must be a JSON object.")

    @staticmethod
    def _coerce_json_array(raw_value: Any, *, param_key: str) -> list[Any]:
        if raw_value is None:
            return []
        if isinstance(raw_value, list):
            return list(raw_value)
        if isinstance(raw_value, str):
            candidate = raw_value.strip()
            if not candidate:
                return []
            try:
                parsed = json.loads(candidate)
            except json.JSONDecodeError as exc:
                raise ValueError(f"params.{param_key} must be a JSON array.") from exc
            if not isinstance(parsed, list):
                raise ValueError(f"params.{param_key} must be a JSON array.")
            return list(parsed)
        raise ValueError(f"params.{param_key} must be a JSON array.")

    @staticmethod
    def _coerce_optional_string(raw_value: Any, *, param_key: str) -> str | None:
        if raw_value is None:
            return None
        if isinstance(raw_value, str):
            value = raw_value.strip()
            return value or None
        raise ValueError(f"params.{param_key} must be a string.")

    @staticmethod
    def _resolve_feature_file_for_run_id(feature_run_id: str) -> str:
        sanitized = feature_run_id.strip()
        if not sanitized:
            raise ValueError("params.feature_run_id must not be empty.")
        if "/" in sanitized or "\\" in sanitized:
            raise ValueError("params.feature_run_id must be a simple run id.")
        if sanitized in {".", ".."}:
            raise ValueError("params.feature_run_id must be a simple run id.")

        feature_file = (_DEFAULT_PROCESSED_ROOT / sanitized / "features.json").resolve()
        if not feature_file.exists():
            raise ValueError(
                "params.feature_run_id not found under data/processed: "
                f"{sanitized}"
            )
        return str(feature_file)

    def _build_volume_and_plan(
        self,
        context: ProcessingContext,
        params: dict[str, Any],
    ) -> tuple[TwinRunVolume, dict[str, Any]]:
        profile_defaults = _PROFILE_VOLUME_DEFAULTS.get(context.compute_profile, _PROFILE_VOLUME_DEFAULTS["balanced"])
        base_steps = max(1, int(params.get("steps", 6)))
        steps_multiplier = float(profile_defaults["steps_multiplier"])
        effective_steps = max(1, int(round(base_steps * steps_multiplier)))

        volume_payload = self._coerce_json_object(params.get("volume"), param_key="volume")
        for key in ("nz", "chunk_z", "chunk_y", "chunk_x"):
            volume_payload.setdefault(key, int(profile_defaults[key]))
        volume_payload.setdefault("steps", effective_steps)
        volume_payload.setdefault("chunk_t", 1)
        volume_payload.setdefault("zarr_version", 3)
        volume_payload.setdefault("append_supported", True)
        volume = TwinRunVolume(**volume_payload)

        grid = context.twin_engine.simulation_engine.grid
        ny = int(grid.lat_cells)
        nx = int(grid.lon_cells)
        estimated_values = int(volume.steps or effective_steps) * int(volume.nz) * ny * nx
        compute_plan = {
            "profile": context.compute_profile,
            "requested_steps": base_steps,
            "effective_steps": int(volume.steps or effective_steps),
            "nz": int(volume.nz),
            "chunks": {
                "t": int(volume.chunk_t),
                "z": int(volume.chunk_z),
                "y": int(volume.chunk_y),
                "x": int(volume.chunk_x),
            },
            "grid": {"ny": ny, "nx": nx},
            "estimated_values": estimated_values,
        }
        return volume, compute_plan

    def run(self, context: ProcessingContext) -> dict[str, Any]:
        context.set_progress(0.1, "Validating parameters")
        params = context.params
        scenario_path = self._resolve_required_path(
            params.get("scenario_path"),
            default_path=_DEFAULT_SCENARIO_PATH,
            param_key="scenario_path",
        )
        era5_path = self._resolve_required_path(
            params.get("era5_path"),
            default_path=_DEFAULT_ERA5_PATH,
            param_key="era5_path",
        )
        overrides_patch = self._coerce_json_array(
            params.get("overrides_patch"),
            param_key="overrides_patch",
        )
        feature_run_id = self._coerce_optional_string(
            params.get("feature_run_id"),
            param_key="feature_run_id",
        )
        feature_file: str | None = None
        effective_overrides_patch = list(overrides_patch)
        if feature_run_id:
            feature_file = self._resolve_feature_file_for_run_id(feature_run_id)
            effective_overrides_patch.extend(
                [
                    {"op": "replace", "path": "/feature_run_id", "value": feature_run_id},
                    {"op": "replace", "path": "/feature_file", "value": feature_file},
                ]
            )

        volume, compute_plan = self._build_volume_and_plan(context, params)

        roi_model = context.roi
        if roi_model is not None and not isinstance(roi_model, (RoiBBox, RoiPolygon)):
            roi_dict = roi_model.model_dump(mode="json") if hasattr(roi_model, "model_dump") else dict(roi_model)
            roi_type = roi_dict.get("type")
            if roi_type == "bbox":
                roi_model = RoiBBox(**roi_dict)
            elif roi_type == "polygon":
                roi_model = RoiPolygon(**roi_dict)
            else:
                raise ValueError("Unsupported ROI type.")

        context.set_progress(0.25, "Prepared request payload")
        context.log(
            f"starting twin run scenario_path={scenario_path} profile={context.compute_profile} "
            f"roi={'yes' if roi_model is not None else 'no'} "
            f"steps={compute_plan['effective_steps']} nz={compute_plan['nz']} "
            f"feature_run_id={feature_run_id or '-'}"
        )
        context.log(f"compute_plan={compute_plan}")
        request = TwinRunRequest(
            scenario_path=scenario_path,
            seed=int(params.get("seed", 42)),
            overrides_patch=effective_overrides_patch,
            mode="volume3d",
            roi=roi_model,
            volume=volume,
            inputs=TwinRunInputs(era5_path=era5_path),
            outputs=TwinRunOutputs(outputs_root=context.outputs_root),
        )
        context.set_progress(0.45, "Executing local twin engine")
        response = context.twin_engine.run_cycle(request)
        context.set_progress(0.8, "Building layer specs")
        context.log(f"twin run completed run_id={response.run_id}")
        run_payload = response.model_dump(mode="json")
        run_payload["compute_plan"] = compute_plan
        run_payload["feature_init"] = {
            "feature_run_id": feature_run_id,
            "feature_file": feature_file,
        }
        run_payload["layers"] = build_workbench_layer_specs(run_payload)
        context.set_progress(1.0, "Completed")
        return run_payload
