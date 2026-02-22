from __future__ import annotations

import json
from pathlib import Path

from world_twin.artifacts.checksums import sha256_file
from world_twin.models.state import TwinRunInputs, TwinRunOutputs, TwinRunRequest
from world_twin.twin_engine.engine import TwinEngine


def _write_scenario(path: Path) -> None:
    path.write_text(
        json.dumps({"scenario_id": "twin-artifact", "steps": 4, "interventions": []}),
        encoding="utf-8",
    )


def test_twin_run_cycle_writes_expected_artifacts(tmp_path: Path) -> None:
    scenario = tmp_path / "scenario.json"
    era5 = tmp_path / "era5.nc"
    _write_scenario(scenario)
    era5.write_text("era5 fixture", encoding="utf-8")

    engine = TwinEngine()
    request = TwinRunRequest(
        scenario_path=str(scenario),
        seed=7,
        overrides_patch=[],
        inputs=TwinRunInputs(era5_path=str(era5)),
        outputs=TwinRunOutputs(outputs_root=str(tmp_path / "outputs")),
    )
    response = engine.run_cycle(request)
    assert response.run_id
    assert response.semantic_id
    assert Path(response.features_path).exists()
    assert Path(response.qa_path).exists()
    assert Path(response.manifest_path).exists()
    assert Path(response.checksums_path).exists()


def test_twin_run_cycle_is_checksum_deterministic_for_same_input(tmp_path: Path) -> None:
    scenario = tmp_path / "scenario.json"
    era5 = tmp_path / "era5.nc"
    _write_scenario(scenario)
    era5.write_text("era5 fixture", encoding="utf-8")

    outputs_root = tmp_path / "outputs"
    request = TwinRunRequest(
        scenario_path=str(scenario),
        seed=77,
        overrides_patch=[{"op": "replace", "path": "/steps", "value": 3}],
        inputs=TwinRunInputs(era5_path=str(era5)),
        outputs=TwinRunOutputs(outputs_root=str(outputs_root)),
    )
    engine = TwinEngine()
    first = engine.run_cycle(request)
    second = engine.run_cycle(request)

    assert first.semantic_id == second.semantic_id
    assert first.run_id == second.run_id
    assert sha256_file(first.features_path) == sha256_file(second.features_path)
    assert sha256_file(first.qa_path) == sha256_file(second.qa_path)
