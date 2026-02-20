from __future__ import annotations

import numpy as np

from world_twin.models.state import Intervention


def apply_intervention(
    habitat: np.ndarray,
    biodiversity: np.ndarray,
    human_pressure: np.ndarray,
    uncertainty: np.ndarray,
    intervention: Intervention,
    step: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, float, bool, str]:
    start = intervention.start_step
    end_exclusive = intervention.start_step + intervention.duration_steps
    if step < start:
        return habitat, biodiversity, human_pressure, uncertainty, 0.0, False, "Intervention not started yet."
    if step >= end_exclusive:
        return habitat, biodiversity, human_pressure, uncertainty, 0.0, False, "Intervention window closed."

    intensity = intervention.intensity
    side_effect = intervention.side_effect_factor

    if intensity <= 0.0:
        return habitat, biodiversity, human_pressure, uncertainty, 0.0, False, "Zero-intensity intervention."

    if intervention.type == "introduce_species":
        biodiversity = np.clip(biodiversity + 0.05 * intensity, 0.0, 1.0)
        habitat = np.clip(habitat - 0.02 * intensity * side_effect, 0.0, 1.0)
        uncertainty = np.clip(uncertainty + 0.012 * intensity * side_effect, 0.0, 1.0)
        cost = 1.2 * intervention.cost_factor * intensity
        return (
            habitat,
            biodiversity,
            human_pressure,
            uncertainty,
            float(cost),
            True,
            "Species introduction shifted food-web dynamics.",
        )

    if intervention.type == "climate_shock":
        habitat = np.clip(habitat - 0.1 * intensity, 0.0, 1.0)
        biodiversity = np.clip(biodiversity - 0.08 * intensity, 0.0, 1.0)
        human_pressure = np.clip(human_pressure + 0.03 * intensity * side_effect, 0.0, 1.0)
        uncertainty = np.clip(uncertainty + 0.02 * intensity, 0.0, 1.0)
        cost = 2.0 * intervention.cost_factor * intensity
        return (
            habitat,
            biodiversity,
            human_pressure,
            uncertainty,
            float(cost),
            True,
            "Climate shock reduced habitat suitability and biodiversity.",
        )

    if intervention.type == "coastal_salinity":
        habitat = np.clip(habitat - 0.07 * intensity, 0.0, 1.0)
        human_pressure = np.clip(human_pressure + 0.05 * intensity, 0.0, 1.0)
        biodiversity = np.clip(biodiversity - 0.03 * intensity * side_effect, 0.0, 1.0)
        uncertainty = np.clip(uncertainty + 0.015 * intensity * side_effect, 0.0, 1.0)
        cost = 1.7 * intervention.cost_factor * intensity
        return (
            habitat,
            biodiversity,
            human_pressure,
            uncertainty,
            float(cost),
            True,
            "Salinity increased agricultural stress and human pressure.",
        )

    if intervention.type == "migration_push":
        human_pressure = np.clip(human_pressure + 0.12 * intensity, 0.0, 1.0)
        habitat = np.clip(habitat - 0.04 * intensity, 0.0, 1.0)
        biodiversity = np.clip(biodiversity - 0.02 * intensity * side_effect, 0.0, 1.0)
        uncertainty = np.clip(uncertainty + 0.014 * intensity * side_effect, 0.0, 1.0)
        cost = 1.5 * intervention.cost_factor * intensity
        return (
            habitat,
            biodiversity,
            human_pressure,
            uncertainty,
            float(cost),
            True,
            "Migration increased land-use pressure.",
        )

    if intervention.type == "quarantine":
        biodiversity = np.clip(biodiversity + 0.02 * intensity, 0.0, 1.0)
        habitat = np.clip(habitat + 0.01 * intensity, 0.0, 1.0)
        human_pressure = np.clip(human_pressure - 0.05 * intensity + 0.02 * intensity * side_effect, 0.0, 1.0)
        uncertainty = np.clip(uncertainty + 0.005 * intensity * side_effect, 0.0, 1.0)
        cost = 1.4 * intervention.cost_factor * intensity
        return (
            habitat,
            biodiversity,
            human_pressure,
            uncertainty,
            float(cost),
            True,
            "Quarantine reduced spread pressure with local socio-economic side effects.",
        )

    if intervention.type == "restoration":
        habitat = np.clip(habitat + 0.09 * intensity, 0.0, 1.0)
        biodiversity = np.clip(biodiversity + 0.06 * intensity, 0.0, 1.0)
        human_pressure = np.clip(human_pressure - 0.05 * intensity, 0.0, 1.0)
        uncertainty = np.clip(
            uncertainty + (0.004 * side_effect - 0.012 * (1.0 - side_effect)) * intensity,
            0.0,
            1.0,
        )
        cost = 2.3 * intervention.cost_factor * intensity
        return (
            habitat,
            biodiversity,
            human_pressure,
            uncertainty,
            float(cost),
            True,
            "Restoration improved habitat and biodiversity with implementation costs.",
        )

    if intervention.type == "corridor_open":
        biodiversity = np.clip(biodiversity + 0.06 * intensity, 0.0, 1.0)
        habitat = np.clip(habitat + 0.02 * intensity, 0.0, 1.0)
        human_pressure = np.clip(human_pressure + 0.02 * intensity * side_effect, 0.0, 1.0)
        uncertainty = np.clip(uncertainty + 0.006 * intensity * side_effect, 0.0, 1.0)
        cost = 1.3 * intervention.cost_factor * intensity
        return (
            habitat,
            biodiversity,
            human_pressure,
            uncertainty,
            float(cost),
            True,
            "Opened ecological corridor increased connectivity and movement.",
        )

    if intervention.type == "corridor_close":
        biodiversity = np.clip(biodiversity - 0.04 * intensity, 0.0, 1.0)
        habitat = np.clip(habitat + 0.01 * intensity, 0.0, 1.0)
        human_pressure = np.clip(human_pressure - 0.03 * intensity, 0.0, 1.0)
        uncertainty = np.clip(uncertainty + 0.007 * intensity * side_effect, 0.0, 1.0)
        cost = 1.1 * intervention.cost_factor * intensity
        return (
            habitat,
            biodiversity,
            human_pressure,
            uncertainty,
            float(cost),
            True,
            "Closed corridor reduced pressure but weakened ecological connectivity.",
        )

    if intervention.type == "bio_control":
        biodiversity = np.clip(biodiversity + 0.04 * intensity, 0.0, 1.0)
        habitat = np.clip(habitat + 0.03 * intensity, 0.0, 1.0)
        human_pressure = np.clip(human_pressure + 0.01 * intensity * side_effect, 0.0, 1.0)
        uncertainty = np.clip(uncertainty + 0.009 * intensity * side_effect, 0.0, 1.0)
        cost = 1.8 * intervention.cost_factor * intensity
        return (
            habitat,
            biodiversity,
            human_pressure,
            uncertainty,
            float(cost),
            True,
            "Biological control stabilized invasive pressure with monitoring overhead.",
        )

    return habitat, biodiversity, human_pressure, uncertainty, 0.0, False, "No intervention applied."


def apply_ecological_feedback(
    habitat: np.ndarray,
    biodiversity: np.ndarray,
    human_pressure: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    # Habitat loss raises pressure, pressure suppresses biodiversity, biodiversity stabilizes habitat.
    habitat_gain = 0.015 * biodiversity - 0.02 * human_pressure
    biodiversity_shift = 0.02 * habitat - 0.03 * human_pressure
    pressure_shift = 0.02 * (1.0 - habitat) + 0.01 * (1.0 - biodiversity)

    habitat = np.clip(habitat + habitat_gain, 0.0, 1.0)
    biodiversity = np.clip(biodiversity + biodiversity_shift, 0.0, 1.0)
    human_pressure = np.clip(human_pressure + pressure_shift, 0.0, 1.0)
    return habitat, biodiversity, human_pressure
