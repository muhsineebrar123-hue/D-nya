from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from world_twin.artifacts.checksums import sha256_bytes
from world_twin.io.json_canonical import canonical_dumps


@dataclass(frozen=True)
class RunIds:
    semantic_id: str
    run_id: str


def compute_semantic_id(
    *,
    scenario_sha: str,
    seed: int,
    overrides_patch: list[dict[str, Any]],
    era5_sha: str,
    grid_signature: dict[str, Any],
    extra_signature: dict[str, Any] | None = None,
) -> str:
    payload = {
        "scenario_sha": scenario_sha,
        "seed": seed,
        "overrides": overrides_patch,
        "inputs": {"era5_sha": era5_sha},
        "grid": grid_signature,
        "extra": extra_signature or {},
    }
    canonical = canonical_dumps(payload).encode("utf-8")
    return sha256_bytes(canonical)[:16]


def compute_run_id(*, semantic_id: str, code_sha: str) -> str:
    payload = {"semantic_id": semantic_id, "code_sha": code_sha}
    canonical = canonical_dumps(payload).encode("utf-8")
    return sha256_bytes(canonical)[:16]


def make_run_ids(
    *,
    scenario_sha: str,
    seed: int,
    overrides_patch: list[dict[str, Any]],
    era5_sha: str,
    grid_signature: dict[str, Any],
    code_sha: str,
    extra_signature: dict[str, Any] | None = None,
) -> RunIds:
    semantic_id = compute_semantic_id(
        scenario_sha=scenario_sha,
        seed=seed,
        overrides_patch=overrides_patch,
        era5_sha=era5_sha,
        grid_signature=grid_signature,
        extra_signature=extra_signature,
    )
    run_id = compute_run_id(semantic_id=semantic_id, code_sha=code_sha)
    return RunIds(semantic_id=semantic_id, run_id=run_id)
