"""Run the labeled dataset through the live system and measure it.

Uploads every file through the REST API (exactly like the frontend), waits for the background
pipeline, pulls the extracted invoices + validation issues and scores them against
eval/dataset/labels.json.

    # API + Celery worker running; a dedicated user keeps eval data separate
    api/.venv/bin/python api/manage.py create_demo_user --username eval --password eval12345
    api/.venv/bin/python eval/run_eval.py --reset

Writes eval/results/latest.json and docs/eval-report.md.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import time
from collections import Counter, defaultdict
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
DATASET = ROOT / "dataset"
HEADER_FIELDS = [
    "invoice_number",
    "invoice_date",
    "supplier_name",
    "customer_name",
    "subtotal",
    "tax",
    "total",
    "currency",
]
AMOUNT_FIELDS = {"subtotal", "tax", "total"}
TERMINAL = {"completed", "needs_review", "failed"}


# --------------------------------------------------------------------------- API client


class Api:
    def __init__(self, base: str, username: str, password: str):
        self.base = base.rstrip("/") + "/api/v1/"
        self.s = requests.Session()
        r = self.s.post(
            self.base + "auth/login/", json={"username": username, "password": password}, timeout=30
        )
        r.raise_for_status()
        self.s.headers["Authorization"] = f"Token {r.json()['token']}"

    def get(self, path: str, **params):
        r = self.s.get(self.base + path, params=params, timeout=60)
        r.raise_for_status()
        return r.json()

    def all(self, path: str, **params) -> list[dict]:
        out, page = [], 1
        while True:
            data = self.get(path, page=page, **params)
            out += data["results"]
            if not data.get("next"):
                return out
            page += 1

    def upload(self, paths: list[Path]) -> dict:
        files = [("files", (p.name, p.read_bytes())) for p in paths]
        r = self.s.post(self.base + "documents/", files=files, timeout=300)
        if r.status_code not in (201, 400):
            r.raise_for_status()
        return r.json()

    def delete(self, path: str):
        self.s.delete(self.base + path, timeout=60)


# --------------------------------------------------------------------------- comparison


def norm_text(v) -> str | None:
    if v in (None, ""):
        return None
    return re.sub(r"[^a-z0-9]", "", str(v).lower()) or None


def to_dec(v) -> Decimal | None:
    if v in (None, ""):
        return None
    try:
        return Decimal(str(v))
    except InvalidOperation:
        return None


def field_equal(field: str, truth, pred) -> bool:
    if truth is None:
        return pred in (None, "")
    if field in AMOUNT_FIELDS:
        t, p = to_dec(truth), to_dec(pred)
        return p is not None and abs(t - p) <= Decimal("0.01")
    if field in ("invoice_date", "currency"):
        return str(truth) == (str(pred) if pred is not None else None)
    return norm_text(truth) == norm_text(pred)


def match_invoices(
    truths: list[dict], preds: list[dict]
) -> tuple[list[tuple[dict, dict]], list[dict], list[dict]]:
    """Pair ground truth with predictions: invoice number first, then total + (date or supplier)."""
    pairs, left = [], list(preds)
    unmatched_truth = []
    for t in truths:
        best = None
        if t["invoice_number"]:
            best = next(
                (p for p in left if norm_text(p.get("invoice_number")) == norm_text(t["invoice_number"])),
                None,
            )
        if best is None:
            best = next(
                (
                    p
                    for p in left
                    if field_equal("total", t["total"], p.get("total"))
                    and (
                        field_equal("invoice_date", t["invoice_date"], p.get("invoice_date"))
                        or field_equal("supplier_name", t["supplier_name"], p.get("supplier_name"))
                    )
                ),
                None,
            )
        if best is None:
            unmatched_truth.append(t)
        else:
            left.remove(best)
            pairs.append((t, best))
    return pairs, unmatched_truth, left


def line_item_scores(truth: list[dict], pred: list[dict]) -> tuple[int, int, int]:
    """(true positives, n truth, n pred): a predicted line matches if amount and quantity agree."""
    remaining = list(pred)
    tp = 0
    for t in truth:
        hit = next(
            (
                p
                for p in remaining
                if field_equal("total", t["amount"], p.get("amount"))
                and (to_dec(p.get("quantity")) is None or to_dec(t["quantity"]) == to_dec(p.get("quantity")))
            ),
            None,
        )
        if hit:
            tp += 1
            remaining.remove(hit)
    return tp, len(truth), len(pred)


def pct(n: float, d: float) -> float | None:
    return round(100 * n / d, 1) if d else None


def percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    values = sorted(values)
    k = (len(values) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (k - lo)


# --------------------------------------------------------------------------- run


def run(args) -> dict:
    labels = json.loads((DATASET / "labels.json").read_text())
    cases = labels["cases"]
    api = Api(args.api, args.username, args.password)

    if args.reset:
        for doc in api.all("documents/"):
            api.delete(f"documents/{doc['id']}/")
        print("cleared previous documents for this user")

    started = time.monotonic()
    doc_for: dict[str, dict] = {}
    rejected: dict[str, str] = {}
    # duplicates go last, in their own request, so the original already exists
    ordered = sorted(cases, key=lambda c: c["expect_duplicate"])
    batches = [
        [c for c in ordered if not c["expect_duplicate"]],
        [c for c in ordered if c["expect_duplicate"]],
    ]
    for batch in batches:
        for i in range(0, len(batch), args.batch_size):
            chunk = batch[i : i + args.batch_size]
            res = api.upload([DATASET / "files" / c["file"] for c in chunk])
            for d in res.get("accepted", []):
                doc_for[d["original_name"]] = d
            for r in res.get("rejected", []):
                rejected[r["filename"]] = r["reason"]
        if batch is batches[0]:
            print(f"uploaded {len(doc_for)} files, {len(rejected)} rejected at upload")

    # wait for the background pipeline
    deadline = time.monotonic() + args.timeout
    pending = {d["id"] for d in doc_for.values()}
    while pending and time.monotonic() < deadline:
        statuses = api.get("documents/status/", ids=",".join(sorted(pending)))
        pending -= {s["id"] for s in statuses if s["status"] in TERMINAL}
        print(f"\rwaiting… {len(doc_for) - len(pending)}/{len(doc_for)} finished", end="", flush=True)
        if pending:
            time.sleep(2)
    print()
    wall_s = time.monotonic() - started

    results = []
    for case in cases:
        name = case["file"]
        row = {"file": name, "category": case["category"], "expect": case["expect"], "notes": case["notes"]}
        if name in rejected:
            row.update(outcome="rejected", reason=rejected[name])
            results.append(row)
            continue
        doc = api.get(f"documents/{doc_for[name]['id']}/")
        invoices = [
            api.get(f"invoices/{i['id']}/")
            for i in api.all("invoices/", document=doc["id"], ordering="sequence")
        ]
        issues = api.all("issues/", document=doc["id"])
        row.update(
            outcome=doc["status"] if doc["status"] in TERMINAL else "timeout",
            error=doc.get("error_message") or "",
            processing_ms=doc.get("processing_ms"),
            pages=doc.get("page_count"),
            ocr_pages=doc.get("ocr_page_count"),
            duplicate_of=doc.get("duplicate_of"),
            rules=sorted({i["rule"] for i in issues}),
            methods=sorted({i["method"] for i in invoices}),
            invoices=[
                {k: inv.get(k) for k in HEADER_FIELDS + ["review_status", "overall_confidence", "method"]}
                | {"line_items": inv.get("line_items", [])}
                for inv in invoices
            ],
            truth=case["invoices"],
            expect_review=case["expect_review"],
            expect_rules=case["expect_rules"],
            expect_duplicate=case["expect_duplicate"],
        )
        results.append(row)
    return {
        "labels_seed": labels["seed"],
        "api": args.api,
        "wall_seconds": round(wall_s, 1),
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "results": results,
    }


# --------------------------------------------------------------------------- scoring


def score(run_data: dict) -> dict:
    res = run_data["results"]
    processable = [r for r in res if r["expect"] == "processed"]
    corrupted = [r for r in res if r["expect"] == "rejected_or_failed"]

    ok = [r for r in processable if r["outcome"] in ("completed", "needs_review")]
    corrupted_handled = [r for r in corrupted if r["outcome"] in ("rejected", "failed")]

    field_hits, field_total = Counter(), Counter()
    invented = Counter()  # value returned where the document has none
    li_tp = li_truth = li_pred = 0
    n_truth = n_pred = n_matched = exact = 0
    by_cat = defaultdict(
        lambda: {"docs": 0, "ok": 0, "truth": 0, "matched": 0, "fields": 0, "field_hits": 0, "ms": []}
    )
    methods = Counter()

    for r in processable:
        cat = by_cat[r["category"]]
        cat["docs"] += 1
        truths = r.get("truth", [])
        n_truth += len(truths)
        cat["truth"] += len(truths)
        if r["outcome"] not in ("completed", "needs_review"):
            # every field of every invoice in a failed document counts as wrong
            for _ in truths:
                for f in HEADER_FIELDS:
                    field_total[f] += 1
                    cat["fields"] += 1
            continue
        cat["ok"] += 1
        if r.get("processing_ms"):
            cat["ms"].append(r["processing_ms"])
        preds = r["invoices"]
        n_pred += len(preds)
        methods.update(p["method"] for p in preds)
        pairs, missed, _spurious = match_invoices(truths, preds)
        n_matched += len(pairs)
        cat["matched"] += len(pairs)
        for t in missed:
            for f in HEADER_FIELDS:
                field_total[f] += 1
                cat["fields"] += 1
            li_truth += len(t["line_items"])
        for t, p in pairs:
            all_ok = True
            for f in HEADER_FIELDS:
                hit = field_equal(f, t[f], p.get(f))
                field_total[f] += 1
                field_hits[f] += hit
                cat["fields"] += 1
                cat["field_hits"] += hit
                all_ok &= hit
                if t[f] is None and p.get(f) not in (None, ""):
                    invented[f] += 1
            exact += all_ok
            a, b, c = line_item_scores(t["line_items"], p.get("line_items", []))
            li_tp, li_truth, li_pred = li_tp + a, li_truth + b, li_pred + c

    flagged_cases = [r for r in processable if r.get("expect_review")]
    flag_hits = [
        r
        for r in flagged_cases
        if r["outcome"] == "needs_review" and set(r["expect_rules"]) <= set(r.get("rules", []))
    ]
    clean = [r for r in ok if not r.get("expect_review")]
    clean_auto = [r for r in clean if r["outcome"] == "completed"]
    ms = [r["processing_ms"] for r in ok if r.get("processing_ms")]

    total_fields = sum(field_total.values())
    li_precision = pct(li_tp, li_pred)
    li_recall = pct(li_tp, li_truth)
    return {
        "documents": len(res),
        "processable_documents": len(processable),
        "corrupted_documents": len(corrupted),
        "success_rate": pct(len(ok), len(processable)),
        "failure_rate": pct(len(processable) - len(ok), len(processable)),
        "failed_documents": [
            {"file": r["file"], "outcome": r["outcome"], "error": r.get("error") or r.get("reason", "")}
            for r in processable
            if r not in ok
        ],
        "corrupted_handled_rate": pct(len(corrupted_handled), len(corrupted)),
        "corrupted_detail": [
            {"file": r["file"], "outcome": r["outcome"], "reason": r.get("reason") or r.get("error", "")}
            for r in corrupted
        ],
        "invoices_truth": n_truth,
        "invoices_predicted": n_pred,
        "invoice_recall": pct(n_matched, n_truth),
        "invoice_precision": pct(n_matched, n_pred),
        "field_accuracy": {f: pct(field_hits[f], field_total[f]) for f in HEADER_FIELDS},
        "overall_field_accuracy": pct(sum(field_hits.values()), total_fields),
        "invoices_fully_correct": pct(exact, n_truth),
        "invented_values": dict(invented),
        "line_items": {
            "precision": li_precision,
            "recall": li_recall,
            "truth": li_truth,
            "predicted": li_pred,
        },
        "validation_flag_recall": pct(len(flag_hits), len(flagged_cases)),
        "validation_flag_detail": [
            {
                "file": r["file"],
                "expected": r["expect_rules"],
                "got": r.get("rules", []),
                "status": r["outcome"],
            }
            for r in flagged_cases
        ],
        "clean_auto_approved_rate": pct(len(clean_auto), len(clean)),
        "processing_ms": {
            "mean": round(statistics.mean(ms)) if ms else None,
            "p50": round(percentile(ms, 0.5)) if ms else None,
            "p95": round(percentile(ms, 0.95)) if ms else None,
            "max": max(ms) if ms else None,
        },
        "wall_seconds": run_data["wall_seconds"],
        "extraction_methods": dict(methods),
        "by_category": {
            k: {
                "documents": v["docs"],
                "success_rate": pct(v["ok"], v["docs"]),
                "invoice_recall": pct(v["matched"], v["truth"]),
                "field_accuracy": pct(v["field_hits"], v["fields"]),
                "median_ms": round(statistics.median(v["ms"])) if v["ms"] else None,
            }
            for k, v in sorted(by_cat.items())
        },
    }


# --------------------------------------------------------------------------- report


def report(run_data: dict, m: dict) -> str:
    f = lambda v, unit="%": "—" if v is None else f"{v}{unit}"  # noqa: E731
    methods = ", ".join(f"{k}: {v}" for k, v in m["extraction_methods"].items()) or "none"
    lines = [
        "# Evaluation report",
        "",
        f"Generated by `eval/run_eval.py` on {run_data['run_at']} against `{run_data['api']}`. "
        f"Dataset: `eval/dataset` ({m['documents']} files, {m['invoices_truth']} ground-truth invoices, seed {run_data['labels_seed']}).",
        "",
        f"Extraction methods used: {methods}.",
        "",
        "## Headline metrics",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Processing success rate (valid files) | {f(m['success_rate'])} |",
        f"| Processing failure rate (valid files) | {f(m['failure_rate'])} |",
        f"| Corrupted files rejected or failed cleanly | {f(m['corrupted_handled_rate'])} |",
        f"| Invoice detection recall / precision | {f(m['invoice_recall'])} / {f(m['invoice_precision'])} |",
        f"| Header field accuracy (all 8 fields) | {f(m['overall_field_accuracy'])} |",
        f"| Invoices with every header field correct | {f(m['invoices_fully_correct'])} |",
        f"| Line items precision / recall | {f(m['line_items']['precision'])} / {f(m['line_items']['recall'])} |",
        f"| Planted errors flagged for review | {f(m['validation_flag_recall'])} |",
        f"| Clean documents auto-approved | {f(m['clean_auto_approved_rate'])} |",
        f"| Processing time per document (mean / p50 / p95 / max) | {f(m['processing_ms']['mean'], ' ms')} / "
        f"{f(m['processing_ms']['p50'], ' ms')} / {f(m['processing_ms']['p95'], ' ms')} / {f(m['processing_ms']['max'], ' ms')} |",
        f"| Wall clock for the whole dataset | {m['wall_seconds']} s |",
        "",
        "## Field accuracy",
        "",
        "| Field | Accuracy |",
        "|---|---|",
        *[f"| {k} | {f(v)} |" for k, v in m["field_accuracy"].items()],
        "",
        f"Values returned for fields that are absent from the document (invented): {m['invented_values'] or 'none'}.",
        "",
        "## By category",
        "",
        "| Category | Docs | Success | Invoice recall | Field accuracy | Median time |",
        "|---|---|---|---|---|---|",
        *[
            f"| {k} | {v['documents']} | {f(v['success_rate'])} | {f(v['invoice_recall'])} | {f(v['field_accuracy'])} | {f(v['median_ms'], ' ms')} |"
            for k, v in m["by_category"].items()
        ],
        "",
        "## Validation (planted errors)",
        "",
        "| File | Expected rules | Rules raised | Status |",
        "|---|---|---|---|",
        *[
            f"| {d['file']} | {', '.join(d['expected'])} | {', '.join(d['got']) or '—'} | {d['status']} |"
            for d in m["validation_flag_detail"]
        ],
        "",
        "## Corrupted files",
        "",
        "| File | Outcome | Reason |",
        "|---|---|---|",
        *[f"| {d['file']} | {d['outcome']} | {d['reason'][:120]} |" for d in m["corrupted_detail"]],
        "",
    ]
    if m["failed_documents"]:
        lines += [
            "## Valid files that failed",
            "",
            "| File | Outcome | Error |",
            "|---|---|---|",
            *[f"| {d['file']} | {d['outcome']} | {d['error'][:160]} |" for d in m["failed_documents"]],
            "",
        ]
    lines += [
        "## How it is measured",
        "",
        "- Every file is uploaded through `POST /api/v1/documents/` and processed by the real Celery pipeline.",
        "- Predicted invoices are paired with ground truth by invoice number, else by total plus date or supplier.",
        "- Text fields compare case- and punctuation-insensitively; amounts within 0.01; dates and currency exactly.",
        "- A field that is absent in the document is correct only when the system also returns nothing (no invented values).",
        "- Ground-truth invoices that were not found, or that sit in a failed document, count every field as wrong.",
        "- Processing time is the server-side `processing_ms` (parse + OCR + extraction + validation + embedding).",
        "",
    ]
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--api", default="http://localhost:8000")
    p.add_argument("--username", default="eval")
    p.add_argument("--password", default="eval12345")
    p.add_argument(
        "--reset",
        action="store_true",
        help="delete this user's documents first (needed for re-runs: duplicates)",
    )
    p.add_argument("--batch-size", type=int, default=10)
    p.add_argument("--timeout", type=int, default=1800, help="seconds to wait for processing")
    p.add_argument(
        "--rescore", action="store_true", help="re-score eval/results/latest.json without calling the API"
    )
    args = p.parse_args()

    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    if args.rescore:
        run_data = json.loads((out / "latest.json").read_text())["run"]
    else:
        run_data = run(args)
    metrics = score(run_data)
    (out / "latest.json").write_text(json.dumps({"metrics": metrics, "run": run_data}, indent=2, default=str))
    docs = ROOT.parent / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "eval-report.md").write_text(report(run_data, metrics))
    print(
        json.dumps(
            {
                k: metrics[k]
                for k in (
                    "success_rate",
                    "failure_rate",
                    "corrupted_handled_rate",
                    "invoice_recall",
                    "overall_field_accuracy",
                    "validation_flag_recall",
                    "processing_ms",
                )
            },
            indent=2,
        )
    )
    print("report: docs/eval-report.md")


if __name__ == "__main__":
    main()
