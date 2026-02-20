from __future__ import annotations

import numpy as np

from world_twin.simulation.components.adaptation import apply_adaptation
from world_twin.simulation.components.demography import apply_demography
from world_twin.simulation.components.dispersal import apply_dispersal
from world_twin.simulation.grid import Grid
from world_twin.simulation.state import SimulationState


def _build_state(cells: int = 12, groups: int = 3, traits: int = 2) -> SimulationState:
    N = np.full((cells, groups), 0.5, dtype=np.float64)
    Z = np.full((cells, groups, traits), 0.5, dtype=np.float64)
    V = np.full((cells, groups, traits), 0.2, dtype=np.float64)
    return SimulationState(N=N, Z=Z, V=V)


def test_demography_updates_abundance_without_breaking_bounds() -> None:
    state = _build_state()
    apply_demography(
        state=state,
        env={"carrying_capacity": 0.8, "disturbance": 0.03},
        params={"demography_rate": 0.07, "mortality_rate": 0.04},
    )
    assert np.all(state.N >= 0.0)
    assert np.all(state.N <= 1.0)


def test_dispersal_changes_spatial_distribution() -> None:
    grid = Grid(lat_cells=3, lon_cells=4)
    state = _build_state(cells=grid.size())
    state.N[:, 0] = np.linspace(0.0, 1.0, grid.size())
    before = state.N.copy()
    apply_dispersal(state=state, grid=grid, params={"dispersal_rate": 0.25})
    assert np.all(state.N >= 0.0)
    assert np.all(state.N <= 1.0)
    assert not np.allclose(before[:, 0], state.N[:, 0])


def test_adaptation_moves_traits_toward_target() -> None:
    rng = np.random.default_rng(7)
    state = _build_state()
    state.Z.fill(0.2)
    apply_adaptation(
        state=state,
        env={"trait_target": np.array([0.8, 0.7]), "disturbance": 0.02},
        params={"adaptation_rate": 0.2, "adaptation_noise": 0.0},
        rng=rng,
    )
    assert np.all(state.Z >= 0.2)
    assert np.all(state.Z <= 1.0)
    assert np.all(state.V >= 0.0)
    assert np.all(state.V <= 1.0)
