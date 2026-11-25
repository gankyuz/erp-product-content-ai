"""Package boundaries (ADR 0007). Fails when a package imports one it should not."""

from __future__ import annotations

import ast
from pathlib import Path

import erp_product_content_ai

ROOT = Path(erp_product_content_ai.__file__).parent
PKG = "erp_product_content_ai"

# Who may import whom. Same-package imports are always allowed.
ALLOWED: dict[str, set[str]] = {
    "domain": set(),
    "config": {"domain"},
    "normalization": {"domain", "config"},
    "generation": {"domain", "config"},
    "validation": {"domain", "config"},
    "review": {"domain", "config"},
    "erp": {"domain"},
    "seed": {"domain", "config", "erp"},
    "evaluation": {"domain", "config", "normalization", "generation", "validation", "review"},
    "pipeline": {"domain", "config", "normalization", "generation", "validation", "review", "erp"},
    "cli": {
        "domain",
        "config",
        "normalization",
        "generation",
        "validation",
        "review",
        "erp",
        "pipeline",
        "evaluation",
        "seed",
    },
}

# External modules that only one package may use.
EXCLUSIVE: dict[str, str] = {
    "xmlrpc": "erp",  # RN-07: only erp/ talks to Odoo
    "yaml": "config",
    "fastapi": "review",
    "faker": "seed",  # optional extra, synthetic data only (ADR 0007)
}


def _modules() -> list[tuple[str, Path]]:
    out = []
    for path in sorted(ROOT.rglob("*.py")):
        rel = path.relative_to(ROOT)
        if len(rel.parts) > 1:  # skip the root __init__.py
            out.append((rel.parts[0], path))
    return out


def _imports(path: Path) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    return names


def test_every_package_is_declared() -> None:
    found = {pkg for pkg, _ in _modules()}
    assert found == set(ALLOWED), f"declare new packages in ALLOWED: {found ^ set(ALLOWED)}"


def test_packages_only_import_allowed_packages() -> None:
    violations = []
    for pkg, path in _modules():
        for name in _imports(path):
            parts = name.split(".")
            if parts[0] != PKG or len(parts) < 2:
                continue
            target = parts[1]
            if target != pkg and target not in ALLOWED[pkg]:
                violations.append(f"{path.relative_to(ROOT)} imports {name}")
    assert violations == []


def test_exclusive_external_modules() -> None:
    violations = []
    for pkg, path in _modules():
        for name in _imports(path):
            owner = EXCLUSIVE.get(name.split(".")[0])
            if owner is not None and owner != pkg:
                violations.append(f"{path.relative_to(ROOT)} imports {name} (only {owner}/)")
    assert violations == []
