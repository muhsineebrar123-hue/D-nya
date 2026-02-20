from __future__ import annotations

import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC = PROJECT_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from world_twin.contracts.validation import validate_contract_bundle  # noqa: E402


def main() -> int:
    errors = validate_contract_bundle(PROJECT_ROOT)
    if errors:
        print("Contract validation failed:")
        for err in errors:
            print(f"- {err}")
        return 1

    print("Contract validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
