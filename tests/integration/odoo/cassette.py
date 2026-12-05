"""Recorded Odoo answers (tests/fixtures/odoo/*.json) and the scenarios that produce them.

`record()` runs a scenario against a real Odoo through a recording proxy and
keeps every `execute_kw` (model, method, args, kwargs, result); `Cassette`
answers the same calls from the file, so the tests see what Odoo 18 really
returned, without Odoo. Neither the password nor the database go to the file.

Re-record with `uv run python -m tests.e2e.record_odoo_fixtures` (read only).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from erp_product_content_ai.application import ProductQuery

FIXTURES = Path(__file__).parents[2] / "fixtures" / "odoo"


@dataclass(frozen=True)
class Scenario:
    query: ProductQuery
    batch_size: int
    purpose: str


SCENARIOS: dict[str, Scenario] = {
    "first_products": Scenario(
        ProductQuery.all().limit(6),
        200,
        "first variants by id: single-variant products of several categories",
    ),
    "fashion_in_batches": Scenario(
        ProductQuery.all().active().in_categories("moda").limit(8),
        3,
        "category key -> Odoo label; variants of one template split across batches",
    ),
    "missing_description_by_label": Scenario(
        ProductQuery.all().only_missing_description().in_categories("Cosméticos").limit(4),
        200,
        "description filter and a category given by its Odoo label",
    ),
    "unknown_category": Scenario(
        ProductQuery.all().in_categories("Eletrônicos"),
        200,
        "a category Odoo does not have: no product read at all",
    ),
}


def _key(model: str, method: str, args: Any, kwargs: Any) -> str:
    return json.dumps([model, method, args, kwargs], sort_keys=True, ensure_ascii=False)


class _RecordingProxy:
    def __init__(self, real: Any, calls: list[dict[str, Any]]) -> None:
        self._real = real
        self._calls = calls

    def authenticate(self, db: str, login: str, password: str, env: dict[str, Any]) -> Any:
        return self._real.authenticate(db, login, password, env)

    def execute_kw(self, db: str, uid: int, password: str, *call: Any) -> Any:
        model, method, args, kwargs = call
        result = self._real.execute_kw(db, uid, password, model, method, args, kwargs)
        self._calls.append(
            {"model": model, "method": method, "args": args, "kwargs": kwargs, "result": result}
        )
        return result


def recording_factory(
    real_factory: Callable[[str], Any], calls: list[dict[str, Any]]
) -> Callable[[str], Any]:
    return lambda url: _RecordingProxy(real_factory(url), calls)


def save(name: str, scenario: Scenario, calls: list[dict[str, Any]]) -> Path:
    path = FIXTURES / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "recorded_from": "Odoo 18 development instance (docker compose), seed of T02",
        "query": repr(scenario.query),
        "batch_size": scenario.batch_size,
        "purpose": scenario.purpose,
        "calls": calls,
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return path


class Cassette:
    """Replays a recorded scenario. Unrecorded calls fail, naming the call."""

    UID = 2

    def __init__(self, name: str) -> None:
        data = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
        self.name = name
        self.recorded: list[dict[str, Any]] = data["calls"]
        self._answers = {
            _key(c["model"], c["method"], c["args"], c["kwargs"]): c["result"]
            for c in self.recorded
        }
        self.calls: list[tuple[str, str, Any, Any]] = []

    def proxy(self, url: str) -> _ReplayProxy:
        return _ReplayProxy(self)

    def answer(self, model: str, method: str, args: Any, kwargs: Any) -> Any:
        self.calls.append((model, method, args, kwargs))
        key = _key(model, method, args, kwargs)
        if key not in self._answers:
            raise AssertionError(f"call not recorded in {self.name}.json: {key}")
        return json.loads(json.dumps(self._answers[key]))  # a fresh copy per call

    def rows(self, model: str, method: str) -> list[dict[str, Any]]:
        """Every record Odoo returned for (model, method) in the recording."""
        return [
            r
            for c in self.recorded
            if (c["model"], c["method"]) == (model, method)
            for r in c["result"]
        ]


class _ReplayProxy:
    def __init__(self, cassette: Cassette) -> None:
        self._cassette = cassette

    def authenticate(self, db: str, login: str, password: str, env: dict[str, Any]) -> int:
        return Cassette.UID

    def execute_kw(self, db: str, uid: int, password: str, *call: Any) -> Any:
        assert uid == Cassette.UID
        model, method, args, kwargs = call
        return self._cassette.answer(model, method, args, kwargs)
