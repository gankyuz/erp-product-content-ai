"""Stage 6 — human review queue (FastAPI + HTMX, ADR 0005).  Task: T08.

Run: uv run uvicorn erp_product_content_ai.interfaces.web.app:app --reload

Layout: source attributes on the left, generated content on the right,
routing reasons and validation findings on top. Actions: approve (A),
edit (E), reject (R, RejectionReason required). After a decision, HTMX
swaps in only the next item. review_seconds = time from item load to decision.

Wiring (ADR 0009, section 6): the app is built once with ``AppBuilder`` and
the routes get the ``ReviewContent`` use case through FastAPI's ``Depends``;
storage is the ``ContentRepository`` port (SQLite in
infrastructure/persistence/). Templates in interfaces/web/templates/, HTMX in
interfaces/web/static/.
"""
