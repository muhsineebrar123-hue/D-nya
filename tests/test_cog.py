from __future__ import annotations

import builtins
import json
from pathlib import Path

import pytest

from world_twin.data_pipeline.cog import export_feature_layers_as_cog


def _write_features(path: Path) -> None:
    payload = {
        "run_id": "r1",
        "generated_at": "2026-02-20T00:00:00Z",
        "cells": [
            {
                "cell_id": "N10_E020",
                "habitat_suitability": 0.6,
                "biodiversity_index": 0.4,
                "human_pressure": 0.3,
                "uncertainty": 0.2,
            }
        ],
    }
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_export_feature_layers_as_cog_skips_when_dependency_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    features_path = tmp_path / "features.json"
    _write_features(features_path)

    real_import = builtins.__import__

    def fake_import(
        name: str,
        globals: dict | None = None,
        locals: dict | None = None,
        fromlist: tuple = (),
        level: int = 0,
    ):  # type: ignore[override]
        if name == "rasterio":
            raise ModuleNotFoundError("No module named 'rasterio'", name="rasterio")
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    result = export_feature_layers_as_cog(
        run_id="r1",
        processed_features_file=features_path,
        output_root=tmp_path / "rasters",
        strict=False,
    )
    assert result.skipped is True
    assert result.cog_files == []
    assert result.reason and "rasterio" in result.reason


def test_export_feature_layers_as_cog_strict_raises_when_dependency_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    features_path = tmp_path / "features.json"
    _write_features(features_path)

    real_import = builtins.__import__

    def fake_import(
        name: str,
        globals: dict | None = None,
        locals: dict | None = None,
        fromlist: tuple = (),
        level: int = 0,
    ):  # type: ignore[override]
        if name == "rasterio":
            raise ModuleNotFoundError("No module named 'rasterio'", name="rasterio")
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(ModuleNotFoundError):
        export_feature_layers_as_cog(
            run_id="r1",
            processed_features_file=features_path,
            output_root=tmp_path / "rasters",
            strict=True,
        )
