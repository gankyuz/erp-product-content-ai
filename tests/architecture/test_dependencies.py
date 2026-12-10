"""Architecture rules of ADR 0009, checked on the source of every module in src/.

1. Layers: dependencies point inwards (domain <- application <- infrastructure;
   interfaces use application, domain and bootstrap; bootstrap uses everything).
2. Bounded contexts of the domain, without cycles: ``catalog`` does not know
   ``content`` nor ``publishing``; ``content`` does not know ``publishing``.
3. Exclusive libraries: each external library only where the table says.
4. External libraries per layer: the domain uses the standard library and
   Pydantic; the application only the standard library.

Imports are read with ``ast``, so imports inside functions (lazy imports) and
under ``TYPE_CHECKING`` count too. A new layer, context or library needs a
line here, or the first test fails.
"""

from __future__ import annotations

import ast
import sys
from dataclasses import dataclass
from pathlib import Path

import erp_product_content_ai

ROOT = Path(erp_product_content_ai.__file__).parent
PKG = "erp_product_content_ai"

LAYERS: dict[str, set[str]] = {
    "domain": set(),
    "application": {"domain"},
    "infrastructure": {"domain", "application"},
    "interfaces": {"domain", "application", "bootstrap"},
    "bootstrap": {"domain", "application", "infrastructure", "interfaces"},
}

CONTEXTS: dict[str, set[str]] = {
    "shared": set(),
    "catalog": {"shared"},
    "content": {"catalog", "shared"},
    "publishing": {"content", "shared"},
}

# Library -> the only place (path under src/erp_product_content_ai/) that may import it.
EXCLUSIVE: dict[str, str] = {
    "xmlrpc": "infrastructure/odoo/",  # RN-07: only the Odoo adapter talks to Odoo
    "yaml": "infrastructure/config/",
    "groq": "infrastructure/groq/",
    "sqlite3": "infrastructure/persistence/",
    "faker": "infrastructure/devtools/seed/",  # optional extra, synthetic data only
    "fastapi": "interfaces/web/",
    "uvicorn": "interfaces/web/",  # T08: the review queue server
    # T17: the HTTPException of the routing (404, 405), under FastAPI, to answer in Portuguese
    "starlette": "interfaces/web/",
    "dotenv": "bootstrap.py",
}

# Third-party libraries each layer may use besides its exclusive ones.
THIRD_PARTY: dict[str, set[str]] = {
    "domain": {"pydantic"},  # ADR 0009, decision 1: modelling, not I/O
    "application": set(),
    "infrastructure": {"pydantic"},
    "interfaces": set(),
    "bootstrap": set(),
}


@dataclass(frozen=True)
class Module:
    path: Path

    @property
    def rel(self) -> str:
        return self.path.relative_to(ROOT).as_posix()

    @property
    def layer(self) -> str:
        return self.rel.split("/")[0].removesuffix(".py")

    @property
    def context(self) -> str | None:
        parts = self.rel.split("/")
        return parts[1] if parts[0] == "domain" and len(parts) > 2 else None

    def imports(self) -> list[tuple[str, int]]:
        """(module, level) of every import statement."""
        out: list[tuple[str, int]] = []
        for node in ast.walk(ast.parse(self.path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                out.extend((a.name, 0) for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                out.append((node.module or "", node.level))
        return out

    def project_imports(self) -> list[list[str]]:
        return [
            name.split(".")[1:]
            for name, _ in self.imports()
            if name.split(".")[0] == PKG and "." in name
        ]

    def external_imports(self) -> set[str]:
        return {
            name.split(".")[0]
            for name, level in self.imports()
            if level == 0 and name.split(".")[0] != PKG
        }


def _modules() -> list[Module]:
    return [
        Module(p)
        for p in sorted(ROOT.rglob("*.py"))
        if p.relative_to(ROOT).as_posix() != "__init__.py"
    ]


def _is_stdlib(name: str) -> bool:
    return name in sys.stdlib_module_names or name == "__future__"


def test_every_module_belongs_to_a_declared_layer_and_context() -> None:
    unknown = [m.rel for m in _modules() if m.layer not in LAYERS]
    unknown += [m.rel for m in _modules() if m.context is not None and m.context not in CONTEXTS]
    assert unknown == [], "declare new layers in LAYERS and new contexts in CONTEXTS"


def test_no_relative_imports() -> None:
    relative = [m.rel for m in _modules() if any(level for _, level in m.imports())]
    assert relative == [], "use absolute imports, so these rules can see them"


def test_layers_only_depend_inwards() -> None:
    violations = [
        f"{m.rel} imports {'.'.join(target)}"
        for m in _modules()
        for target in m.project_imports()
        if target[0] != m.layer and target[0] not in LAYERS[m.layer]
    ]
    assert violations == []


def test_domain_contexts_only_use_the_contexts_they_depend_on() -> None:
    violations = []
    for m in _modules():
        if m.layer != "domain":
            continue
        for target in m.project_imports():
            if target[0] != "domain" or len(target) < 2:
                continue
            context = target[1]
            if m.context is None:
                violations.append(f"{m.rel} (outside the contexts) imports domain.{context}")
            elif context != m.context and context not in CONTEXTS[m.context]:
                violations.append(f"{m.rel} ({m.context}) imports domain.{context}")
    assert violations == []


def test_context_rules_have_no_cycles() -> None:
    def reaches(start: str, goal: str, seen: frozenset[str] = frozenset()) -> bool:
        return any(
            dep == goal or (dep not in seen and reaches(dep, goal, seen | {dep}))
            for dep in CONTEXTS[start]
        )

    assert [c for c in CONTEXTS if reaches(c, c)] == []
    assert not reaches("catalog", "content")
    assert not reaches("catalog", "publishing")
    assert not reaches("content", "publishing")


def test_exclusive_libraries() -> None:
    violations = [
        f"{m.rel} imports {lib} (only {EXCLUSIVE[lib]})"
        for m in _modules()
        for lib in m.external_imports()
        if lib in EXCLUSIVE and not m.rel.startswith(EXCLUSIVE[lib])
    ]
    assert violations == []


def test_each_layer_uses_only_its_external_libraries() -> None:
    violations = [
        f"{m.rel} ({m.layer}) imports {lib}"
        for m in _modules()
        for lib in m.external_imports()
        if not _is_stdlib(lib) and lib not in EXCLUSIVE and lib not in THIRD_PARTY[m.layer]
    ]
    assert violations == []
