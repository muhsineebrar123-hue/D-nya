#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _count(values: Any) -> int:
    if isinstance(values, list):
        return len(values)
    return 0


def build_report(manifest: dict[str, Any], manifest_path: Path) -> dict[str, Any]:
    hashes = manifest.get("hashes", {})
    outputs = manifest.get("outputs", {})
    inputs = manifest.get("inputs", {})
    metrics = manifest.get("metrics", {})

    return {
        "report_generated_at": datetime.now(timezone.utc).isoformat(),
        "run_id": manifest.get("run_id"),
        "manifest_path": manifest_path.as_posix(),
        "generated_at": manifest.get("generated_at"),
        "engine_version": hashes.get("engine_version"),
        "hashes": {
            "raw_dataset_hash": hashes.get("raw_dataset_hash"),
            "processed_features_hash": hashes.get("processed_features_hash"),
            "config_hash": hashes.get("config_hash"),
        },
        "inputs": {
            "raw_run_dir": inputs.get("raw_run_dir"),
            "scenario_spec": inputs.get("scenario_spec"),
            "intervention_catalog": inputs.get("intervention_catalog"),
        },
        "output_counts": {
            "stac_items": _count(outputs.get("stac_items")),
            "rasters": _count(outputs.get("rasters")),
            "reports": _count(outputs.get("reports")),
        },
        "outputs": {
            "processed_features_file": outputs.get("processed_features_file"),
            "stac_items": outputs.get("stac_items", []),
            "rasters": outputs.get("rasters", []),
            "reports": outputs.get("reports", []),
        },
        "metrics": metrics,
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Run Report",
        "",
        f"- run_id: `{report.get('run_id')}`",
        f"- manifest_path: `{report.get('manifest_path')}`",
        f"- generated_at: `{report.get('generated_at')}`",
        f"- report_generated_at: `{report.get('report_generated_at')}`",
        f"- engine_version: `{report.get('engine_version')}`",
        "",
        "## Hash Chain",
        f"- raw_dataset_hash: `{report['hashes'].get('raw_dataset_hash')}`",
        f"- processed_features_hash: `{report['hashes'].get('processed_features_hash')}`",
        f"- config_hash: `{report['hashes'].get('config_hash')}`",
        "",
        "## Inputs",
        f"- raw_run_dir: `{report['inputs'].get('raw_run_dir')}`",
        f"- scenario_spec: `{report['inputs'].get('scenario_spec')}`",
        f"- intervention_catalog: `{report['inputs'].get('intervention_catalog')}`",
        "",
        "## Output Counts",
        f"- stac_items: `{report['output_counts'].get('stac_items')}`",
        f"- rasters: `{report['output_counts'].get('rasters')}`",
        f"- reports: `{report['output_counts'].get('reports')}`",
        "",
        "## Metric Summary",
    ]

    metrics = report.get("metrics", {})
    if not metrics:
        lines.append("- metrics: `{}`")
    else:
        for key in sorted(metrics):
            lines.append(f"- {key}: `{metrics[key]}`")

    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate run summary report from run manifest.")
    parser.add_argument("--manifest", required=True, help="Path to run manifest JSON.")
    parser.add_argument("--out-json", default=None, help="Output JSON report path.")
    parser.add_argument("--out-md", default=None, help="Output Markdown report path.")
    args = parser.parse_args()

    manifest_path = Path(args.manifest)
    if not manifest_path.exists():
        raise SystemExit(f"Manifest not found: {manifest_path.as_posix()}")

    manifest = _load_json(manifest_path)
    report = build_report(manifest, manifest_path)

    default_dir = manifest_path.parent / "reports"
    out_json = Path(args.out_json) if args.out_json else default_dir / "run_report.json"
    out_md = Path(args.out_md) if args.out_md else default_dir / "run_report.md"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_md.parent.mkdir(parents=True, exist_ok=True)

    out_json.write_text(json.dumps(report, ensure_ascii=True, indent=2), encoding="utf-8")
    out_md.write_text(render_markdown(report), encoding="utf-8")

    print(f"run report json: {out_json.as_posix()}")
    print(f"run report md: {out_md.as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
