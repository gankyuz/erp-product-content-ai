"""AppBuilder (ADR 0009, 7.1): immutable assembly, early failure, settings from the environment."""

from __future__ import annotations

from pathlib import Path

import pytest

from erp_product_content_ai.application import ProductQuery
from erp_product_content_ai.bootstrap import AppBuilder, MissingSettingError, Settings
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.infrastructure.clock import SystemClock
from erp_product_content_ai.infrastructure.groq import GroqContentGenerator, GroqFidelityJudge
from erp_product_content_ai.infrastructure.odoo import OdooProductSource, OdooPublisher
from erp_product_content_ai.infrastructure.persistence import SqliteContentRepository
from erp_product_content_ai.infrastructure.runlog import JsonlRunLog
from tests.fakes import FakeGenerator, FakeJudge, InMemoryProductSource

ODOO_ENV = {
    "ODOO_URL": "http://localhost:8069",
    "ODOO_DB": "catalogo",
    "ODOO_USER": "admin",
    "ODOO_PASSWORD": "admin",
}


def _from_env(tmp_path: Path, environ: dict[str, str]) -> AppBuilder:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "LLM_MODEL=modelo-do-arquivo\nLLM_API_KEY=chave-falsa\nODOO_DB=do-arquivo\n",
        encoding="utf-8",
    )
    return AppBuilder.from_env(env_file=env_file, environ=environ)


def test_for_tests_builds_with_real_rules_and_only_the_fakes_a_test_needs() -> None:
    generator = FakeGenerator(extra_text="Suporta 90 graus.")
    app = AppBuilder.for_tests().with_generator(generator).build()
    assert app.generator is generator
    assert "cozinha" in app.rules.catalog.categories
    assert Channel.SITE in app.rules.channels.channels


def test_for_tests_port_left_out_fails_when_used_naming_the_call() -> None:
    app = AppBuilder.for_tests().build()
    with pytest.raises(RuntimeError, match=r"'judge' is not configured.*call with_judge\(\)"):
        app.judge.judge(None, None)  # type: ignore[arg-type]


def test_for_tests_reads_no_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name, value in ODOO_ENV.items():
        monkeypatch.setenv(name, value)
    assert AppBuilder.for_tests().settings == Settings()


def test_build_fails_early_naming_every_missing_port(tmp_path: Path) -> None:
    builder = _from_env(tmp_path, ODOO_ENV)
    with pytest.raises(ValueError) as info:
        builder.build()
    message = str(info.value)
    for call in ("with_product_source()", "with_generator()", "with_judge()"):
        assert call in message
    assert "with_publisher()" not in message  # from_env has a default


def test_calls_do_not_change_the_original(tmp_path: Path) -> None:
    base = _from_env(tmp_path, ODOO_ENV)
    base.with_generator(FakeGenerator()).with_judge(FakeJudge())
    assert base.generator is None and base.judge is None


def test_environment_wins_over_env_file_and_env_file_is_read(tmp_path: Path) -> None:
    settings = _from_env(tmp_path, ODOO_ENV).settings
    assert settings.odoo_db == "catalogo"
    assert settings.llm_model == "modelo-do-arquivo"


def test_from_env_builds_the_real_adapters_from_factories(tmp_path: Path) -> None:
    app = (
        _from_env(tmp_path, ODOO_ENV)
        .with_product_source(OdooProductSource.from_settings)
        .with_generator(GroqContentGenerator.from_settings)
        .with_judge(FakeJudge())
        .with_repository(SqliteContentRepository.at(tmp_path / "review.db"))
        .build()
    )
    assert isinstance(app.product_source, OdooProductSource)
    assert app.product_source.conn.url == "http://localhost:8069"
    assert isinstance(app.generator, GroqContentGenerator)
    assert app.generator.model == "modelo-do-arquivo"
    assert isinstance(app.publisher, OdooPublisher)
    assert isinstance(app.run_log, JsonlRunLog)
    assert isinstance(app.clock, SystemClock)


def test_with_judge_builds_the_groq_judge_from_llm_judge_model(tmp_path: Path) -> None:
    builder = (
        _from_env(tmp_path, {**ODOO_ENV, "LLM_JUDGE_MODEL": "juiz-do-ambiente"})
        .with_product_source(InMemoryProductSource())
        .with_generator(FakeGenerator())
        .with_judge(GroqFidelityJudge.from_settings)
        .with_repository(SqliteContentRepository.at(tmp_path / "review.db"))
    )
    app = builder.build()
    assert isinstance(app.judge, GroqFidelityJudge)
    assert app.judge.model == "juiz-do-ambiente"

    without_model = _from_env(tmp_path, ODOO_ENV).with_judge(GroqFidelityJudge.from_settings)
    without_model = without_model.with_product_source(InMemoryProductSource())
    without_model = without_model.with_generator(FakeGenerator()).with_repository(
        SqliteContentRepository.at(tmp_path / "review.db")
    )
    with pytest.raises(MissingSettingError, match="LLM_JUDGE_MODEL"):
        without_model.build()


def test_factory_without_its_settings_fails_on_build(tmp_path: Path) -> None:
    builder = (
        _from_env(tmp_path, {"ODOO_URL": "http://localhost:8069"})
        .with_product_source(InMemoryProductSource())
        .with_generator(FakeGenerator())
        .with_judge(FakeJudge())
        .with_repository(SqliteContentRepository.at(tmp_path / "review.db"))
    )
    with pytest.raises(MissingSettingError, match="missing ODOO_USER, ODOO_PASSWORD"):
        builder.build()  # the default publisher needs the Odoo connection


def test_a_class_is_not_a_factory() -> None:
    builder = AppBuilder.for_tests().with_clock(SystemClock)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match=r"SystemClock is a class: pass an instance"):
        builder.build()


def test_app_hands_out_use_cases_wired_to_its_ports() -> None:
    source = InMemoryProductSource()
    app = AppBuilder.for_tests().with_product_source(source).build()
    assert app.normalize_catalog().execute(ProductQuery.all()) == []
    assert source.queries == [ProductQuery.all()]
    run = app.generate_content().for_channels(Channel.SITE).from_products(ProductQuery.all())
    assert run.use_case.products is source
    with pytest.raises(NotImplementedError, match="T11"):
        run.execute()


# --- review queue (T08) -------------------------------------------------------


def test_review_queue_needs_no_odoo_nor_model(tmp_path: Path) -> None:
    queue = _from_env(tmp_path, {}).with_review_database(tmp_path / "q.db").build_review_queue()
    assert isinstance(queue.repository, SqliteContentRepository)
    assert queue.repository.path == tmp_path / "q.db"
    assert isinstance(queue.clock, SystemClock)
    assert queue.review_content().queue() == []


def test_from_env_keeps_the_review_queue_in_data(tmp_path: Path) -> None:
    repository = _from_env(tmp_path, {}).repository
    assert isinstance(repository, SqliteContentRepository)
    assert repository.path == Path("data/review.db")


def test_review_queue_fails_early_naming_the_missing_ports() -> None:
    bare = AppBuilder(settings=Settings(), rules=AppBuilder.for_tests().rules)
    with pytest.raises(ValueError, match=r"call with_repository\(\), with_clock\(\)"):
        bare.build_review_queue()
