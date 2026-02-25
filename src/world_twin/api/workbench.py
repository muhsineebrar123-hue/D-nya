from __future__ import annotations

from fastapi import APIRouter, HTTPException

from world_twin.jobs.models import (
    WorkbenchAlgorithmSchemaResponse,
    WorkbenchAlgorithmSummary,
    WorkbenchJobCreateRequest,
    WorkbenchJobLogResponse,
    WorkbenchJobRecord,
)
from world_twin.jobs.runner import JobRunner
from world_twin.jobs.store import JobStore
from world_twin.processing.registry import AlgorithmRegistry
from world_twin.twin_engine.engine import TwinEngine


def create_workbench_router(*, twin_engine: TwinEngine) -> APIRouter:
    router = APIRouter(prefix="/workbench", tags=["workbench"])
    registry = AlgorithmRegistry()
    store = JobStore()
    runner = JobRunner(store=store, registry=registry, twin_engine=twin_engine)

    @router.get("/algorithms", response_model=list[WorkbenchAlgorithmSummary])
    def list_algorithms() -> list[WorkbenchAlgorithmSummary]:
        return [
            WorkbenchAlgorithmSummary(
                id=item.id,
                name=item.name,
                tags=list(item.tags),
                description=item.description,
            )
            for item in registry.list_algorithms()
        ]

    @router.get("/algorithms/{algorithm_id}/schema", response_model=WorkbenchAlgorithmSchemaResponse)
    def get_algorithm_schema(algorithm_id: str) -> WorkbenchAlgorithmSchemaResponse:
        try:
            schema = registry.get_schema(algorithm_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Algorithm not found: {algorithm_id}") from exc
        return WorkbenchAlgorithmSchemaResponse(algorithm_id=algorithm_id, definition=schema)

    @router.post("/jobs", response_model=WorkbenchJobRecord)
    def create_job(request: WorkbenchJobCreateRequest) -> WorkbenchJobRecord:
        try:
            return runner.submit(request)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/jobs", response_model=list[WorkbenchJobRecord])
    def list_jobs(outputs_root: str = "outputs") -> list[WorkbenchJobRecord]:
        return runner.list(outputs_root=outputs_root)

    @router.get("/jobs/{job_id}", response_model=WorkbenchJobRecord)
    def get_job(job_id: str, outputs_root: str = "outputs") -> WorkbenchJobRecord:
        try:
            return runner.get(job_id=job_id, outputs_root=outputs_root)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @router.get("/jobs/{job_id}/logs", response_model=WorkbenchJobLogResponse)
    def get_job_logs(job_id: str, outputs_root: str = "outputs") -> WorkbenchJobLogResponse:
        try:
            runner.get(job_id=job_id, outputs_root=outputs_root)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return WorkbenchJobLogResponse(job_id=job_id, log=runner.logs(job_id=job_id, outputs_root=outputs_root))

    @router.post("/jobs/{job_id}/cancel", response_model=WorkbenchJobRecord)
    def cancel_job(job_id: str, outputs_root: str = "outputs") -> WorkbenchJobRecord:
        try:
            return runner.cancel(job_id=job_id, outputs_root=outputs_root)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    return router
