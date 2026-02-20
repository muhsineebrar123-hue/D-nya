from __future__ import annotations

from pathlib import Path

from world_twin.contracts.validation import validate_contract_bundle


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_contract_bundle_is_valid() -> None:
    errors = validate_contract_bundle(PROJECT_ROOT)
    assert not errors, "Contract validation errors:\n" + "\n".join(errors)
