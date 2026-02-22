from __future__ import annotations

import json
from typing import Any


def _normalize(value: Any) -> Any:
    if isinstance(value, float):
        return float(f"{value:.17g}")
    if isinstance(value, dict):
        return {key: _normalize(value[key]) for key in sorted(value.keys())}
    if isinstance(value, list):
        return [_normalize(item) for item in value]
    return value


def canonical_dumps(value: Any) -> str:
    normalized = _normalize(value)
    return json.dumps(normalized, ensure_ascii=True, separators=(",", ":"), sort_keys=True)


def canonical_dump_file(value: Any, path: str) -> None:
    dumped = canonical_dumps(value)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(dumped)
        f.write("\n")

