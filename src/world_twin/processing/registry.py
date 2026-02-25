from __future__ import annotations

from typing import Any, Iterable

from world_twin.processing.algorithms import TwinVolume3DAlgorithm
from world_twin.processing.base import ProcessingAlgorithm


class AlgorithmRegistry:
    def __init__(self, algorithms: Iterable[ProcessingAlgorithm] | None = None) -> None:
        source = list(algorithms) if algorithms is not None else [TwinVolume3DAlgorithm()]
        self._algorithms: dict[str, ProcessingAlgorithm] = {algo.id: algo for algo in source}

    def list_algorithms(self) -> list[ProcessingAlgorithm]:
        return sorted(self._algorithms.values(), key=lambda item: item.id)

    def get_algorithm(self, algorithm_id: str) -> ProcessingAlgorithm:
        algorithm = self._algorithms.get(algorithm_id)
        if algorithm is None:
            raise KeyError(algorithm_id)
        return algorithm

    def get_schema(self, algorithm_id: str) -> dict[str, Any]:
        return self.get_algorithm(algorithm_id).schema()
