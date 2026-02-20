from __future__ import annotations

import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC = PROJECT_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from world_twin.architecture.constraints import (  # noqa: E402
    find_api_shell_violations,
    find_layer_boundary_violations,
)


def main() -> int:
    src_root = PROJECT_ROOT / "src" / "world_twin"
    violations = [
        *find_layer_boundary_violations(src_root=src_root),
        *find_api_shell_violations(project_root=PROJECT_ROOT),
    ]

    if violations:
        print("Architecture lint failed:")
        for violation in violations:
            print(f"- {violation}")
        return 1

    print("Architecture lint passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
