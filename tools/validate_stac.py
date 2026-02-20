#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate STAC catalogs recursively.")
    parser.add_argument("artifacts_root", help="Root directory to scan for stac/catalog.json")
    parser.add_argument(
        "--require-files",
        action="store_true",
        help="Fail when no STAC catalogs are found.",
    )
    parser.add_argument(
        "--strict-deps",
        action="store_true",
        help="Fail if pystac is missing instead of skipping.",
    )
    args = parser.parse_args()

    artifacts_root = Path(args.artifacts_root)
    stac_files = list(artifacts_root.rglob("stac/catalog.json"))
    if not stac_files:
        message = "[stac] no catalog.json found"
        if args.require_files:
            print(f"{message} (required)")
            return 1
        print(f"{message} (skipping)")
        return 0

    try:
        import pystac
    except ModuleNotFoundError:
        message = "[stac] pystac is not installed"
        if args.strict_deps:
            print(f"{message}; strict dependency mode enabled")
            return 1
        print(f"{message}; skipping STAC validation")
        return 0

    ok = True
    for catalog_path in stac_files:
        print(f"[stac] validating: {catalog_path}")
        try:
            cat = pystac.Catalog.from_file(str(catalog_path))
            cat.validate_all()
        except Exception as exc:  # noqa: BLE001
            ok = False
            print(f"[stac] FAIL: {catalog_path}: {exc}")

    if not ok:
        return 1

    print("[stac] OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
