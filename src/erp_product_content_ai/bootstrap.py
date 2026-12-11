"""Composition root (ADR 0009, sections 6 and 7.1): the only place that reads the
environment, loads the rules and instantiates the adapters.

    app = (
        AppBuilder.from_env()  # reads .env and config/*.yaml
        .with_product_source(OdooProductSource.from_settings)
        .with_generator(GroqContentGenerator.from_settings)
        .with_judge(GroqFidelityJudge.from_settings)
        .with_repository(SqliteContentRepository.at("data/review.db"))
        .build()  # fails if a port is missing
    )

A port is given either as an instance or as a factory that receives the
``Settings`` (``OdooProductSource.from_settings``); factories run in ``build()``.
The builder is immutable: every ``with_*`` returns a new builder.

Interfaces (CLI, web) ask the ``App`` for use cases; development commands ask
``build_devtools()``, which needs no port. The review queue (``erp-content
review``) asks ``build_review_queue()``, which needs only the repository and the
clock, so it runs without Odoo or a model.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Self, TypeAlias, TypeVar

from dotenv import dotenv_values, find_dotenv

from erp_product_content_ai.application import (
    Clock,
    ContentGenerator,
    ContentRepository,
    FidelityJudge,
    ModelCall,
    ProductQuery,
    ProductSource,
    Publisher,
    RunLog,
)
from erp_product_content_ai.application.use_cases import (
    EvaluateContent,
    GenerateContent,
    GenerateContentRun,
    NormalizeCatalog,
    PublishApproved,
    PublishApprovedRun,
    ReviewContent,
)
from erp_product_content_ai.domain.catalog import (
    CatalogRules,
    KnowledgeBase,
    Product,
    RawProduct,
)
from erp_product_content_ai.domain.content import (
    BlockedTerms,
    ChannelRules,
    ContentDraft,
    ContentItem,
    ValidationFinding,
)
from erp_product_content_ai.domain.publishing import PublishResult
from erp_product_content_ai.domain.shared import Channel, Sku
from erp_product_content_ai.infrastructure.clock import SystemClock
from erp_product_content_ai.infrastructure.config import (
    KnowledgeError,
    KnowledgeReport,
    check_knowledge,
    load_blocked_terms,
    load_catalog_rules,
    load_channel_rules,
    load_knowledge,
    read_store_name,
)
from erp_product_content_ai.infrastructure.devtools.demo_queue import DemoQueue, DemoQueueReport
from erp_product_content_ai.infrastructure.devtools.offline_generator import OfflineGenerator
from erp_product_content_ai.infrastructure.odoo import (
    OdooConnection,
    OdooPublisher,
    RemoteOdooRefusedError,
    ensure_local_odoo,
)
from erp_product_content_ai.infrastructure.persistence import (
    OutdatedQueueError,
    SqliteContentRepository,
)
from erp_product_content_ai.infrastructure.runlog import JsonlRunLog
from erp_product_content_ai.infrastructure.settings import MissingSettingError, Settings

if TYPE_CHECKING:  # Faker stays an optional import
    from erp_product_content_ai.infrastructure.devtools.seed import CatalogSeeder

__all__ = [
    "App",
    "AppBuilder",
    "DemoQueueReport",
    "DevTools",
    "KnowledgeError",
    "KnowledgeReport",
    "MissingSettingError",
    "OutdatedQueueError",
    "RemoteOdooRefusedError",
    "ReviewQueue",
    "Rules",
    "Settings",
]

T = TypeVar("T")
Provider: TypeAlias = T | Callable[[Settings], T]
"""A port instance, or a factory that builds it from the settings."""

DEFAULT_RUN_LOG_DIR = Path("data/runs")
DEFAULT_REVIEW_DB = Path("data/review.db")


@dataclass(frozen=True)
class Rules:
    """Business rules read from config/*.yaml (domain types)."""

    catalog: CatalogRules
    channels: ChannelRules
    blocked_terms: BlockedTerms
    # Approved entries of config/knowledge/ (ADR 0011, B); used from T19 on.
    knowledge: KnowledgeBase = KnowledgeBase()

    @classmethod
    def load(cls, config_dir: Path) -> Rules:
        """Raises KnowledgeError when an entry of the knowledge base is refused."""
        catalog = load_catalog_rules(config_dir)
        blocked_terms = load_blocked_terms(config_dir)
        return cls(
            catalog=catalog,
            channels=load_channel_rules(config_dir),
            blocked_terms=blocked_terms,
            knowledge=load_knowledge(config_dir, blocked_terms, catalog),
        )


@dataclass(frozen=True)
class App:
    """The assembled application. Use cases come out ready, with their ports."""

    settings: Settings
    rules: Rules
    product_source: ProductSource
    generator: ContentGenerator
    judge: FidelityJudge
    repository: ContentRepository
    publisher: Publisher
    run_log: RunLog
    clock: Clock

    def normalize_catalog(self) -> NormalizeCatalog:
        return NormalizeCatalog(self.product_source, self.rules.catalog)

    def generate_content(self) -> GenerateContentRun:
        return GenerateContent(
            products=self.product_source,
            generator=self.generator,
            judge=self.judge,
            repository=self.repository,
            run_log=self.run_log,
            clock=self.clock,
            catalog_rules=self.rules.catalog,
            channel_rules=self.rules.channels,
            blocked_terms=self.rules.blocked_terms,
        ).run()

    def review_content(self) -> ReviewContent:
        return ReviewContent(
            repository=self.repository,
            clock=self.clock,
            channel_rules=self.rules.channels,
            blocked_terms=self.rules.blocked_terms,
        )

    def publish_approved(self) -> PublishApprovedRun:
        return PublishApproved(
            repository=self.repository,
            publisher=self.publisher,
            channel_rules=self.rules.channels,
            blocked_terms=self.rules.blocked_terms,
        ).run()

    def evaluate(self) -> EvaluateContent:
        return EvaluateContent()


@dataclass(frozen=True)
class DevTools:
    """Development commands (``erp-content seed``): settings and rules, no ports."""

    settings: Settings
    rules: Rules

    def odoo_connection(self) -> OdooConnection:
        """Raises MissingSettingError naming the ODOO_* variables that are not set."""
        return self.settings.odoo_connection()

    def ensure_local_odoo(self, url: str, *, allow_remote: bool = False) -> None:
        """Raises RemoteOdooRefusedError for a non-local Odoo unless ``allow_remote``."""
        ensure_local_odoo(url, allow_remote=allow_remote)

    def catalog_seeder(self) -> CatalogSeeder:
        """Raises ModuleNotFoundError (name ``faker``) without the ``seed`` extra."""
        from erp_product_content_ai.infrastructure.devtools.seed import CatalogSeeder

        return CatalogSeeder(self.rules.catalog)


@dataclass(frozen=True)
class ReviewQueue:
    """The human review queue (``erp-content review``): rules, repository and clock."""

    settings: Settings
    rules: Rules
    repository: ContentRepository
    clock: Clock

    def review_content(self) -> ReviewContent:
        return ReviewContent(
            repository=self.repository,
            clock=self.clock,
            channel_rules=self.rules.channels,
            blocked_terms=self.rules.blocked_terms,
        )

    def fill_demo_queue(
        self, *, items: int, products: int | None = None, seed: int | None = None
    ) -> DemoQueueReport:
        """Development: fills the queue from the seed catalog with the offline generator
        (no model call). Raises ModuleNotFoundError (name ``faker``) without the
        ``seed`` extra."""
        from erp_product_content_ai.infrastructure.devtools.seed import CatalogSeeder

        seeder = CatalogSeeder(self.rules.catalog)
        raw = seeder.raw_products(seeder.generate(products=products, seed=seed))
        demo = DemoQueue(
            catalog_rules=self.rules.catalog,
            channel_rules=self.rules.channels,
            blocked_terms=self.rules.blocked_terms,
            generator=OfflineGenerator(
                self.rules.catalog,
                self.rules.channels,
                store_name=read_store_name(self.settings.config_dir),
            ),
            repository=self.repository,
        )
        return demo.fill(raw, items=items)


_PORTS = ("product_source", "generator", "judge", "repository", "publisher", "run_log", "clock")


@dataclass(frozen=True)
class AppBuilder:
    settings: Settings
    rules: Rules
    product_source: Provider[ProductSource] | None = None
    generator: Provider[ContentGenerator] | None = None
    judge: Provider[FidelityJudge] | None = None
    repository: Provider[ContentRepository] | None = None
    publisher: Provider[Publisher] | None = None
    run_log: Provider[RunLog] | None = None
    clock: Provider[Clock] | None = None

    @classmethod
    def from_env(
        cls,
        *,
        env_file: str | Path | None = None,
        environ: Mapping[str, str] | None = None,
    ) -> Self:
        """Settings from ``.env`` and the process environment (which wins), real rules,
        and the defaults that need no choice: Odoo publisher (dry run unless told
        otherwise, RN-07), review queue in data/review.db, JSON-lines run log in
        data/runs/ and the system clock.

        ``.env`` is read without changing ``os.environ``; by default it is searched
        from this package's folder upwards, like ``load_dotenv()`` does.
        """
        settings = _settings_from_env(env_file, environ)
        return cls(
            settings=settings,
            rules=Rules.load(settings.config_dir),
            publisher=OdooPublisher.from_settings,
            repository=SqliteContentRepository.at(DEFAULT_REVIEW_DB),
            run_log=JsonlRunLog.at(DEFAULT_RUN_LOG_DIR),
            clock=SystemClock(),
        )

    @staticmethod
    def knowledge_report(
        *,
        env_file: str | Path | None = None,
        environ: Mapping[str, str] | None = None,
    ) -> KnowledgeReport:
        """Every entry of config/knowledge/ and what is wrong with them
        (``erp-content knowledge check``), without refusing the base as
        ``Rules.load`` does."""
        config_dir = _settings_from_env(env_file, environ).config_dir
        return check_knowledge(
            config_dir, load_blocked_terms(config_dir), load_catalog_rules(config_dir)
        )

    @classmethod
    def for_tests(cls) -> Self:
        """Real rules, no environment, and every port replaced by a stand-in that fails
        when used, naming the ``with_*`` to call. The fakes themselves live in
        tests/fakes/, so production code does not depend on test code.
        """
        settings = Settings()
        return cls(
            settings=settings,
            rules=Rules.load(settings.config_dir),
            product_source=_NotConfigured("product_source"),
            generator=_NotConfigured("generator"),
            judge=_NotConfigured("judge"),
            repository=_NotConfigured("repository"),
            publisher=_NotConfigured("publisher"),
            run_log=_NotConfigured("run_log"),
            clock=_NotConfigured("clock"),
        )

    def with_settings(self, settings: Settings) -> Self:
        return replace(self, settings=settings)

    def with_rules(self, rules: Rules) -> Self:
        return replace(self, rules=rules)

    def with_product_source(self, source: Provider[ProductSource]) -> Self:
        return replace(self, product_source=source)

    def with_generator(self, generator: Provider[ContentGenerator]) -> Self:
        return replace(self, generator=generator)

    def with_judge(self, judge: Provider[FidelityJudge]) -> Self:
        return replace(self, judge=judge)

    def with_repository(self, repository: Provider[ContentRepository]) -> Self:
        return replace(self, repository=repository)

    def with_review_database(self, path: str | Path) -> Self:
        """The review queue in the SQLite file at ``path`` (default data/review.db)."""
        return replace(self, repository=SqliteContentRepository.at(path))

    def with_publisher(self, publisher: Provider[Publisher]) -> Self:
        return replace(self, publisher=publisher)

    def with_run_log(self, run_log: Provider[RunLog]) -> Self:
        return replace(self, run_log=run_log)

    def with_clock(self, clock: Provider[Clock]) -> Self:
        return replace(self, clock=clock)

    def missing(self) -> list[str]:
        return [f"with_{port}()" for port in _PORTS if getattr(self, port) is None]

    def build(self) -> App:
        """Builds every port (factories receive the settings). Fails early, naming
        what is missing; a factory may raise MissingSettingError."""
        missing = self.missing()
        if missing:
            raise ValueError(f"AppBuilder.build(): ports not configured, call {', '.join(missing)}")
        s = self.settings
        return App(
            settings=s,
            rules=self.rules,
            product_source=_resolve(self.product_source, s),
            generator=_resolve(self.generator, s),
            judge=_resolve(self.judge, s),
            repository=_resolve(self.repository, s),
            publisher=_resolve(self.publisher, s),
            run_log=_resolve(self.run_log, s),
            clock=_resolve(self.clock, s),
        )

    def build_publishing(self) -> PublishApprovedRun:
        """Only the ports publishing needs (``erp-content publish``): the review queue
        (the items, default data/review.db) and the publisher; no product source,
        generator or judge."""
        s = self.settings
        return PublishApproved(
            repository=_resolve(
                self.repository or SqliteContentRepository.at(DEFAULT_REVIEW_DB), s
            ),
            publisher=_resolve(self.publisher, s),
            channel_rules=self.rules.channels,
            blocked_terms=self.rules.blocked_terms,
        ).run()

    def build_devtools(self) -> DevTools:
        return DevTools(settings=self.settings, rules=self.rules)

    def build_review_queue(self) -> ReviewQueue:
        """Only the repository and the clock are needed; fails early naming what is missing."""
        missing = [
            f"with_{port}()" for port in ("repository", "clock") if getattr(self, port) is None
        ]
        if missing:
            raise ValueError(
                f"AppBuilder.build_review_queue(): ports not configured, call {', '.join(missing)}"
            )
        s = self.settings
        return ReviewQueue(
            settings=s,
            rules=self.rules,
            repository=_resolve(self.repository, s),
            clock=_resolve(self.clock, s),
        )


def _settings_from_env(env_file: str | Path | None, environ: Mapping[str, str] | None) -> Settings:
    path = str(env_file) if env_file is not None else find_dotenv()
    values: dict[str, str | None] = dict(dotenv_values(path)) if path else {}
    values.update(os.environ if environ is None else environ)
    return Settings.from_environ(values)


def _resolve(provider: Provider[T] | None, settings: Settings) -> T:
    if provider is None:  # build() checks missing ports first
        raise ValueError("port not configured")
    if isinstance(provider, type):
        raise TypeError(
            f"{provider.__name__} is a class: pass an instance or a factory such as "
            f"{provider.__name__}.from_settings"
        )
    if callable(provider):
        return provider(settings)
    return provider


class _NotConfigured:
    """Stand-in for a port in ``AppBuilder.for_tests()``: fails when used."""

    def __init__(self, port: str) -> None:
        self.port = port

    def _fail(self) -> RuntimeError:
        return RuntimeError(
            f"port {self.port!r} is not configured in AppBuilder.for_tests(): "
            f"call with_{self.port}() with a fake from tests/fakes"
        )

    def fetch(self, query: ProductQuery) -> Iterator[RawProduct]:
        raise self._fail()

    def generate(self, product: Product, channel: Channel) -> ContentDraft:
        raise self._fail()

    def repair(
        self,
        product: Product,
        channel: Channel,
        draft: ContentDraft,
        errors: Sequence[ValidationFinding],
    ) -> ContentDraft:
        raise self._fail()

    def judge(self, product: Product, draft: ContentDraft) -> list[ValidationFinding]:
        raise self._fail()

    def save(self, item: ContentItem) -> None:
        raise self._fail()

    def get(self, sku: Sku, channel: Channel) -> ContentItem | None:
        raise self._fail()

    def pending(self) -> list[ContentItem]:
        raise self._fail()

    def publishable(self, channel: Channel) -> list[ContentItem]:
        raise self._fail()

    def publish(self, item: ContentItem, *, dry_run: bool = True) -> PublishResult:
        raise self._fail()

    def record(self, call: ModelCall) -> None:
        raise self._fail()

    def now(self) -> datetime:
        raise self._fail()
