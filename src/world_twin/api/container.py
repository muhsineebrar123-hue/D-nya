from __future__ import annotations

from dataclasses import dataclass

from world_twin.data_pipeline.connectors import IngestManager
from world_twin.simulation.engine import SimulationEngine


@dataclass
class AppContainer:
    simulation_engine: SimulationEngine
    ingest_manager: IngestManager


def build_container() -> AppContainer:
    return AppContainer(
        simulation_engine=SimulationEngine(),
        ingest_manager=IngestManager(),
    )
