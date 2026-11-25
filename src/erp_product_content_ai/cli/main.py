"""Command-line entry point.  Task: T11 wires the full pipeline."""

from __future__ import annotations

import argparse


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

    args = parser.parse_args(argv)
    parser.exit(1, f"'{args.command}' not implemented yet — see docs/process/TASKS.md\n")


if __name__ == "__main__":
    raise SystemExit(main())
