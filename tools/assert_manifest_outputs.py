#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Assert manifest output arrays have minimum lengths.")
    parser.add_argument("--manifest", required=True, help="Path to run manifest json.")
    parser.add_argument("--min-rasters", type=int, default=0, help="Minimum expected outputs.rasters length.")
    parser.add_argument("--min-stac-items", type=int, default=0, help="Minimum expected outputs.stac_items length.")
    args = parser.parse_args()

    manifest_path = Path(args.manifest)
    if not manifest_path.exists():
        print(f"[manifest] missing file: {manifest_path}")
        return 1

    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    outputs = payload.get("outputs", {})
    rasters = outputs.get("rasters", [])
    stac_items = outputs.get("stac_items", [])

    if not isinstance(rasters, list):
        print("[manifest] outputs.rasters is not a list")
        return 1
    if not isinstance(stac_items, list):
        print("[manifest] outputs.stac_items is not a list")
        return 1

    if len(rasters) < args.min_rasters:
        print(f"[manifest] outputs.rasters length {len(rasters)} < {args.min_rasters}")
        return 1
    if len(stac_items) < args.min_stac_items:
        print(f"[manifest] outputs.stac_items length {len(stac_items)} < {args.min_stac_items}")
        return 1

    print("[manifest] OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
