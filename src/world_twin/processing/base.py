from __future__ import annotations

from typing import Any, Protocol

from world_twin.processing.context import ProcessingContext


class ProcessingAlgorithm(Protocol):
    id: str
    name: str
    tags: tuple[str, ...]
    description: str

    def schema(self) -> dict[str, Any]:
        ...

    def run(self, context: ProcessingContext) -> dict[str, Any]:
        ...
