"""Command-line entry point.  Task: T11 wires the full pipeline."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from erp_product_content_ai.infrastructure.config import load_catalog_rules
from erp_product_content_ai.infrastructure.odoo import (
    OdooConnection,
    RemoteOdooRefusedError,
    ensure_local_odoo,
    write_catalog,
)

DEFAULT_MANIFEST = Path("data/seed_manifest.json")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="erp-content")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="extract -> normalize -> generate -> validate -> route")
    run.add_argument("--limit", type=int, default=None)
    run.add_argument("--channel", choices=["site", "marketplace", "email"], default="site")
    run.add_argument("--fake", action="store_true", help="use FakeGenerator (no LLM calls)")

    pub = sub.add_parser("publish", help="publish approved records to Odoo")
    pub.add_argument("--no-dry-run", action="store_true", help="really write to Odoo (RN-07)")

    sub.add_parser("eval", help="run evaluation against evals/reference/")

    seed = sub.add_parser(
        "seed", help="write the synthetic catalog to a local development Odoo (T02)"
    )
    seed.add_argument("--products", type=int, default=300, help="200 to 500 (default 300)")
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

    args = parser.parse_args(argv)
    if args.command == "seed":
        return _seed(parser, args)
    parser.exit(1, f"'{args.command}' not implemented yet — see docs/process/TASKS.md\n")


def _odoo_from_env(parser: argparse.ArgumentParser) -> OdooConnection:
    from dotenv import load_dotenv

    load_dotenv()
    names = ("ODOO_URL", "ODOO_DB", "ODOO_USER", "ODOO_PASSWORD")
    missing = [n for n in names if not os.environ.get(n)]
    if missing:
        parser.exit(2, f"missing {', '.join(missing)} in the environment or .env\n")
    url, db, user, password = (os.environ[n] for n in names)
    return OdooConnection(url=url, db=db, user=user, password=password)


def _seed(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    conn = None
    if not args.manifest_only:
        conn = _odoo_from_env(parser)
        try:  # refuse before generating anything
            ensure_local_odoo(conn.url, allow_remote=args.allow_remote)
        except RemoteOdooRefusedError as exc:
            parser.exit(2, f"erp-content seed: {exc}\n")

    try:  # Faker is the optional "seed" extra: import only when the command runs
        from erp_product_content_ai.infrastructure.devtools.seed import (
            DEFAULT_SEED,
            generate_catalog,
            write_manifest,
        )
    except ModuleNotFoundError as exc:
        if exc.name != "faker":
            raise
        parser.exit(2, "erp-content seed needs Faker: run `uv sync --extra seed`\n")

    config = load_catalog_rules()
    try:
        catalog = generate_catalog(
            config,
            products=args.products,
            seed=DEFAULT_SEED if args.seed is None else args.seed,
        )
    except ValueError as exc:
        parser.exit(2, f"erp-content seed: {exc}\n")
    write_manifest(catalog, config, args.manifest)
    variants = sum(len(p.template.variants) for p in catalog.products)
    print(
        f"catalog: {len(catalog.products)} products, {variants} SKUs (seed {catalog.seed}); "
        f"manifest: {args.manifest}"
    )
    if conn is None:
        return 0

    try:
        report = write_catalog(conn, catalog.templates, allow_remote=args.allow_remote)
    except ConnectionError as exc:
        parser.exit(
            1,
            f"erp-content seed: cannot reach Odoo at {conn.url} ({exc}). On the first "
            "`docker compose up` Odoo takes a few minutes to create the database and install "
            "website_sale; follow `docker compose logs -f odoo` and try again.\n",
        )
    print(
        f"odoo {conn.url} / {conn.db}: {report.created} created, {report.resumed} resumed, "
        f"{report.skipped} already there; {report.variant_skus_written} variant SKUs written"
    )
    for warning in report.warnings:
        print(f"warning: {warning}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
