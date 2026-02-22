from __future__ import annotations

from world_twin.io.json_canonical import canonical_dumps


def test_canonical_dumps_sorts_keys_stably() -> None:
    payload_a = {"b": 1, "a": {"z": 3, "y": 2}}
    payload_b = {"a": {"y": 2, "z": 3}, "b": 1}
    assert canonical_dumps(payload_a) == canonical_dumps(payload_b)


def test_canonical_dumps_normalizes_float_representation() -> None:
    payload_a = {"x": 0.1 + 0.2}
    payload_b = {"x": 0.30000000000000004}
    assert canonical_dumps(payload_a) == canonical_dumps(payload_b)

