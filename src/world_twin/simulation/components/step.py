from __future__ import annotations

import numpy as np

from world_twin.models.state import Intervention
from world_twin.simulation.components.adaptation import apply_adaptation
from world_twin.simulation.components.demography import apply_demography
from world_twin.simulation.components.dispersal import apply_dispersal
from world_twin.simulation.grid import Grid
from world_twin.simulation.state import (
    GROUP_BIODIVERSITY,
    GROUP_HABITAT,
    GROUP_HUMAN_PRESSURE,
    SimulationState,
)


def _apply_ecological_feedback(state: SimulationState) -> None:
    habitat = state.N[:, GROUP_HABITAT]
    biodiversity = state.N[:, GROUP_BIODIVERSITY]
    human_pressure = state.N[:, GROUP_HUMAN_PRESSURE]

    habitat_gain = 0.015 * biodiversity - 0.02 * human_pressure
    biodiversity_shift = 0.02 * habitat - 0.03 * human_pressure
    pressure_shift = 0.02 * (1.0 - habitat) + 0.01 * (1.0 - biodiversity)

    habitat += habitat_gain
    biodiversity += biodiversity_shift
    human_pressure += pressure_shift
    state.clamp_()


def _apply_intervention(
    state: SimulationState,
    intervention: Intervention,
    step_index: int,
) -> tuple[float, bool, str]:
    start = intervention.start_step
    end_exclusive = start + intervention.duration_steps
    if step_index < start or step_index >= end_exclusive or intervention.intensity <= 0.0:
        return 0.0, False, "Intervention inactive."

    intensity = intervention.intensity
    side_effect = intervention.side_effect_factor
    habitat = state.N[:, GROUP_HABITAT]
    biodiversity = state.N[:, GROUP_BIODIVERSITY]
    human_pressure = state.N[:, GROUP_HUMAN_PRESSURE]
    uncertainty_proxy = state.V.mean(axis=(1, 2))

    if intervention.type == "introduce_species":
        biodiversity += 0.05 * intensity
        habitat -= 0.02 * intensity * side_effect
        uncertainty_proxy += 0.012 * intensity * side_effect
        cost = 1.2 * intervention.cost_factor * intensity
        note = "Species introduction shifted food-web dynamics."
    elif intervention.type == "climate_shock":
        habitat -= 0.1 * intensity
        biodiversity -= 0.08 * intensity
        human_pressure += 0.03 * intensity * side_effect
        uncertainty_proxy += 0.02 * intensity
        cost = 2.0 * intervention.cost_factor * intensity
        note = "Climate shock reduced habitat suitability and biodiversity."
    elif intervention.type == "coastal_salinity":
        habitat -= 0.07 * intensity
        human_pressure += 0.05 * intensity
        biodiversity -= 0.03 * intensity * side_effect
        uncertainty_proxy += 0.015 * intensity * side_effect
        cost = 1.7 * intervention.cost_factor * intensity
        note = "Salinity increased agricultural stress and human pressure."
    elif intervention.type == "migration_push":
        human_pressure += 0.12 * intensity
        habitat -= 0.04 * intensity
        biodiversity -= 0.02 * intensity * side_effect
        uncertainty_proxy += 0.014 * intensity * side_effect
        cost = 1.5 * intervention.cost_factor * intensity
        note = "Migration increased land-use pressure."
    elif intervention.type == "quarantine":
        biodiversity += 0.02 * intensity
        habitat += 0.01 * intensity
        human_pressure += -0.05 * intensity + 0.02 * intensity * side_effect
        uncertainty_proxy += 0.005 * intensity * side_effect
        cost = 1.4 * intervention.cost_factor * intensity
        note = "Quarantine reduced spread pressure with local socio-economic side effects."
    elif intervention.type == "restoration":
        habitat += 0.09 * intensity
        biodiversity += 0.06 * intensity
        human_pressure -= 0.05 * intensity
        uncertainty_proxy += (0.004 * side_effect - 0.012 * (1.0 - side_effect)) * intensity
        cost = 2.3 * intervention.cost_factor * intensity
        note = "Restoration improved habitat and biodiversity with implementation costs."
    elif intervention.type == "corridor_open":
        biodiversity += 0.06 * intensity
        habitat += 0.02 * intensity
        human_pressure += 0.02 * intensity * side_effect
        uncertainty_proxy += 0.006 * intensity * side_effect
        cost = 1.3 * intervention.cost_factor * intensity
        note = "Opened ecological corridor increased connectivity and movement."
    elif intervention.type == "corridor_close":
        biodiversity -= 0.04 * intensity
        habitat += 0.01 * intensity
        human_pressure -= 0.03 * intensity
        uncertainty_proxy += 0.007 * intensity * side_effect
        cost = 1.1 * intervention.cost_factor * intensity
        note = "Closed corridor reduced pressure but weakened ecological connectivity."
    elif intervention.type == "bio_control":
        biodiversity += 0.04 * intensity
        habitat += 0.03 * intensity
        human_pressure += 0.01 * intensity * side_effect
        uncertainty_proxy += 0.009 * intensity * side_effect
        cost = 1.8 * intervention.cost_factor * intensity
        note = "Biological control stabilized invasive pressure with monitoring overhead."
    else:
        return 0.0, False, "No intervention applied."

    np.clip(uncertainty_proxy, 0.0, 1.0, out=uncertainty_proxy)
    state.V[:] = uncertainty_proxy[:, None, None]
    state.clamp_()
    return float(cost), True, note


def step(
    state: SimulationState,
    env: dict[str, np.ndarray | float | str],
    grid: Grid,
    params: dict[str, float],
    rng: np.random.Generator,
    interventions: list[Intervention],
    step_index: int,
) -> tuple[SimulationState, float, int, list[str]]:
    apply_demography(state=state, env=env, params=params)
    apply_dispersal(state=state, grid=grid, params=params)
    apply_adaptation(state=state, env=env, params=params, rng=rng)
    _apply_ecological_feedback(state=state)

    total_cost = 0.0
    applied_count = 0
    notes: list[str] = []
    for intervention in interventions:
        cost, applied, note = _apply_intervention(state=state, intervention=intervention, step_index=step_index)
        if applied:
            total_cost += cost
            applied_count += 1
            notes.append(note)

    state.clamp_()
    return state, float(total_cost), applied_count, notes

