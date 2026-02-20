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

## CESM manual submodule opening (20 modules)

CESM has nested modules that may fail during a single recursive pull in some environments.
Use the module list file and initialize them one-by-one:

- List file: `docs/cesm_submodules_manual.txt`
- PowerShell helper: `scripts/init_cesm_submodules.ps1`
- Bash helper: `scripts/init_cesm_submodules.sh`

PowerShell:
```powershell
powershell -ExecutionPolicy Bypass -File scripts/init_cesm_submodules.ps1 -ListOnly
powershell -ExecutionPolicy Bypass -File scripts/init_cesm_submodules.ps1 -RewriteSshToHttps
```

Bash:
```bash
bash scripts/init_cesm_submodules.sh --list-only
bash scripts/init_cesm_submodules.sh --rewrite-ssh-to-https
```

If you need shallow pulls:

- PowerShell: add `-DepthOne`
- Bash: add `--depth-1`

## Notes

- CESM and WRF/WPS are HPC-grade toolchains. Submodule add does not imply local build.
- Main runtime should continue to work without submodules.
- External outputs should enter the system through adapters and standard artifacts (manifest/STAC/COG pipeline).
