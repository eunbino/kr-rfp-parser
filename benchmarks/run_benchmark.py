"""Accuracy and latency benchmark for kr-rfp-parser.

Compares the package against the naive regex baseline in ``baseline.py`` on the
four synthetic fixtures in ``fixtures/``. Expected values live in
``benchmarks/expected/<fixture>.json`` and were labeled by hand from the fixture
text.

Field-level precision/recall:

* TP: expected value present and prediction == expected
* FN: expected value present and prediction is empty or wrong
* FP: prediction present but the expected value is empty or different

Empty means ``None`` or ``[]``. A wrong prediction counts as both FP and FN.

Usage:

    python benchmarks/run_benchmark.py [--iterations 300] [--json]
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import sys
import time
from pathlib import Path

BENCH_DIR = Path(__file__).resolve().parent
REPO_ROOT = BENCH_DIR.parent
FIXTURES_DIR = REPO_ROOT / "fixtures"
EXPECTED_DIR = BENCH_DIR / "expected"
SRC_DIR = REPO_ROOT / "src"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from baseline import FIELDS, naive_extract  # noqa: E402
from kr_rfp_parser import __version__, parse_notice_dict  # noqa: E402


def expected_to_prediction(expected: dict) -> dict:
    return {
        "notice_id": expected["notice_id"],
        "title": expected["title"],
        "agency": expected["agency"],
        "demand_agency": expected["demand_agency"],
        "estimated_price_krw": expected["estimated_price_krw"],
        "base_amount_krw": expected["base_amount_krw"],
        "tech_percent": expected["tech_percent"],
        "price_percent": expected["price_percent"],
        "license_codes": list(expected["license_codes"]),
        "joint_supply": expected["joint_supply"],
        "subcontracting": expected["subcontracting"],
        "deadline": expected["deadline"],
    }


def package_extract(text: str) -> dict:
    data = parse_notice_dict(text)
    return {
        "notice_id": data["notice_id"],
        "title": data["title"],
        "agency": data["agency"],
        "demand_agency": data["demand_agency"],
        "estimated_price_krw": data["estimated_price_krw"],
        "base_amount_krw": data["base_amount_krw"],
        "tech_percent": data["eval_ratio"]["tech_percent"],
        "price_percent": data["eval_ratio"]["price_percent"],
        "license_codes": [item["code"] for item in data["required_licenses"]],
        "joint_supply": data["rules"]["joint_supply"]["status"],
        "subcontracting": data["rules"]["subcontracting"]["status"],
        "deadline": data["deadline"],
    }


def _is_empty(value) -> bool:
    return value is None or value == []


def evaluate(docs: list[tuple[str, str, dict]], extractor) -> dict:
    tp = fp = fn = tn = 0
    exact_docs = 0
    wrong_fields: list[str] = []

    for name, text, expected in docs:
        prediction = extractor(text)
        doc_ok = True
        for field in FIELDS:
            gold = expected[field]
            pred = prediction.get(field)
            if _is_empty(gold) and _is_empty(pred):
                tn += 1
            elif _is_empty(gold):
                fp += 1
                doc_ok = False
                wrong_fields.append(f"{name}:{field}")
            elif _is_empty(pred):
                fn += 1
                doc_ok = False
                wrong_fields.append(f"{name}:{field}")
            elif pred == gold:
                tp += 1
            else:
                fp += 1
                fn += 1
                doc_ok = False
                wrong_fields.append(f"{name}:{field}")
        exact_docs += int(doc_ok)

    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": precision,
        "recall": recall,
        "exact_docs": exact_docs,
        "n_docs": len(docs),
        "wrong_fields": wrong_fields,
    }


def time_per_doc(texts: list[str], extractor, iterations: int) -> tuple[float, float]:
    for text in texts:  # warm-up
        extractor(text)
    per_doc = []
    for _ in range(iterations):
        start = time.perf_counter()
        for text in texts:
            extractor(text)
        per_doc.append((time.perf_counter() - start) / len(texts) * 1000)
    per_doc.sort()
    p95 = per_doc[int(len(per_doc) * 0.95) - 1]
    return statistics.median(per_doc), p95


def load_docs() -> list[tuple[str, str, dict]]:
    docs = []
    for expected_path in sorted(EXPECTED_DIR.glob("*.json")):
        expected = json.loads(expected_path.read_text(encoding="utf-8"))
        fixture = expected["fixture"]
        text = (FIXTURES_DIR / fixture).read_text(encoding="utf-8-sig")
        docs.append((fixture, text, expected_to_prediction(expected)))
    return docs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--iterations", type=int, default=300)
    parser.add_argument("--json", action="store_true", help="JSON으로 출력")
    args = parser.parse_args(argv)

    docs = load_docs()
    texts = [text for _, text, _ in docs]

    results = {}
    for label, extractor in (("kr-rfp-parser", package_extract), ("naive regex baseline", naive_extract)):
        scores = evaluate(docs, extractor)
        median_ms, p95_ms = time_per_doc(texts, extractor, args.iterations)
        results[label] = {**scores, "median_ms": median_ms, "p95_ms": p95_ms}

    env = {
        "package_version": __version__,
        "python": platform.python_version(),
        "platform": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "iterations": args.iterations,
        "fixtures": [name for name, _, _ in docs],
    }

    if args.json:
        print(json.dumps({"env": env, "results": results}, ensure_ascii=False, indent=2))
        return 0

    print("| extractor | field precision | field recall | exact docs | median ms/doc | p95 ms/doc |")
    print("| --- | ---: | ---: | ---: | ---: | ---: |")
    for label, r in results.items():
        print(
            f"| {label} | {r['precision']:.3f} ({r['tp']}/{r['tp'] + r['fp']}) "
            f"| {r['recall']:.3f} ({r['tp']}/{r['tp'] + r['fn']}) "
            f"| {r['exact_docs']}/{r['n_docs']} "
            f"| {r['median_ms']:.3f} | {r['p95_ms']:.3f} |"
        )
    print()
    print(f"- kr-rfp-parser {env['package_version']}")
    print(f"- Python {env['python']}, {env['platform']}")
    print(f"- {len(docs)} fixtures x {len(FIELDS)} fields, {args.iterations} timing iterations")
    wrong = results["naive regex baseline"]["wrong_fields"]
    print(f"- baseline misses: {', '.join(wrong)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
