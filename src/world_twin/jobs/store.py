from __future__ import annotations

import json
from pathlib import Path
from threading import Lock

from world_twin.jobs.models import WorkbenchJobRecord


class JobStore:
    def __init__(self) -> None:
        self._lock = Lock()

    @staticmethod
    def _jobs_dir(outputs_root: str) -> Path:
        return Path(outputs_root) / "jobs"

    def _ensure_jobs_dir(self, outputs_root: str) -> Path:
        jobs_dir = self._jobs_dir(outputs_root)
        jobs_dir.mkdir(parents=True, exist_ok=True)
        return jobs_dir

    def _record_path(self, job_id: str, outputs_root: str) -> Path:
        return self._jobs_dir(outputs_root) / f"{job_id}.json"

    def _log_path(self, job_id: str, outputs_root: str) -> Path:
        return self._jobs_dir(outputs_root) / f"{job_id}.log"

    def save_record(self, record: WorkbenchJobRecord) -> None:
        with self._lock:
            self._ensure_jobs_dir(record.outputs_root)
            path = self._record_path(record.job_id, record.outputs_root)
            temp_path = path.with_suffix(f"{path.suffix}.tmp")
            temp_path.write_text(record.model_dump_json(indent=2), encoding="utf-8")
            temp_path.replace(path)

    def get_record(self, job_id: str, outputs_root: str) -> WorkbenchJobRecord:
        with self._lock:
            path = self._record_path(job_id, outputs_root)
            if not path.exists():
                raise FileNotFoundError(f"Job not found: {job_id}")
            payload = json.loads(path.read_text(encoding="utf-8"))
            return WorkbenchJobRecord.model_validate(payload)

    def list_records(self, outputs_root: str) -> list[WorkbenchJobRecord]:
        with self._lock:
            jobs_dir = self._jobs_dir(outputs_root)
            if not jobs_dir.exists():
                return []
            records: list[WorkbenchJobRecord] = []
            for path in sorted(jobs_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
                payload = json.loads(path.read_text(encoding="utf-8"))
                records.append(WorkbenchJobRecord.model_validate(payload))
            return records

    def append_log(self, job_id: str, outputs_root: str, line: str) -> None:
        with self._lock:
            self._ensure_jobs_dir(outputs_root)
            log_path = self._log_path(job_id, outputs_root)
            with log_path.open("a", encoding="utf-8") as handle:
                handle.write(line.rstrip("\n"))
                handle.write("\n")

    def read_log(self, job_id: str, outputs_root: str) -> str:
        with self._lock:
            log_path = self._log_path(job_id, outputs_root)
            if not log_path.exists():
                return ""
            return log_path.read_text(encoding="utf-8")

    def log_path_string(self, job_id: str, outputs_root: str) -> str:
        self._ensure_jobs_dir(outputs_root)
        return self._log_path(job_id, outputs_root).as_posix()
