from __future__ import annotations

from typing import Any


def twin_volume3d_schema(
    *,
    available_feature_run_ids: list[str] | None = None,
    feature_run_metadata: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    run_ids: list[str] = []
    if available_feature_run_ids:
        run_ids = sorted(
            {
                str(candidate).strip()
                for candidate in available_feature_run_ids
                if isinstance(candidate, str) and str(candidate).strip()
            }
        )

    feature_run_id_property: dict[str, Any] = {
        "type": "string",
        "description": (
            "Optional processed feature run selector under data/processed/<run_id>/features.json "
            "for deterministic initialization."
        ),
        "default": "",
    }
    if run_ids:
        feature_run_id_property["enum"] = ["", *run_ids]
    if feature_run_metadata:
        normalized_metadata: dict[str, dict[str, Any]] = {}
        for run_id, metadata in feature_run_metadata.items():
            if not isinstance(run_id, str) or not isinstance(metadata, dict):
                continue
            sanitized_run_id = run_id.strip()
            if not sanitized_run_id:
                continue
            normalized_metadata[sanitized_run_id] = {
                str(key): value
                for key, value in metadata.items()
                if isinstance(key, str)
            }
        if normalized_metadata:
            feature_run_id_property["x-run-metadata"] = normalized_metadata

    return {
        "title": "Twin Volume3D Run",
        "type": "object",
        "properties": {
            "scenario_path": {
                "type": "string",
                "description": "Path to scenario JSON file on local machine.",
                "default": "examples/workbench_scenario.json",
            },
            "era5_path": {
                "type": "string",
                "description": "Path to local ERA5 input file.",
                "default": "examples/workbench_era5.nc",
            },
            "seed": {
                "type": "integer",
                "default": 42,
            },
            "overrides_patch": {
                "type": "array",
                "items": {"type": "object"},
                "default": [],
            },
            "volume": {
                "type": "object",
                "description": "Optional TwinRunVolume override payload.",
                "default": {},
            },
            "feature_run_id": feature_run_id_property,
        },
        "required": ["scenario_path", "era5_path"],
        "additionalProperties": False,
    }
