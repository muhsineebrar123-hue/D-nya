from __future__ import annotations

import argparse
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC = PROJECT_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from world_twin.data_pipeline.manifest import build_run_manifest  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate runs/<run_id>/manifest.json with hash chain metadata.")
    parser.add_argument("--run-id", required=True, help="Run identifier under raw and processed roots.")
    parser.add_argument("--raw-root", default="data/raw", help="Root directory for raw ingest outputs.")
    parser.add_argument("--processed-root", default="data/processed", help="Root directory for processed features.")
    parser.add_argument("--runs-root", default="runs", help="Root directory for run manifests.")
    parser.add_argument("--scenario-spec", default="examples/scenario_spec.json", help="Scenario spec JSON file path.")
    parser.add_argument(
        "--intervention-catalog",
        default="examples/intervention_catalog.json",
        help="Intervention catalog JSON file path (optional, pass empty string to skip).",
    )
    parser.add_argument("--engine-version", default=None, help="Optional engine version override (default autodetect).")
    parser.add_argument("--report", action="append", default=[], help="Optional report artifact path (repeatable).")
    parser.add_argument("--stac-item", action="append", default=[], help="Optional STAC item path (repeatable).")
    parser.add_argument(
        "--stac-root",
        default=None,
        help="Optional STAC output directory. Default: runs/<run_id>/stac.",
    )
    parser.add_argument(
        "--skip-auto-stac",
        action="store_true",
        help="Disable automatic STAC catalog/item generation from processed features.",
    )
    parser.add_argument(
        "--skip-auto-cog",
        action="store_true",
        help="Disable automatic COG layer generation from processed features.",
    )
    parser.add_argument(
        "--cog-root",
        default=None,
        help="Optional COG output directory. Default: runs/<run_id>/rasters.",
    )
    parser.add_argument(
        "--strict-cog",
        action="store_true",
        help="Fail manifest generation if COG dependencies are missing or COG export fails.",
    )
    args = parser.parse_args()

    raw_root = Path(args.raw_root)
    processed_root = Path(args.processed_root)
    runs_root = Path(args.runs_root)

    raw_run_dir = raw_root / args.run_id
    processed_features_file = processed_root / args.run_id / "features.json"
    scenario_spec = Path(args.scenario_spec)
    intervention_catalog = Path(args.intervention_catalog) if args.intervention_catalog else None

    out_path = build_run_manifest(
        raw_run_dir=raw_run_dir,
        processed_features_file=processed_features_file,
        scenario_spec=scenario_spec,
        intervention_catalog=intervention_catalog,
        runs_root=runs_root,
        project_root=PROJECT_ROOT,
        engine_version=args.engine_version,
        stac_items=args.stac_item,
        stac_root=Path(args.stac_root) if args.stac_root else None,
        auto_generate_stac=not args.skip_auto_stac,
        auto_generate_cog=not args.skip_auto_cog,
        cog_root=Path(args.cog_root) if args.cog_root else None,
        strict_cog=args.strict_cog,
        reports=args.report,
    )
    print(f"Run manifest written: {out_path.as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
