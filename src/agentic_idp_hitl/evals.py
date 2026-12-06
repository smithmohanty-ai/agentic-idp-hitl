"""Evals that matter for a HITL document pipeline.

- field_accuracy: share of fields extracted correctly, per field
- doc_accuracy: share of documents with every field correct
- stp_rate: straight-through processing, the share routed "auto"
- auto_precision: of the documents routed "auto", the share that were fully correct
- escaped_errors: documents routed "auto" with at least one wrong field.
  This is the number a buyer cares about: errors no human ever saw.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .extract import FIELDS, Extractor
from .pipeline import Pipeline, Result


def load_dataset(path: str | Path) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _norm(v: str | None) -> str | None:
    return None if v is None else " ".join(v.split()).lower()


@dataclass
class EvalReport:
    threshold: float
    n_docs: int
    field_accuracy: dict[str, float]
    doc_accuracy: float
    stp_rate: float
    auto_precision: float | None
    escaped_errors: int
    review_reasons: dict[str, int] = field(default_factory=dict)

    def as_dict(self) -> dict:
        return self.__dict__.copy()


def evaluate(dataset: list[dict], extractor: Extractor | None = None, threshold: float = 0.8,
             today: date | None = None) -> tuple[EvalReport, list[Result]]:
    pipe = Pipeline(extractor, threshold=threshold, today=today)
    results: list[Result] = []
    field_hits = {f: 0 for f in FIELDS}
    docs_correct = auto = auto_correct = 0
    reasons: dict[str, int] = {}

    for row in dataset:
        res = pipe.process(row["text"], doc_id=row["id"])
        results.append(res)
        labels = row["labels"]
        correct = {f: _norm(res.fields[f].value) == _norm(labels.get(f)) for f in FIELDS}
        for f, ok in correct.items():
            field_hits[f] += ok
        all_ok = all(correct.values())
        docs_correct += all_ok
        if res.decision.route == "auto":
            auto += 1
            auto_correct += all_ok
        for r in res.decision.reasons:
            key = r.split("(")[0]
            reasons[key] = reasons.get(key, 0) + 1

    n = len(dataset) or 1
    report = EvalReport(
        threshold=threshold,
        n_docs=len(dataset),
        field_accuracy={f: round(field_hits[f] / n, 3) for f in FIELDS},
        doc_accuracy=round(docs_correct / n, 3),
        stp_rate=round(auto / n, 3),
        auto_precision=round(auto_correct / auto, 3) if auto else None,
        escaped_errors=auto - auto_correct,
        review_reasons=dict(sorted(reasons.items(), key=lambda kv: -kv[1])),
    )
    return report, results


def sweep(dataset: list[dict], thresholds: list[float], extractor: Extractor | None = None,
          today: date | None = None) -> list[EvalReport]:
    """Trade-off curve: higher thresholds lower STP but should lower escaped errors."""
    return [evaluate(dataset, extractor, t, today)[0] for t in thresholds]
