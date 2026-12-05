"""Command line: review, summary, checks."""
import argparse
import sys

from . import report
from .load import load_export, load_template
from .model import InputError


def _emit(text, out_path):
    if out_path:
        with open(out_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    else:
        sys.stdout.write(text)


def main(argv=None):
    p = argparse.ArgumentParser(prog="brr", description=(
        "List batch record exceptions for a reviewer. The tool makes no release decision."))
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("review", help="print exceptions for each batch")
    r.add_argument("--template", required=True)
    r.add_argument("--data", required=True)
    r.add_argument("--batch")
    r.add_argument("--min-severity", choices=["info", "warning", "error"], default="info")
    r.add_argument("--format", choices=sorted(report.FORMATS), default="text")
    r.add_argument("--out")
    s = sub.add_parser("summary", help="one line per batch with counts")
    s.add_argument("--template", required=True)
    s.add_argument("--data", required=True)
    s.add_argument("--format", choices=["text", "json"], default="text")
    sub.add_parser("checks", help="print the check table")
    args = p.parse_args(argv)

    if args.cmd == "checks":
        sys.stdout.write(report.checks_text())
        return 0
    try:
        template = load_template(args.template)
        export = load_export(args.data)
        if args.cmd == "review":
            results = report.run(template, export, args.batch, args.min_severity)
            _emit(report.FORMATS[args.format](template, results), args.out)
            return 1 if any(report.has_problem(found) for _, found in results) else 0
        rows = report.summary_rows(template, export)
        sys.stdout.write(report.summary_json(rows) if args.format == "json" else report.summary_text(rows))
        return 1 if any(r["error"] or r["warning"] for r in rows) else 0
    except InputError as e:
        sys.stderr.write(f"BRR090 error    {e}\n")
        return 2
