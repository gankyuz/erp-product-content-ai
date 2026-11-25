"""Orchestrates one product × channel (ADR 0006, RN-09).  Task: T11.

Flow: generate -> validate (deterministic) -> fidelity judge (LLM, warning)
-> at most one repair with the errors -> validate again -> route.

Around it: asyncio with a semaphore sized to the provider limits (R07),
retries only for transient provider failures (tenacity), cache keyed by
normalized attributes + channel + model + prompt version, and one log
line per model call in data/runs/.
"""
