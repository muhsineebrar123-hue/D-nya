from __future__ import annotations

from world_twin.artifacts.ids import make_run_ids


def test_run_ids_are_deterministic_for_same_inputs() -> None:
    ids_a = make_run_ids(
        scenario_sha="a" * 64,
        seed=42,
        overrides_patch=[{"op": "replace", "path": "/steps", "value": 12}],
        era5_sha="b" * 64,
        grid_signature={"ny": 18, "nx": 36, "crs": "EPSG:4326"},
        code_sha="c" * 40,
    )
    ids_b = make_run_ids(
        scenario_sha="a" * 64,
        seed=42,
        overrides_patch=[{"op": "replace", "path": "/steps", "value": 12}],
        era5_sha="b" * 64,
        grid_signature={"ny": 18, "nx": 36, "crs": "EPSG:4326"},
        code_sha="c" * 40,
    )
    assert ids_a.semantic_id == ids_b.semantic_id
    assert ids_a.run_id == ids_b.run_id


def test_run_id_changes_when_code_sha_changes() -> None:
    ids_a = make_run_ids(
        scenario_sha="a" * 64,
        seed=42,
        overrides_patch=[],
        era5_sha="b" * 64,
        grid_signature={"ny": 18, "nx": 36, "crs": "EPSG:4326"},
        code_sha="c" * 40,
    )
    ids_b = make_run_ids(
        scenario_sha="a" * 64,
        seed=42,
        overrides_patch=[],
        era5_sha="b" * 64,
        grid_signature={"ny": 18, "nx": 36, "crs": "EPSG:4326"},
        code_sha="d" * 40,
    )
    assert ids_a.semantic_id == ids_b.semantic_id
    assert ids_a.run_id != ids_b.run_id

