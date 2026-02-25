from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ArtifactPaths:
    root: str
    features_json: str
    fields_zarr: str
    fields_index_json: str
    qa_json: str
    manifest_json: str
    checksums_json: str
    run_log: str


class ArtifactStore:
    def __init__(self, outputs_root: str = "outputs") -> None:
        self.outputs_root = outputs_root

    def run_paths(self, run_id: str) -> ArtifactPaths:
        root = os.path.join(self.outputs_root, "runs", run_id)
        return ArtifactPaths(
            root=root,
            features_json=os.path.join(root, "features.json"),
            fields_zarr=os.path.join(root, "fields.zarr"),
            fields_index_json=os.path.join(root, "fields_index.json"),
            qa_json=os.path.join(root, "qa.json"),
            manifest_json=os.path.join(root, "manifest.json"),
            checksums_json=os.path.join(root, "checksums.json"),
            run_log=os.path.join(root, "logs", "run.log"),
        )

    def ensure_dirs(self, paths: ArtifactPaths) -> None:
        Path(paths.root).mkdir(parents=True, exist_ok=True)
        Path(paths.run_log).parent.mkdir(parents=True, exist_ok=True)

    def volume_store_path(self, run_id: str) -> Path:
        return Path(self.run_paths(run_id).fields_zarr)

    def volume_index_path(self, run_id: str) -> Path:
        return Path(self.run_paths(run_id).fields_index_json)

    def atomic_write_text(self, path: str, text: str) -> None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=str(target.parent),
            prefix=".tmp_",
            delete=False,
        ) as tmp_file:
            tmp_file.write(text)
            tmp_file.write("\n")
            tmp_name = tmp_file.name
        Path(tmp_name).replace(target)
