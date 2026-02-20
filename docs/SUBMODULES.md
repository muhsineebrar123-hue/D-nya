# Submodules

This project can optionally pull heavy external model repositories as git submodules under `external/`.

Goal:
- keep the main repository lightweight
- pin upstream sources by commit
- integrate outputs through adapters, not by embedding heavy build pipelines into core API runtime

## Quick start

Run from repository root.

Linux/macOS:
```bash
bash scripts/add_submodules.sh --core
git submodule update --init --recursive
```

Windows PowerShell:
```powershell
powershell -ExecutionPolicy Bypass -File scripts/add_submodules.ps1 -Core
git submodule update --init --recursive
```

`--core` installs:
- CesiumJS
- MITgcm
- WRF

Install all optional modules:
```bash
bash scripts/add_submodules.sh --all
```
or
```powershell
powershell -ExecutionPolicy Bypass -File scripts/add_submodules.ps1 -All
```

## Notes

- CESM and WRF/WPS are HPC-grade toolchains. Submodule add does not imply local build.
- Main runtime should continue to work without submodules.
- External outputs should enter the system through adapters and standard artifacts (manifest/STAC/COG pipeline).

