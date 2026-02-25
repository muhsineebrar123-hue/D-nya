from __future__ import annotations

from typing import Iterator

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from world_twin.api.container import build_container
from world_twin.api.workbench import create_workbench_router
from world_twin.models.state import (
    AdaptiveRiskRequest,
    AdaptiveRiskResult,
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
    VolumeCubeResponse,
    VolumeFieldResponse,
    VolumeProfileResponse,
    TwinRunRequest,
    TwinRunResponse,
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
app.include_router(create_workbench_router(twin_engine=container.twin_engine))


def _iter_chunks(payload: bytes, chunk_bytes: int) -> Iterator[bytes]:
    view = memoryview(payload)
    for start in range(0, len(payload), chunk_bytes):
        yield bytes(view[start : start + chunk_bytes])


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/simulate/run", response_model=ScenarioResult)
def simulate_run(request: ScenarioRequest) -> ScenarioResult:
    return container.simulation_engine.run_with_artifacts(request)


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


@app.post("/simulate/adaptive-risk", response_model=AdaptiveRiskResult)
def simulate_adaptive_risk(request: AdaptiveRiskRequest) -> AdaptiveRiskResult:
    return container.simulation_engine.assess_adaptive_risk(request)


@app.get("/data/sources")
def data_sources() -> dict[str, list[str]]:
    return {"sources": ["gbif", "worldcover", "era5"]}


@app.post("/data/ingest", response_model=IngestResponse)
def data_ingest(request: IngestRequest) -> IngestResponse:
    return container.ingest_manager.run(request)


@app.post("/twin/run", response_model=TwinRunResponse)
def twin_run(request: TwinRunRequest) -> TwinRunResponse:
    try:
        return container.twin_engine.run_cycle(request)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/runs", response_model=TwinRunResponse)
def create_run(request: TwinRunRequest) -> TwinRunResponse:
    return twin_run(request)


@app.get("/runs/{run_id}")
def get_run(run_id: str, outputs_root: str = "outputs") -> dict:
    try:
        return container.twin_engine.get_run_manifest(run_id=run_id, outputs_root=outputs_root)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/volume/field", response_model=VolumeFieldResponse)
def volume_field(
    run_id: str,
    field: str,
    t: int = 0,
    z: int = 0,
    y_stride: int = 1,
    x_stride: int = 1,
    outputs_root: str = "outputs",
) -> VolumeFieldResponse:
    try:
        return container.twin_engine.get_volume_field(
            run_id=run_id,
            field=field,
            t=t,
            z=z,
            y_stride=y_stride,
            x_stride=x_stride,
            outputs_root=outputs_root,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/volume/profile", response_model=VolumeProfileResponse)
def volume_profile(
    run_id: str,
    field: str,
    t: int = 0,
    y: int = 0,
    x: int = 0,
    lat: float | None = None,
    lon: float | None = None,
    z_stride: int = 1,
    outputs_root: str = "outputs",
) -> VolumeProfileResponse:
    try:
        return container.twin_engine.get_volume_profile(
            run_id=run_id,
            field=field,
            t=t,
            y=y,
            x=x,
            lat=lat,
            lon=lon,
            z_stride=z_stride,
            outputs_root=outputs_root,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/volume/cube", response_model=VolumeCubeResponse)
def volume_cube(
    run_id: str,
    field: str,
    t_start: int = 0,
    t_stop: int | None = None,
    z_start: int = 0,
    z_stop: int | None = None,
    y_start: int = 0,
    y_stop: int | None = None,
    x_start: int = 0,
    x_stop: int | None = None,
    lat: float | None = None,
    lon: float | None = None,
    radius: int | None = None,
    t_stride: int = 1,
    z_stride: int = 1,
    y_stride: int = 1,
    x_stride: int = 1,
    max_values: int = 200_000,
    outputs_root: str = "outputs",
) -> VolumeCubeResponse:
    try:
        return container.twin_engine.get_volume_cube(
            run_id=run_id,
            field=field,
            t_start=t_start,
            t_stop=t_stop,
            z_start=z_start,
            z_stop=z_stop,
            y_start=y_start,
            y_stop=y_stop,
            x_start=x_start,
            x_stop=x_stop,
            lat=lat,
            lon=lon,
            radius=radius,
            t_stride=t_stride,
            z_stride=z_stride,
            y_stride=y_stride,
            x_stride=x_stride,
            max_values=max_values,
            outputs_root=outputs_root,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/volume/cube/binary")
def volume_cube_binary(
    run_id: str,
    field: str,
    t_start: int = 0,
    t_stop: int | None = None,
    z_start: int = 0,
    z_stop: int | None = None,
    y_start: int = 0,
    y_stop: int | None = None,
    x_start: int = 0,
    x_stop: int | None = None,
    lat: float | None = None,
    lon: float | None = None,
    radius: int | None = None,
    t_stride: int = 1,
    z_stride: int = 1,
    y_stride: int = 1,
    x_stride: int = 1,
    max_values: int = 200_000,
    binary_format: str = "npz",
    value_dtype: str = "float32",
    quantization: str = "none",
    compression: str = "none",
    chunk_bytes: int = 1_048_576,
    outputs_root: str = "outputs",
) -> StreamingResponse:
    try:
        if chunk_bytes <= 0:
            raise ValueError("chunk_bytes must be > 0.")

        payload, filename, meta_headers = container.twin_engine.get_volume_cube_binary(
            run_id=run_id,
            field=field,
            t_start=t_start,
            t_stop=t_stop,
            z_start=z_start,
            z_stop=z_stop,
            y_start=y_start,
            y_stop=y_stop,
            x_start=x_start,
            x_stop=x_stop,
            lat=lat,
            lon=lon,
            radius=radius,
            t_stride=t_stride,
            z_stride=z_stride,
            y_stride=y_stride,
            x_stride=x_stride,
            max_values=max_values,
            binary_format=binary_format,
            value_dtype=value_dtype,
            quantization=quantization,
            compression=compression,
            outputs_root=outputs_root,
        )
        response = StreamingResponse(
            _iter_chunks(payload, chunk_bytes=chunk_bytes),
            media_type="application/octet-stream",
        )
        response.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
        response.headers["X-Volume-Chunk-Bytes"] = str(chunk_bytes)
        for key, value in meta_headers.items():
            response.headers[key] = value
        if meta_headers.get("x-volume-compression") == "gzip":
            response.headers["Content-Encoding"] = "gzip"
        return response
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
