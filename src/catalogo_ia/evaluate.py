"""Evaluation against evals/reference/.  Task: T10.

Computes the SPEC §6 metrics and writes a report to evals/results/.
"""

from __future__ import annotations

from pathlib import Path


def run_eval(reference_dir: Path, results_dir: Path) -> Path:
    """Return the path of the generated report.

    Hallucination rate: % of items where the generated text contains a fact
    marked as absent in the reference annotation — measured against the
    human-reviewed reference, not only against our own validators.
    """
    raise NotImplementedError("T10")
