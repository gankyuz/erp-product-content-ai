"""`erp-content publish` (T09, RN-07): dry run unless --no-dry-run, diff in the dry run."""

from __future__ import annotations

import pytest

from erp_product_content_ai.bootstrap import AppBuilder
from erp_product_content_ai.domain.content import ContentItem, ContentState
from erp_product_content_ai.domain.publishing import PublishResult
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.interfaces.cli import main as cli
from tests.builders import a_content_item, a_product, a_raw_product
from tests.fakes import InMemoryContentRepository, InMemoryProductSource, RecordingPublisher


class DiffPublisher(RecordingPublisher):
    def publish(self, item: ContentItem, *, dry_run: bool = True) -> PublishResult:
        self.published.append((item, dry_run))
        return PublishResult(
            sku=item.sku,
            channel=item.channel,
            dry_run=dry_run,
            success=True,
            before={"website_meta_title": "Antigo", "website_meta_description": "Igual"},
            after={"website_meta_title": "Novo", "website_meta_description": "Igual"},
        )


@pytest.fixture
def publisher(monkeypatch: pytest.MonkeyPatch) -> tuple[DiffPublisher, InMemoryContentRepository]:
    repo, pub = InMemoryContentRepository(), DiffPublisher()
    for sku in ("A-1", "B-2"):
        product = a_product().with_sku(sku).priced_at(999.0).build()
        repo.save(a_content_item().for_product(product).in_state(ContentState.APPROVED).build())
    builder = (
        AppBuilder.for_tests()
        .with_repository(repo)
        .with_publisher(pub)
        .with_product_source(
            InMemoryProductSource([a_raw_product().with_sku(s).build() for s in ("A-1", "B-2")])
        )
    )
    monkeypatch.setattr(cli.AppBuilder, "from_env", classmethod(lambda cls: builder))
    return pub, repo


def test_rn07_publish_is_a_dry_run_and_prints_the_diff(
    publisher: tuple[DiffPublisher, InMemoryContentRepository],
    capsys: pytest.CaptureFixture[str],
) -> None:
    pub, repo = publisher
    assert cli.main(["publish"]) == 0
    out = capsys.readouterr().out
    assert [dry for _, dry in pub.published] == [True, True]
    assert "would write A-1/site: 1 field(s) changed" in out
    assert "website_meta_title:" in out and "- 'Antigo'" in out and "+ 'Novo'" in out
    assert "website_meta_description" not in out  # unchanged fields are not listed
    assert "2 ready (dry run, nothing written)" in out
    assert repo.get("A-1", Channel.SITE).state == ContentState.APPROVED  # type: ignore[union-attr]


def test_rn07_no_dry_run_writes_and_sku_limits(
    publisher: tuple[DiffPublisher, InMemoryContentRepository],
    capsys: pytest.CaptureFixture[str],
) -> None:
    pub, repo = publisher
    assert cli.main(["publish", "--no-dry-run", "--sku", "B-2"]) == 0
    assert [(i.sku, dry) for i, dry in pub.published] == [("B-2", False)]
    assert repo.get("B-2", Channel.SITE).state == ContentState.PUBLISHED  # type: ignore[union-attr]
    assert "1 published" in capsys.readouterr().out
