"""PublishApproved (T09, RN-07) with the fakes of the ports."""

from __future__ import annotations

import pytest

from erp_product_content_ai.application.use_cases import (
    PublishApproved,
    PublishApprovedRun,
    PublishReport,
)
from erp_product_content_ai.bootstrap import AppBuilder
from erp_product_content_ai.domain.content import ContentItem, ContentState
from erp_product_content_ai.domain.publishing import PublishResult
from erp_product_content_ai.domain.shared import Channel
from erp_product_content_ai.infrastructure.config import load_blocked_terms, load_channel_rules
from tests.builders import a_content_item, a_product
from tests.fakes import InMemoryContentRepository, RecordingPublisher


def _item(sku: str, state: ContentState, channel: Channel = Channel.SITE) -> ContentItem:
    product = a_product().with_sku(sku).priced_at(999.0)
    if state in (ContentState.AUTO_APPROVED, ContentState.PUBLISHED):
        product = product.priced_at(49.9)
    return a_content_item().for_product(product.build()).on_channel(channel).in_state(state).build()


class FailingPublisher(RecordingPublisher):
    """Raises for some SKUs and refuses others, like Odoo errors would."""

    def __init__(self, raises: set[str] = frozenset(), refuses: set[str] = frozenset()) -> None:
        super().__init__()
        self.raises, self.refuses = raises, refuses

    def publish(self, item: ContentItem, *, dry_run: bool = True) -> PublishResult:
        self.published.append((item, dry_run))
        if item.sku in self.raises:
            raise ConnectionError("Odoo went away")
        return PublishResult(
            sku=item.sku,
            channel=item.channel,
            dry_run=dry_run,
            success=item.sku not in self.refuses,
            error="refused" if item.sku in self.refuses else None,
        )


def _run(
    items: list[ContentItem], publisher: RecordingPublisher | None = None
) -> tuple[PublishApprovedRun, InMemoryContentRepository, RecordingPublisher]:
    repo = InMemoryContentRepository()
    for item in items:
        repo.save(item)
    pub = publisher or RecordingPublisher()
    use_case = PublishApproved(
        repository=repo,
        publisher=pub,
        channel_rules=load_channel_rules(),
        blocked_terms=load_blocked_terms(),
    )
    return use_case.run(), repo, pub


STATES = [
    ContentState.AUTO_APPROVED,
    ContentState.APPROVED,
    ContentState.EDITED,
    ContentState.PENDING_REVIEW,
    ContentState.REJECTED,
    ContentState.PUBLISHED,
]


def test_rn07_dry_run_by_default_and_nothing_changes_state() -> None:
    run, repo, pub = _run([_item("A-1", ContentState.APPROVED)])
    report = run.execute()
    assert report.dry_run and [dry for _, dry in pub.published] == [True]
    assert len(report.ready) == 1 and report.published == ()
    assert repo.get("A-1", Channel.SITE).state == ContentState.APPROVED  # type: ignore[union-attr]


def test_rn07_only_publishable_states_reach_the_publisher() -> None:
    items = [_item(f"S-{i}", state) for i, state in enumerate(STATES)]
    run, _, pub = _run(items)
    run.for_real().execute()
    assert [i.state for i, _ in pub.published] == [
        ContentState.AUTO_APPROVED,
        ContentState.APPROVED,
        ContentState.EDITED,
    ]


def test_rn07_a_real_write_marks_the_item_published() -> None:
    run, repo, pub = _run([_item("A-1", ContentState.EDITED)])
    report = run.for_real().execute()
    assert [dry for _, dry in pub.published] == [False]
    assert len(report.published) == 1
    assert repo.get("A-1", Channel.SITE).state == ContentState.PUBLISHED  # type: ignore[union-attr]
    assert run.for_real().execute().results == ()  # published content is not sent again


def test_one_failure_does_not_stop_the_others() -> None:
    items = [_item(s, ContentState.APPROVED) for s in ("A-1", "B-2", "C-3", "D-4")]
    publisher = FailingPublisher(raises={"A-1"}, refuses={"C-3"})
    run, repo, _ = _run(items, publisher)
    report = run.for_real().execute()
    assert [r.sku for r in report.published] == ["B-2", "D-4"]
    assert {r.sku: r.error for r in report.failed} == {
        "A-1": "ConnectionError: Odoo went away",
        "C-3": "refused",
    }
    states = {s: repo.get(s, Channel.SITE).state for s in ("A-1", "B-2", "C-3", "D-4")}  # type: ignore[union-attr]
    assert states == {
        "A-1": ContentState.APPROVED,
        "B-2": ContentState.PUBLISHED,
        "C-3": ContentState.APPROVED,
        "D-4": ContentState.PUBLISHED,
    }
    assert report.summary() == "2 published, 2 failed, 0 warning(s)"


@pytest.mark.parametrize("channel", [Channel.MARKETPLACE, Channel.EMAIL])
def test_channels_without_erp_fields_are_left_with_a_warning(channel: Channel) -> None:
    run, repo, pub = _run(
        [_item("A-1", ContentState.APPROVED), _item("A-1", ContentState.APPROVED, channel)]
    )
    report = run.for_real().execute()
    assert [i.channel for i, _ in pub.published] == [Channel.SITE]
    assert len(report.warnings) == 1 and channel.value in report.warnings[0]
    assert repo.get("A-1", channel).state == ContentState.APPROVED  # type: ignore[union-attr]


def test_only_sku_limits_to_one_product_and_warns_when_there_is_nothing() -> None:
    run, _, pub = _run([_item("A-1", ContentState.APPROVED), _item("B-2", ContentState.APPROVED)])
    run.only_sku("B-2").execute()
    assert [i.sku for i, _ in pub.published] == ["B-2"]
    report = run.only_sku("Z-9").execute()
    assert report.results == () and "Z-9/site: nothing to publish" in report.warnings[0]


def test_the_run_is_immutable_and_fails_early() -> None:
    run, _, _ = _run([_item("A-1", ContentState.APPROVED)])
    real = run.for_real()
    one = run.only_sku("A-1")
    assert run.dry_run and run.skus == ()
    assert not real.dry_run and one.skus == ("A-1",)
    with pytest.raises(ValueError, match="only_sku"):
        run.only_sku("  ")


def test_app_publish_approved_wires_the_ports() -> None:
    repo, pub = InMemoryContentRepository(), RecordingPublisher()
    repo.save(_item("A-1", ContentState.APPROVED))
    app = AppBuilder.for_tests().with_repository(repo).with_publisher(pub).build()
    report = app.publish_approved().execute()
    assert isinstance(report, PublishReport) and len(report.ready) == 1


class ListingOnlyRepository(InMemoryContentRepository):
    """Records how the use case found its items."""

    def __init__(self) -> None:
        super().__init__()
        self.listed: list[Channel] = []
        self.looked_up: list[tuple[str, Channel]] = []

    def publishable(self, channel: Channel) -> list[ContentItem]:
        self.listed.append(channel)
        return super().publishable(channel)

    def get(self, sku: str, channel: Channel) -> ContentItem | None:
        self.looked_up.append((sku, channel))
        return super().get(sku, channel)


def test_items_are_listed_by_the_queue_not_by_the_erp_catalog() -> None:
    repo, pub = ListingOnlyRepository(), RecordingPublisher()
    for item in (_item("B-2", ContentState.APPROVED), _item("A-1", ContentState.EDITED)):
        repo.save(item)
    repo.save(_item("C-3", ContentState.PENDING_REVIEW))
    use_case = PublishApproved(
        repository=repo,
        publisher=pub,
        channel_rules=load_channel_rules(),
        blocked_terms=load_blocked_terms(),
    )
    use_case.run().execute()
    assert repo.listed == list(Channel) and repo.looked_up == []
    assert [i.sku for i, _ in pub.published] == ["B-2", "A-1"]  # arrival order of the queue
    repo.listed.clear()
    use_case.run().only_sku("A-1").execute()
    assert repo.listed == [] and ("A-1", Channel.SITE) in repo.looked_up


SAFE = "Produto 100% seguro."  # RN-04 error (blocked term), as in the T09 review


def _approved_before_rn11(sku: str) -> ContentItem:
    """An item approved with an error, as the queue allowed before RN-11."""
    product = a_product().with_sku(sku).priced_at(999.0).build()
    pending = (
        a_content_item()
        .for_product(product)
        .with_extra_text(SAFE)
        .in_state(ContentState.PENDING_REVIEW)
        .build()
    )
    assert pending.report is not None and pending.report.errors
    return pending.model_copy(update={"state": ContentState.APPROVED})


@pytest.mark.parametrize("real", [False, True])
def test_rn11_text_with_an_error_is_revalidated_and_not_published(real: bool) -> None:
    run, repo, pub = _run([_approved_before_rn11("OLD-1"), _item("B-2", ContentState.APPROVED)])
    report = (run.for_real() if real else run).execute()
    assert [i.sku for i, _ in pub.published] == ["B-2"]  # the publisher never sees OLD-1
    (failed,) = report.failed
    assert failed.sku == "OLD-1" and failed.dry_run is not real
    assert failed.error is not None and failed.error.startswith("RN-11:")
    assert "blocked_terms" in failed.error and "100% seguro" in failed.error
    assert repo.get("OLD-1", Channel.SITE).state == ContentState.APPROVED  # type: ignore[union-attr]


def test_rn11_revalidation_checks_the_publishable_text_the_edited_one() -> None:
    edited = _item("E-1", ContentState.EDITED)
    assert edited.edited_draft is not None
    with_safe = edited.draft.model_copy(update={"long_description": SAFE})
    stored = edited.model_copy(update={"draft": with_safe})  # the generated text has the error
    run, repo, pub = _run([stored])
    report = run.for_real().execute()
    assert len(report.published) == 1 and report.failed == ()
    assert repo.get("E-1", Channel.SITE).state == ContentState.PUBLISHED  # type: ignore[union-attr]
