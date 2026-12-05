"""Fake implementations of the ports, for tests (ADR 0009, sections 5 and 8)."""

from tests.fakes.generator import FakeGenerator
from tests.fakes.ports import (
    FakeJudge,
    FixedClock,
    InMemoryContentRepository,
    InMemoryProductSource,
    InMemoryRunLog,
    RecordingPublisher,
)

__all__ = [
    "FakeGenerator",
    "FakeJudge",
    "FixedClock",
    "InMemoryContentRepository",
    "InMemoryProductSource",
    "InMemoryRunLog",
    "RecordingPublisher",
]
