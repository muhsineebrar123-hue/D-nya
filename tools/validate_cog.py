#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def resolve_rio_executable() -> str | None:
    exe_name = "rio.exe" if os.name == "nt" else "rio"
    local_candidate = Path(sys.executable).parent / exe_name
    if local_candidate.exists():
        return str(local_candidate)
    return shutil.which("rio")


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate GeoTIFF files as COG.")
    parser.add_argument("artifacts_root", help="Root directory to scan for .tif/.tiff files.")
    parser.add_argument(
        "--require-files",
        action="store_true",
        help="Fail when no GeoTIFF files are found.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Use strict rio-cogeo validation and fail if rio CLI is missing.",
    )
    args = parser.parse_args()

    root = Path(args.artifacts_root)
    tifs = list(root.rglob("*.tif")) + list(root.rglob("*.tiff"))
    if not tifs:
        message = "[cog] no GeoTIFF found"
        if args.require_files:
            print(f"{message} (required)")
            return 1
        print(f"{message} (skipping)")
        return 0

    rio_exe = resolve_rio_executable()
    if rio_exe is None:
        message = "[cog] rio CLI not found"
        if args.strict:
            print(f"{message}; strict validation requires rio-cogeo CLI")
            return 1
        print(f"{message}; skipping COG validation")
        return 0

    ok = True
    for path in tifs:
        print(f"[cog] validating: {path}")
        cmd = [rio_exe, "cogeo", "validate"]
        if args.strict:
            cmd.append("--strict")
        cmd.append(str(path))
        run = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
        )
        if run.returncode != 0:
            ok = False
            if run.stdout.strip():
                print(run.stdout.strip())
            if run.stderr.strip():
                print(run.stderr.strip())

    if not ok:
        return 1

    print("[cog] OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
