from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from typing import Any
from uuid import uuid4

from world_twin.jobs.models import WorkbenchJobCreateRequest, WorkbenchJobRecord, utc_now_iso
from world_twin.jobs.store import JobStore
from world_twin.processing.context import ProcessingContext
from world_twin.processing.registry import AlgorithmRegistry
from world_twin.twin_engine.engine import TwinEngine


class JobCanceledError(RuntimeError):
    pass


class JobRunner:
    def __init__(
        self,
        *,
        store: JobStore,
        registry: AlgorithmRegistry,
        twin_engine: TwinEngine,
        max_workers: int = 2,
    ) -> None:
        self._store = store
        self._registry = registry
        self._twin_engine = twin_engine
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="world-twin-job")
        self._futures: dict[str, Any] = {}
        self._cancel_requested: set[str] = set()
        self._lock = Lock()

    def _update_record(
        self,
        *,
        job_id: str,
        outputs_root: str,
        updates: dict[str, Any],
        log_line: str | None = None,
    ) -> WorkbenchJobRecord:
        with self._lock:
            current = self._store.get_record(job_id, outputs_root)
            updated = current.model_copy(update=updates)
            self._store.save_record(updated)
        if log_line:
            self._store.append_log(job_id, outputs_root, f"[{utc_now_iso()}] {log_line}")
        return updated

    def _is_cancel_requested(self, job_id: str) -> bool:
        with self._lock:
            return job_id in self._cancel_requested

    def submit(self, request: WorkbenchJobCreateRequest) -> WorkbenchJobRecord:
        try:
            self._registry.get_algorithm(request.algorithm_id)
        except KeyError as exc:
            raise ValueError(f"Unknown algorithm: {request.algorithm_id}") from exc

        job_id = uuid4().hex[:16]
        now = utc_now_iso()
        roi = request.roi.model_dump(mode="json") if request.roi is not None else None
        record = WorkbenchJobRecord(
            job_id=job_id,
            algorithm_id=request.algorithm_id,
            status="queued",
            created_at=now,
            progress=0.0,
            message="Queued",
            compute_profile=request.compute_profile,
            outputs_root=request.outputs_root,
            roi=roi,
            params=request.params,
            log_path=self._store.log_path_string(job_id, request.outputs_root),
        )
        self._store.save_record(record)
        self._store.append_log(job_id, request.outputs_root, f"[{now}] queued")
        future = self._executor.submit(self._run_job, job_id, request)
        with self._lock:
            self._futures[job_id] = future
        return record

    def cancel(self, *, job_id: str, outputs_root: str) -> WorkbenchJobRecord:
        current = self._store.get_record(job_id, outputs_root)
        if current.status in {"done", "failed", "canceled"}:
            return current

        with self._lock:
            self._cancel_requested.add(job_id)
            future = self._futures.get(job_id)
            canceled_in_queue = bool(future.cancel()) if future is not None else False
            if canceled_in_queue:
                self._futures.pop(job_id, None)

        if canceled_in_queue:
            return self._update_record(
                job_id=job_id,
                outputs_root=outputs_root,
                updates={
                    "status": "canceled",
                    "finished_at": utc_now_iso(),
                    "progress": 1.0,
                    "message": "Canceled",
                    "error": None,
                },
                log_line="canceled before start",
            )

        return self._update_record(
            job_id=job_id,
            outputs_root=outputs_root,
            updates={
                "status": "canceled",
                "message": "Cancel requested",
                "error": None,
            },
            log_line="cancel requested",
        )

    def _run_job(self, job_id: str, request: WorkbenchJobCreateRequest) -> None:
        if self._is_cancel_requested(job_id):
            self._update_record(
                job_id=job_id,
                outputs_root=request.outputs_root,
                updates={
                    "status": "canceled",
                    "finished_at": utc_now_iso(),
                    "progress": 1.0,
                    "message": "Canceled",
                    "error": None,
                },
                log_line="canceled before run",
            )
            return

        self._update_record(
            job_id=job_id,
            outputs_root=request.outputs_root,
            updates={
                "status": "running",
                "started_at": utc_now_iso(),
                "progress": 0.05,
                "message": "Running",
            },
            log_line="running",
        )

        def _log(message: str) -> None:
            if self._is_cancel_requested(job_id):
                raise JobCanceledError("Job canceled by user.")
            self._store.append_log(job_id, request.outputs_root, f"[{utc_now_iso()}] {message}")

        def _set_progress(progress: float, message: str) -> None:
            if self._is_cancel_requested(job_id):
                raise JobCanceledError("Job canceled by user.")
            bounded = max(0.0, min(1.0, float(progress)))
            self._update_record(
                job_id=job_id,
                outputs_root=request.outputs_root,
                updates={"progress": bounded, "message": message},
                log_line=f"progress={bounded:.2f} {message}",
            )

        try:
            algorithm = self._registry.get_algorithm(request.algorithm_id)
            result = algorithm.run(
                ProcessingContext(
                    job_id=job_id,
                    params=request.params,
                    roi=request.roi,
                    compute_profile=request.compute_profile,
                    outputs_root=request.outputs_root,
                    twin_engine=self._twin_engine,
                    log=_log,
                    set_progress=_set_progress,
                )
            )
            if self._is_cancel_requested(job_id):
                raise JobCanceledError("Job canceled by user.")
            self._update_record(
                job_id=job_id,
                outputs_root=request.outputs_root,
                updates={
                    "status": "done",
                    "finished_at": utc_now_iso(),
                    "progress": 1.0,
                    "message": "Done",
                    "result": result,
                    "error": None,
                },
                log_line="done",
            )
        except JobCanceledError:
            self._update_record(
                job_id=job_id,
                outputs_root=request.outputs_root,
                updates={
                    "status": "canceled",
                    "finished_at": utc_now_iso(),
                    "progress": 1.0,
                    "message": "Canceled",
                    "error": None,
                },
                log_line="canceled",
            )
        except Exception as exc:  # noqa: BLE001
            self._update_record(
                job_id=job_id,
                outputs_root=request.outputs_root,
                updates={
                    "status": "failed",
                    "finished_at": utc_now_iso(),
                    "progress": 1.0,
                    "message": "Failed",
                    "error": str(exc),
                },
                log_line=f"failed: {exc}",
            )
        finally:
            with self._lock:
                self._futures.pop(job_id, None)
                self._cancel_requested.discard(job_id)

    def get(self, *, job_id: str, outputs_root: str) -> WorkbenchJobRecord:
        return self._store.get_record(job_id, outputs_root)

    def list(self, *, outputs_root: str) -> list[WorkbenchJobRecord]:
        return self._store.list_records(outputs_root)

    def logs(self, *, job_id: str, outputs_root: str) -> str:
        return self._store.read_log(job_id, outputs_root)
