from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class Grid:
    lat_cells: int = 18
    lon_cells: int = 36

    def __post_init__(self) -> None:
        self._neighbor_ptr, self._neighbor_index, self._neighbor_row_ids = self._build_neighbor_index()

    def size(self) -> int:
        return self.lat_cells * self.lon_cells

    def random_field(self, rng: np.random.Generator, low: float, high: float) -> np.ndarray:
        return rng.uniform(low=low, high=high, size=(self.lat_cells, self.lon_cells))

    def _cell_index(self, lat: int, lon: int) -> int:
        return lat * self.lon_cells + lon

    def _build_neighbor_index(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        ptr = [0]
        neighbors: list[int] = []
        row_ids: list[int] = []
        for lat in range(self.lat_cells):
            for lon in range(self.lon_cells):
                cell = self._cell_index(lat, lon)
                north = self._cell_index(max(lat - 1, 0), lon)
                south = self._cell_index(min(lat + 1, self.lat_cells - 1), lon)
                west = self._cell_index(lat, (lon - 1) % self.lon_cells)
                east = self._cell_index(lat, (lon + 1) % self.lon_cells)
                cell_neighbors = [north, south, west, east]
                neighbors.extend(cell_neighbors)
                row_ids.extend([cell] * len(cell_neighbors))
                ptr.append(len(neighbors))

        return (
            np.array(ptr, dtype=np.int32),
            np.array(neighbors, dtype=np.int32),
            np.array(row_ids, dtype=np.int32),
        )

    @property
    def neighbor_ptr(self) -> np.ndarray:
        return self._neighbor_ptr

    @property
    def neighbor_index(self) -> np.ndarray:
        return self._neighbor_index

    @property
    def neighbor_row_ids(self) -> np.ndarray:
        return self._neighbor_row_ids
