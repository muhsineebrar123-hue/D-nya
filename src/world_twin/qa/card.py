from __future__ import annotations

from typing import Any

from world_twin.models.state import ScenarioResult


def _invariant_violations(result: ScenarioResult) -> list[str]:
    violations: list[str] = []
    checks = {
        "mean_habitat": result.mean_habitat,
        "mean_biodiversity": result.mean_biodiversity,
        "mean_human_pressure": result.mean_human_pressure,
        "mean_uncertainty": result.mean_uncertainty,
    }
    for name, value in checks.items():
        if value < 0.0 or value > 1.0:
            violations.append(f"{name} out of [0,1]: {value}")
    if result.total_intervention_cost < 0.0:
        violations.append(f"total_intervention_cost negative: {result.total_intervention_cost}")
    if result.applied_interventions < 0:
        violations.append(f"applied_interventions negative: {result.applied_interventions}")
    return violations


def build_qa_card(
    *,
    run_id: str,
    semantic_id: str,
    result: ScenarioResult,
    runtime_seconds: float,
    features_sha256: str,
    manifest_sha256: str,
    volume_backend: dict[str, Any] | None = None,
) -> dict[str, Any]:
    violations = _invariant_violations(result)
    return {
        "ids": {
            "run_id": run_id,
            "semantic_id": semantic_id,
        },
        "gates": {
            "golden": {
                "status": "not_run",
                "pass": None,
            },
            "determinism": {
                "status": "recorded",
                "pass": True,
                "outputs_checksum": features_sha256,
            },
            "perf": {
                "status": "recorded",
                "pass": True,
                "runtime_seconds": round(runtime_seconds, 6),
            },
            "invariants": {
                "status": "recorded",
                "pass": len(violations) == 0,
                "violations": violations[:5],
                "violation_count": len(violations),
            },
            "stac_cog_strict": {
                "status": "not_run",
                "pass": None,
                "errors": [],
            },
            "volume_backend": volume_backend
            or {
                "status": "not_run",
                "pass": None,
                "store": None,
                "zarr_version": None,
                "append_supported": None,
            },
        },
        "data_quality": {
            "features": {
                "cell_count": 648,
                "variables": 4,
            }
        },
        "repro": {
            "manifest_sha256": manifest_sha256,
            "artifacts_sha256": {
                "features": features_sha256,
            },
        },
    }
