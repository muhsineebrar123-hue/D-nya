from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from world_twin.api.container import build_container
from world_twin.models.state import (
    CompareRequest,
    CompareResult,
    CounterfactualRequest,
    CounterfactualResult,
    DataGapResult,
    IngestRequest,
    IngestResponse,
    ScenarioRequest,
    ScenarioResult,
    ScenarioTimelineResult,
)

app = FastAPI(title="3B Dunya Ikizi API", version="0.1.0")
container = build_container()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/simulate/run", response_model=ScenarioResult)
def simulate_run(request: ScenarioRequest) -> ScenarioResult:
    return container.simulation_engine.run(request)


@app.post("/simulate/timeline", response_model=ScenarioTimelineResult)
def simulate_timeline(request: ScenarioRequest) -> ScenarioTimelineResult:
    return container.simulation_engine.run_timeline(request)


@app.post("/simulate/counterfactual", response_model=CounterfactualResult)
def simulate_counterfactual(request: CounterfactualRequest) -> CounterfactualResult:
    return container.simulation_engine.run_counterfactual(request)


@app.post("/simulate/compare", response_model=CompareResult)
def simulate_compare(request: CompareRequest) -> CompareResult:
    return container.simulation_engine.compare(request)


@app.post("/simulate/data-gaps", response_model=DataGapResult)
def simulate_data_gaps(request: ScenarioRequest) -> DataGapResult:
    return container.simulation_engine.recommend_data_collection(request)


@app.get("/data/sources")
def data_sources() -> dict[str, list[str]]:
    return {"sources": ["gbif", "worldcover", "era5"]}


@app.post("/data/ingest", response_model=IngestResponse)
def data_ingest(request: IngestRequest) -> IngestResponse:
    return container.ingest_manager.run(request)
