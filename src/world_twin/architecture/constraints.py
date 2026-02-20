from __future__ import annotations

import ast
from pathlib import Path


def _module_name(py_file: Path, src_root: Path) -> str:
    rel = py_file.relative_to(src_root.parent).with_suffix("")
    return ".".join(rel.parts)


def _imported_modules(py_file: Path) -> set[str]:
    tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module and node.level == 0:
                imported.add(node.module)
    return imported


def _iter_project_modules(src_root: Path) -> list[tuple[str, set[str]]]:
    entries: list[tuple[str, set[str]]] = []
    for py_file in sorted(src_root.rglob("*.py")):
        if "__pycache__" in py_file.parts:
            continue
        entries.append((_module_name(py_file, src_root=src_root), _imported_modules(py_file)))
    return entries


def find_layer_boundary_violations(src_root: Path) -> list[str]:
    violations: list[str] = []
    for module, imports in _iter_project_modules(src_root=src_root):
        if module.startswith("world_twin.models."):
            forbidden = ("world_twin.api", "world_twin.simulation", "world_twin.data_pipeline")
        elif module.startswith("world_twin.simulation."):
            forbidden = ("world_twin.api",)
        elif module.startswith("world_twin.data_pipeline."):
            forbidden = ("world_twin.api", "world_twin.simulation")
        else:
            forbidden = ()

        for imported in imports:
            if imported.startswith("world_twin") and any(imported.startswith(prefix) for prefix in forbidden):
                violations.append(f"{module} -> {imported}")
    return violations


def find_api_shell_violations(project_root: Path) -> list[str]:
    violations: list[str] = []
    api_main = project_root / "src" / "world_twin" / "api" / "main.py"
    source = api_main.read_text(encoding="utf-8")

    if "from world_twin.api.container import build_container" not in source:
        violations.append("api/main.py must import build_container from world_twin.api.container.")
    if "world_twin.simulation" in source:
        violations.append("api/main.py must not directly import world_twin.simulation modules.")
    if "world_twin.data_pipeline" in source:
        violations.append("api/main.py must not directly import world_twin.data_pipeline modules.")

    return violations
