from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class Grid:
    lat_cells: int = 18
    lon_cells: int = 36

    def size(self) -> int:
        return self.lat_cells * self.lon_cells

    def random_field(self, rng: np.random.Generator, low: float, high: float) -> np.ndarray:
        return rng.uniform(low=low, high=high, size=(self.lat_cells, self.lon_cells))

