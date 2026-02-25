from __future__ import annotations

from typing import Any


def build_workbench_layer_specs(run_payload: dict[str, Any]) -> list[dict[str, Any]]:
    run_id = str(run_payload.get("run_id", "run"))
    layers: list[dict[str, Any]] = []

    volume_store_path = run_payload.get("volume_store_path")
    volume_index_path = run_payload.get("volume_index_path")
    if isinstance(volume_store_path, str) and volume_store_path:
        for field, palette in (("tracer", "viridis"), ("temp", "turbo")):
            layers.append(
                {
                    "id": f"{run_id}:{field}",
                    "name": f"{field} ({run_id})",
                    "kind": "volume3d",
                    "run_id": run_id,
                    "field": field,
                    "source_path": volume_store_path,
                    "index_path": volume_index_path,
                    "visible": field == "tracer",
                    "opacity": 0.85 if field == "tracer" else 0.6,
                    "style": {"palette": palette},
                }
            )

    for artifact_key, artifact_name in (
        ("manifest_path", "Run Manifest"),
        ("qa_path", "QA Card"),
        ("checksums_path", "Checksums"),
    ):
        artifact_path = run_payload.get(artifact_key)
        if isinstance(artifact_path, str) and artifact_path:
            layers.append(
                {
                    "id": f"{run_id}:{artifact_key}",
                    "name": artifact_name,
                    "kind": "artifact",
                    "run_id": run_id,
                    "source_path": artifact_path,
                    "visible": False,
                    "opacity": 1.0,
                    "style": {"format": "json"},
                }
            )

    return layers
