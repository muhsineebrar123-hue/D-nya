from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class ForcingField:
    """Standard field wrapper for external model outputs."""

    name: str
    data: Any
    attrs: dict[str, Any]


class ModelAdapter(Protocol):
    """Contract for optional external model adapters."""

    name: str

    def available_fields(self) -> list[str]:
        ...

    def load_field(self, field: str) -> ForcingField:
        ...

