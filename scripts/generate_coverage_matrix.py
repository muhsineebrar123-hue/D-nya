#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from pathlib import Path


MODULES = ["M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8", "M9", "M10"]


@dataclass(frozen=True)
class ScenarioCoverage:
    scenario_file: str
    scenario_id: str
    steps: int
    init_mode: str
    interventions: str
    concepts: str
    modules: dict[str, int]
    gate: str


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _infer_concepts(payload: dict) -> list[str]:
    concepts: list[str] = []
    timeline = payload.get("timeline", {})
    steps = int(timeline.get("steps", 1))
    if steps > 1:
        concepts.append("timeline")
    if steps >= 120:
        concepts.append("long_horizon")

    deterministic_init = payload.get("deterministic_init", {})
    mode = deterministic_init.get("mode", "random")
    if mode == "processed_features":
        concepts.append("processed_feature_init")
    else:
        concepts.append("random_init")

    interventions = payload.get("interventions", [])
    intervention_types = sorted(
        {
            str(item.get("type"))
            for item in interventions
            if isinstance(item, dict) and isinstance(item.get("type"), str)
        }
    )
    if intervention_types:
        concepts.append("counterfactual_interventions")
        concepts.extend([f"intervention:{kind}" for kind in intervention_types])
    else:
        concepts.append("baseline_no_intervention")

    if "compare" in payload:
        concepts.append("compare_weights")
    if "data_gap" in payload:
        concepts.append("data_gap_hint")
    all2300 = payload.get("all2300", {})
    if isinstance(all2300, dict):
        pack = all2300.get("pack")
        band = all2300.get("band")
        grid_profile = all2300.get("grid_profile")
        if isinstance(pack, str):
            concepts.append(f"pack:{pack}")
        if isinstance(band, str):
            concepts.append(f"band:{band}")
        if isinstance(grid_profile, str):
            concepts.append(f"grid:{grid_profile}")
    return concepts


def _infer_modules(payload: dict, concepts: list[str]) -> dict[str, int]:
    deterministic_init = payload.get("deterministic_init", {})
    mode = deterministic_init.get("mode", "random")

    modules = {key: 0 for key in MODULES}
    modules["M1"] = 1  # contract/schema coverage through scenario validation
    modules["M5"] = 1  # simulation core always exercised by golden runs
    modules["M6"] = 1 if "timeline" in concepts or "counterfactual_interventions" in concepts else 0
    modules["M7"] = 1  # metrics/export artifacts are always produced
    modules["M10"] = 1  # golden gate in CI

    # Processed-feature mode typically depends on manifest/STAC references.
    if mode == "processed_features":
        modules["M2"] = 1
        modules["M3"] = 1
    if any(item.startswith("pack:all2300") for item in concepts):
        modules["M2"] = 1
        modules["M3"] = 1

    return modules


def _build_row(path: Path, payload: dict) -> ScenarioCoverage:
    timeline = payload.get("timeline", {})
    steps = int(timeline.get("steps", 1))
    deterministic_init = payload.get("deterministic_init", {})
    init_mode = str(deterministic_init.get("mode", "random"))
    interventions = payload.get("interventions", [])
    intervention_types = sorted(
        {
            str(item.get("type"))
            for item in interventions
            if isinstance(item, dict) and isinstance(item.get("type"), str)
        }
    )
    concepts = _infer_concepts(payload)
    modules = _infer_modules(payload, concepts)

    gate = "golden"
    if steps >= 120:
        gate = "golden + determinism + perf"

    return ScenarioCoverage(
        scenario_file=path.name,
        scenario_id=str(payload.get("scenario_id", path.stem)),
        steps=steps,
        init_mode=init_mode,
        interventions=",".join(intervention_types) if intervention_types else "-",
        concepts=",".join(concepts),
        modules=modules,
        gate=gate,
    )


def _to_markdown(rows: list[ScenarioCoverage]) -> str:
    header = [
        "Scenario",
        "Scenario ID",
        "Steps",
        "Init",
        "Interventions",
        "Concepts",
        *MODULES,
        "Gate",
    ]
    lines = [
        "# Golden Coverage Matrix",
        "",
        "Legend:",
        "- M1 Contracts/Schema",
        "- M2 Run Manifest Chain",
        "- M3 STAC/Asset Resolve",
        "- M4 COG/Geo Validation",
        "- M5 Simulation Core",
        "- M6 Scenario Engine (timeline/counterfactual/compare)",
        "- M7 Export and Artifacts",
        "- M8 API Surface",
        "- M9 Frontend Smoke",
        "- M10 CI Gate Integration",
        "",
        "| " + " | ".join(header) + " |",
        "|" + "|".join(["---"] * len(header)) + "|",
    ]

    for row in rows:
        module_flags = [str(row.modules[module]) for module in MODULES]
        cells = [
            row.scenario_file,
            row.scenario_id,
            str(row.steps),
            row.init_mode,
            row.interventions,
            row.concepts,
            *module_flags,
            row.gate,
        ]
        lines.append("| " + " | ".join(cells) + " |")

    return "\n".join(lines) + "\n"


def _write_csv(rows: list[ScenarioCoverage], output_csv: Path) -> None:
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "scenario_file",
                "scenario_id",
                "steps",
                "init_mode",
                "interventions",
                "concepts",
                *MODULES,
                "gate",
            ]
        )
        for row in rows:
            writer.writerow(
                [
                    row.scenario_file,
                    row.scenario_id,
                    row.steps,
                    row.init_mode,
                    row.interventions,
                    row.concepts,
                    *[row.modules[module] for module in MODULES],
                    row.gate,
                ]
            )


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate golden scenario coverage matrix.")
    parser.add_argument(
        "--scenarios-dir",
        default="golden/scenarios",
        help="Directory containing golden scenario JSON files.",
    )
    parser.add_argument("--output-md", default="docs/golden_coverage_matrix.md", help="Markdown output path.")
    parser.add_argument("--output-csv", default="artifacts/coverage_matrix.csv", help="CSV output path.")
    args = parser.parse_args()

    scenarios_dir = Path(args.scenarios_dir)
    if not scenarios_dir.exists():
        raise SystemExit(f"Scenario directory not found: {scenarios_dir.as_posix()}")

    scenario_files = sorted(scenarios_dir.glob("*.json"))
    if not scenario_files:
        raise SystemExit(f"No JSON scenarios found under: {scenarios_dir.as_posix()}")

    rows = [_build_row(path, _load_json(path)) for path in scenario_files]

    output_md = Path(args.output_md)
    output_md.parent.mkdir(parents=True, exist_ok=True)
    output_md.write_text(_to_markdown(rows), encoding="utf-8")

    _write_csv(rows, Path(args.output_csv))

    print(f"coverage matrix written: {output_md.as_posix()}")
    print(f"coverage csv written: {Path(args.output_csv).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
