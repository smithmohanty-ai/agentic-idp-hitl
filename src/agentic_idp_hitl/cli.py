"""Command line: run a document, or run evals over a labelled dataset."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date

from .evals import evaluate, load_dataset, sweep
from .pipeline import Pipeline


def _cmd_run(args: argparse.Namespace) -> int:
    text = open(args.file, encoding="utf-8").read() if args.file != "-" else sys.stdin.read()
    res = Pipeline(threshold=args.threshold).process(text, doc_id=args.file)
    print(json.dumps({
        "route": res.decision.route,
        "reasons": res.decision.reasons,
        "fields": {k: {"value": f.value, "confidence": f.confidence} for k, f in res.fields.items()},
        "redactions": res.redaction.counts,
    }, indent=2))
    return 0


def _cmd_eval(args: argparse.Namespace) -> int:
    data = load_dataset(args.dataset)
    today = date.fromisoformat(args.today) if args.today else None
    if args.sweep:
        rows = sweep(data, [0.5, 0.6, 0.7, 0.8, 0.9], today=today)
        print("| threshold | STP rate | auto precision | escaped errors | doc accuracy |")
        print("|---|---|---|---|---|")
        for r in rows:
            ap = "n/a" if r.auto_precision is None else f"{r.auto_precision:.0%}"
            print(f"| {r.threshold:.2f} | {r.stp_rate:.0%} | {ap} | {r.escaped_errors} | {r.doc_accuracy:.0%} |")
        return 0
    report, _ = evaluate(data, threshold=args.threshold, today=today)
    print(json.dumps(report.as_dict(), indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="agentic-idp-hitl")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="process one document (path or - for stdin)")
    r.add_argument("file")
    r.add_argument("--threshold", type=float, default=0.8)
    r.set_defaults(func=_cmd_run)

    e = sub.add_parser("eval", help="evaluate on a JSONL dataset of {id, text, labels}")
    e.add_argument("dataset")
    e.add_argument("--threshold", type=float, default=0.8)
    e.add_argument("--sweep", action="store_true", help="print the STP vs escaped-error trade-off")
    e.add_argument("--today", help="pin 'today' (YYYY-MM-DD) for reproducible date checks")
    e.set_defaults(func=_cmd_eval)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
