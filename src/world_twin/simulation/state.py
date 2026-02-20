from __future__ import annotations

from dataclasses import dataclass

import numpy as np


GROUP_HABITAT = 0
GROUP_BIODIVERSITY = 1
GROUP_HUMAN_PRESSURE = 2


@dataclass
class SimulationState:
    """Array-native simulation state.

    N: abundance/state intensity per cell and group.
    Z: trait means per cell, group, and trait.
    V: trait variances/uncertainty per cell, group, and trait.
    """

    N: np.ndarray  # shape: (cells, groups)
    Z: np.ndarray  # shape: (cells, groups, traits)
    V: np.ndarray  # shape: (cells, groups, traits)

    def copy(self) -> "SimulationState":
        return SimulationState(N=self.N.copy(), Z=self.Z.copy(), V=self.V.copy())

    @property
    def cells(self) -> int:
        return int(self.N.shape[0])

    @property
    def groups(self) -> int:
        return int(self.N.shape[1])

    @property
    def traits(self) -> int:
        return int(self.Z.shape[2])

    def clamp_(self) -> None:
        np.clip(self.N, 0.0, 1.0, out=self.N)
        np.clip(self.Z, 0.0, 1.0, out=self.Z)
        np.clip(self.V, 0.0, 1.0, out=self.V)

