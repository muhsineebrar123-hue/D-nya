from __future__ import annotations

from pathlib import Path

from world_twin.architecture.constraints import (
    find_api_shell_violations,
    find_layer_boundary_violations,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = PROJECT_ROOT / "src" / "world_twin"

def test_layer_import_boundaries() -> None:
    violations = find_layer_boundary_violations(src_root=SRC_ROOT)
    assert not violations, "Architecture boundary violation(s):\n" + "\n".join(violations)


def test_api_main_stays_as_composition_shell() -> None:
    violations = find_api_shell_violations(project_root=PROJECT_ROOT)
    assert not violations, "API shell violation(s):\n" + "\n".join(violations)
