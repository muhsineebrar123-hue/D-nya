#!/usr/bin/env python3
from __future__ import annotations

import argparse


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check required geospatial dependencies for strict COG/STAC pipelines."
    )
    parser.add_argument(
        "--require-rio-cogeo",
        action="store_true",
        help="Require rio_cogeo import in addition to rasterio.",
    )
    parser.add_argument(
        "--context",
        default="geo-profile",
        help="Short label printed in diagnostics (example: fixture-pipeline, ci-lint).",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Only print errors.",
    )
    args = parser.parse_args()

    missing: list[str] = []

    try:
        import rasterio  # noqa: F401
    except ModuleNotFoundError:
        missing.append("rasterio")

    if args.require_rio_cogeo:
        try:
            import rio_cogeo  # noqa: F401
        except ModuleNotFoundError:
            missing.append("rio_cogeo")

    if missing:
        print(f"[geo:{args.context}] missing dependencies: {', '.join(missing)}")
        print("[geo] install profile with:")
        print("  pip install --only-binary=:all: --upgrade --force-reinstall -r requirements-geo.txt")
        print("[geo] on Windows you can run:")
        print("  .\\scripts\\bootstrap_geo.ps1")
        return 1

    if not args.quiet:
        import rasterio

        message = f"[geo:{args.context}] rasterio {rasterio.__version__} OK"
        if args.require_rio_cogeo:
            import rio_cogeo

            message = f"{message}; rio_cogeo {rio_cogeo.__version__} OK"
        print(message)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
