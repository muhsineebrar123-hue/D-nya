# External Adapter Stubs

This folder contains optional adapter stubs for heavy external model outputs.

Design rule:
- main project runtime must not depend on these adapters by default
- adapters are loaded only when explicitly used
- each adapter should map external fields into a stable internal bus (`ForcingField`)

Implemented stubs:
- `wrf_adapter.py`
- `mitgcm_adapter.py`
- `cesm_adapter.py`
- `madingley_adapter.py` (placeholder)
- `toy_climate.py` (light synthetic forcing helper)

