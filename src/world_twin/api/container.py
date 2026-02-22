from __future__ import annotations

from dataclasses import dataclass

from world_twin.data_pipeline.connectors import IngestManager
from world_twin.simulation.engine import SimulationEngine
from world_twin.twin_engine.engine import TwinEngine


@dataclass
class AppContainer:
    simulation_engine: SimulationEngine
    twin_engine: TwinEngine
    ingest_manager: IngestManager


def build_container() -> AppContainer:
    simulation_engine = SimulationEngine()
    return AppContainer(
        simulation_engine=simulation_engine,
        twin_engine=TwinEngine(simulation_engine=simulation_engine),
        ingest_manager=IngestManager(),
    )
