"""Command-line entry point.  Task: T11 wires the full pipeline.

The command never builds adapters: it asks ``bootstrap.AppBuilder`` for them.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from erp_product_content_ai.bootstrap import (
    AppBuilder,
    KnowledgeReport,
    MissingSettingError,
    OutdatedQueueError,
    RemoteOdooRefusedError,
)

DEFAULT_MANIFEST = Path("data/seed_manifest.json")
DEFAULT_REVIEW_DB = Path("data/review.db")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="erp-content")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="extract -> normalize -> generate -> validate -> route")
    run.add_argument("--limit", type=int, default=None)
    run.add_argument("--channel", choices=["site", "marketplace", "email"], default="site")
    run.add_argument("--fake", action="store_true", help="use FakeGenerator (no LLM calls)")

    pub = sub.add_parser("publish", help="publish approved records to Odoo")
    pub.add_argument(
        "--no-dry-run",
        action="store_true",
        help="really write to Odoo (RN-07); without it, only show what would change",
    )
    pub.add_argument("--sku", default=None, help="publish only this SKU")

    sub.add_parser("eval", help="run evaluation against evals/reference/")

    seed = sub.add_parser(
        "seed", help="write the synthetic catalog to a local development Odoo (T02)"
    )
    seed.add_argument(
        "--profile",
        choices=["alimentos", "multicategoria"],
        default="alimentos",
        help="alimentos: café, mel e chocolate (default, 90 to 150 products, default 120); "
        "multicategoria: the T02 catalog of every category (200 to 500, default 300)",
    )
    seed.add_argument("--products", type=int, default=None, help="default: the profile's size")
    seed.add_argument("--seed", type=int, default=None, help="random seed (default: fixed)")
    seed.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    seed.add_argument(
        "--manifest-only", action="store_true", help="only write the manifest; do not touch Odoo"
    )
    seed.add_argument(
        "--allow-remote",
        action="store_true",
        help="allow an ODOO_URL other than localhost/127.0.0.1 (disposable instances only)",
    )

    knowledge = sub.add_parser("knowledge", help="approved knowledge base (ADR 0011, T18)")
    knowledge_sub = knowledge.add_subparsers(dest="knowledge_command", required=True)
    knowledge_sub.add_parser(
        "check",
        help="check config/knowledge/ (source, blocked terms, approval) and list pending entries",
    )

    review = sub.add_parser("review", help="human review queue (T08)")
    review_sub = review.add_subparsers(dest="review_command", required=True)
    serve = review_sub.add_parser("serve", help="serve the review queue in the browser")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--db", type=Path, default=DEFAULT_REVIEW_DB, help="queue SQLite file")
    serve.add_argument("--reviewer", default="revisor", help="name recorded on each decision")
    demo = review_sub.add_parser(
        "demo-queue",
        help="development: fill the queue from the seed catalog, without calling a model",
    )
    demo.add_argument("--db", type=Path, default=DEFAULT_REVIEW_DB, help="queue SQLite file")
    demo.add_argument("--items", type=int, default=24, help="items to create (default 24)")
    demo.add_argument("--seed", type=int, default=None, help="random seed (default: fixed)")

    args = parser.parse_args(argv)
    if args.command == "review":
        return _review(parser, args)
    if args.command == "seed":
        return _seed(parser, args)
    if args.command == "publish":
        return _publish(parser, args)
    if args.command == "knowledge":
        return _knowledge(AppBuilder.knowledge_report())
    parser.exit(1, f"'{args.command}' not implemented yet — see docs/process/TASKS.md\n")


def _review(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    queue = AppBuilder.from_env().with_review_database(args.db).build_review_queue()
    if args.review_command == "demo-queue":
        try:
            report = queue.fill_demo_queue(items=args.items, seed=args.seed)
        except ModuleNotFoundError as exc:
            if exc.name != "faker":
                raise
            parser.exit(
                2, "erp-content review demo-queue needs Faker: run `uv sync --extra seed`\n"
            )
        except (OutdatedQueueError, ValueError) as exc:
            parser.exit(2, f"erp-content review demo-queue: {exc}\n")
        states = ", ".join(f"{n} {s.value}" for s, n in sorted(report.by_state.items()))
        print(
            f"demo queue in {args.db}: {report.items} items ({states}); in the queue, "
            f"{report.with_errors} with errors and {report.with_warnings} with warnings only. "
            "No model was called."
        )
        return 0
    try:  # FastAPI and uvicorn are the optional "review" extra
        from erp_product_content_ai.interfaces.web.server import serve
    except ModuleNotFoundError as exc:
        parser.exit(2, f"erp-content review serve needs {exc.name}: run `uv sync --extra review`\n")
    review = queue.review_content()
    try:
        review.queue()  # reads the queue once: an outdated file is refused before serving
    except OutdatedQueueError as exc:
        parser.exit(2, f"erp-content review serve: {exc}\n")
    print(f"review queue: http://{args.host}:{args.port}/ ({args.db}, reviewer {args.reviewer})")
    serve(
        review,
        reviewer=args.reviewer,
        catalog=queue.rules.catalog,
        host=args.host,
        port=args.port,
    )
    return 0


def _knowledge(report: KnowledgeReport) -> int:
    """``knowledge check``: 0 when every entry can be used, 1 when one is refused."""
    by_status: dict[str, list[str]] = {}
    for entry in report.entries:
        by_status.setdefault(entry.status.value, []).append(entry.id)
    for status in ("aprovado", "proposto", "rejeitado"):
        ids = by_status.get(status, [])
        print(f"{status}: {len(ids)}" + (f" ({', '.join(ids)})" if ids else ""))
    pending = by_status.get("proposto", [])
    if pending:
        print(f"pending approval: {', '.join(pending)}")
    for problem in report.problems:
        print(f"REFUSED {problem}")
    if report.problems:
        print(f"{len(report.problems)} problem(s): the knowledge base will not load")
        return 1
    print("knowledge base ok")
    return 0


def _publish(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    """RN-07: dry run unless --no-dry-run; the dry run prints the diff per field."""
    try:
        run = AppBuilder.from_env().build_publishing()
    except MissingSettingError as exc:
        parser.exit(2, f"erp-content publish: {exc}\n")
    if args.sku:
        run = run.only_sku(args.sku)
    if args.no_dry_run:
        run = run.for_real()
    report = run.execute()
    for result in report.results:
        if not result.success:
            print(f"FAILED {result.sku}/{result.channel.value}: {result.error}")
            continue
        label = "would write" if result.dry_run else "written"
        changed = [f for f in result.after if result.before.get(f) != result.after[f]]
        print(f"{label} {result.sku}/{result.channel.value}: {len(changed)} field(s) changed")
        if result.dry_run:
            for name in changed:
                print(f"  {name}:")
                print(f"    - {result.before.get(name)!r}")
                print(f"    + {result.after[name]!r}")
    for warning in report.warnings:
        print(f"warning: {warning}")
    print(report.summary())
    return 1 if report.failed else 0


def _seed(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    tools = AppBuilder.from_env().build_devtools()
    conn = None
    if not args.manifest_only:
        try:
            conn = tools.odoo_connection()
        except MissingSettingError as exc:
            parser.exit(2, f"{exc}\n")
        try:  # refuse before generating anything
            tools.ensure_local_odoo(conn.url, allow_remote=args.allow_remote)
        except RemoteOdooRefusedError as exc:
            parser.exit(2, f"erp-content seed: {exc}\n")

    try:  # Faker is the optional "seed" extra: imported only when the command runs
        seeder = tools.catalog_seeder()
    except ModuleNotFoundError as exc:
        if exc.name != "faker":
            raise
        parser.exit(2, "erp-content seed needs Faker: run `uv sync --extra seed`\n")

    try:
        catalog = seeder.generate(products=args.products, seed=args.seed, profile=args.profile)
    except ValueError as exc:
        parser.exit(2, f"erp-content seed: {exc}\n")
    seeder.write_manifest(catalog, args.manifest)
    variants = sum(len(p.template.variants) for p in catalog.products)
    print(
        f"catalog {catalog.profile}: {len(catalog.products)} products, {variants} SKUs "
        f"(seed {catalog.seed}); "
        f"manifest: {args.manifest}"
    )
    if conn is None:
        return 0

    try:
        localized = seeder.localize_odoo(conn, allow_remote=args.allow_remote)
        report = seeder.write_to_odoo(conn, catalog, allow_remote=args.allow_remote)
    except ConnectionError as exc:
        parser.exit(
            1,
            f"erp-content seed: cannot reach Odoo at {conn.url} ({exc}). On the first "
            "`docker compose up` Odoo takes a few minutes to create the database and install "
            "website_sale; follow `docker compose logs -f odoo` and try again.\n",
        )
    print(
        f"odoo {conn.url} / {conn.db}: "
        + ("; ".join(localized.changes) if localized.changes else "already in pt_BR and BRL")
    )
    for warning in localized.warnings:
        print(f"warning: {warning}")
    print(
        f"odoo {conn.url} / {conn.db}: {report.created} created, {report.resumed} resumed, "
        f"{report.skipped} already there; {report.variant_skus_written} variant SKUs written"
    )
    for warning in report.warnings:
        print(f"warning: {warning}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
