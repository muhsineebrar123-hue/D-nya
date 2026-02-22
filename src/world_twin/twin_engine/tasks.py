from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from world_twin.io.features_adapter import scenario_result_to_canonical_features
from world_twin.models.state import ScenarioRequest, ScenarioResult
from world_twin.simulation.engine import SimulationEngine


def _decode_json_pointer_token(token: str) -> str:
    return token.replace("~1", "/").replace("~0", "~")


def apply_overrides_patch(payload: dict[str, Any], patch: list[dict[str, Any]]) -> dict[str, Any]:
    doc = copy.deepcopy(payload)
    for operation in patch:
        op_type = operation.get("op", "replace")
        path = operation.get("path")
        if not isinstance(path, str) or not path.startswith("/"):
            raise ValueError(f"Invalid patch path: {path!r}")

        tokens = [_decode_json_pointer_token(t) for t in path.lstrip("/").split("/") if t]
        target: Any = doc
        for token in tokens[:-1]:
            if isinstance(target, list):
                target = target[int(token)]
            elif isinstance(target, dict):
                if token not in target:
                    target[token] = {}
                target = target[token]
            else:
                raise ValueError(f"Patch path is not assignable: {path}")

        if not tokens:
            if op_type in {"replace", "add"}:
                value = operation.get("value")
                if not isinstance(value, dict):
                    raise ValueError("Root replacement requires dict value.")
                doc = value
                continue
            raise ValueError(f"Unsupported patch operation at root: {op_type}")

        leaf = tokens[-1]
        value = operation.get("value")
        if isinstance(target, list):
            index = int(leaf)
            if op_type == "add":
                target.insert(index, value)
            elif op_type == "remove":
                target.pop(index)
            elif op_type == "replace":
                target[index] = value
            else:
                raise ValueError(f"Unsupported patch operation: {op_type}")
        elif isinstance(target, dict):
            if op_type in {"add", "replace"}:
                target[leaf] = value
            elif op_type == "remove":
                target.pop(leaf, None)
            else:
                raise ValueError(f"Unsupported patch operation: {op_type}")
        else:
            raise ValueError(f"Patch target is not assignable: {path}")
    return doc


def load_scenario_request(scenario_path: str, *, seed: int, overrides_patch: list[dict[str, Any]]) -> ScenarioRequest:
    path = Path(scenario_path)
    with path.open("r", encoding="utf-8") as f:
        payload = json.load(f)
    if not isinstance(payload, dict):
        raise ValueError("Scenario file must be a JSON object.")

    if overrides_patch:
        payload = apply_overrides_patch(payload, overrides_patch)
    payload["seed"] = seed
    return ScenarioRequest.model_validate(payload)


def simulate_forward(simulation_engine: SimulationEngine, scenario_request: ScenarioRequest) -> ScenarioResult:
    return simulation_engine.run(scenario_request)


def build_features(result: ScenarioResult, *, ny: int, nx: int, crs: str = "EPSG:4326") -> dict[str, Any]:
    return scenario_result_to_canonical_features(result, ny=ny, nx=nx, crs=crs)

