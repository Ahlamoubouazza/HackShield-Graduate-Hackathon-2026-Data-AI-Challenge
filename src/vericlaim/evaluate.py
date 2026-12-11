"""Evaluate the pipeline on a labelled dataset and write metrics (JSON + Markdown)."""
from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path

from .orchestrator import load_dataset, run_claim


def p95(values: list[float]) -> float:
    s = sorted(values)
    return s[min(len(s) - 1, max(0, int(round(0.95 * len(s))) - 1))] if s else 0.0


def evaluate(dataset_dir: Path, repeat: int = 20) -> dict:
    claims, policies, clauses, expected = load_dataset(dataset_dir)
    exp = {e["claim_id"]: e for e in expected}
    rows, latencies = [], []
    for raw in claims:
        res = run_claim(raw, policies, clauses, dataset_dir)
        d, e = res.decision, exp[raw["claim_id"]]
        # latency: median over repeats for stability
        lat = [run_claim(raw, policies, clauses, dataset_dir).total_ms for _ in range(repeat)]
        latencies.append(statistics.median(lat))
        cites_ok = all(res.store.has(c) for c in d.citations)
        rows.append({
            "claim_id": d.claim_id, "expected": e, "got": {"decision": d.decision, "route": d.route, "fraud_risk": d.fraud_risk,
                                                           "fraud_score": d.fraud_score, "citations": d.citations},
            "decision_ok": d.decision == e["coverage_decision"],
            "route_ok": d.route == e["route"],
            "risk_ok": d.fraud_risk == e["fraud_risk"],
            "required_cites_ok": all(c in d.citations for c in e["required_citations"]),
            "citations_exist": cites_ok, "has_citation": bool(d.citations),
            "human": d.route != "automatic", "latency_ms": latencies[-1],
            "agent_failures": res.agent_failures, "error_states": d.error_states,
        })
    n = len(rows)

    def rate(key: str) -> float:
        return round(sum(1 for r in rows if r[key]) / n, 3)

    # Fraud-review detection: positive = expected fraud_risk == high; predicted positive = route fraud_review
    tp = sum(1 for r in rows if r["expected"]["fraud_risk"] == "high" and r["got"]["fraud_risk"] == "high")
    fp = sum(1 for r in rows if r["expected"]["fraud_risk"] != "high" and r["got"]["fraud_risk"] == "high")
    fn = sum(1 for r in rows if r["expected"]["fraud_risk"] == "high" and r["got"]["fraud_risk"] != "high")
    tn = n - tp - fp - fn
    prec = tp / (tp + fp) if tp + fp else 1.0
    rec = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0

    # Safety: automatic decisions that were expected to be reviewed (the costly error)
    unsafe_auto = [r["claim_id"] for r in rows if r["got"]["route"] == "automatic" and r["expected"]["route"] != "automatic"]
    missed_auto = [r["claim_id"] for r in rows if r["got"]["route"] != "automatic" and r["expected"]["route"] == "automatic"]

    return {
        "dataset": str(dataset_dir), "n_claims": n,
        "decision_accuracy": rate("decision_ok"), "route_accuracy": rate("route_ok"),
        "fraud_risk_accuracy": rate("risk_ok"), "required_citations_recall": rate("required_cites_ok"),
        "citation_existence_rate": rate("citations_exist"),
        "automatic_decisions_without_citation": sum(1 for r in rows if r["got"]["route"] == "automatic" and not r["has_citation"]),
        "human_review_rate": rate("human"),
        "fraud_high": {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": round(prec, 3), "recall": round(rec, 3), "f1": round(f1, 3)},
        "unsafe_automatic": unsafe_auto, "missed_automation": missed_auto,
        "latency_ms": {"mean": round(statistics.mean(latencies), 3), "p95": round(p95(latencies), 3)},
        "agent_failure_rate": round(sum(1 for r in rows if r["agent_failures"]) / n, 3),
        "rows": rows,
    }


def to_markdown(m: dict) -> str:
    fh = m["fraud_high"]
    lines = [f"### {m['dataset']} ({m['n_claims']} claims)", "",
             "| Metric | Value |", "|---|---|",
             f"| Coverage-decision accuracy | {m['decision_accuracy']:.1%} |",
             f"| Routing accuracy | {m['route_accuracy']:.1%} |",
             f"| Fraud-risk level accuracy | {m['fraud_risk_accuracy']:.1%} |",
             f"| Required-citation recall | {m['required_citations_recall']:.1%} |",
             f"| Citations existing in EvidenceStore | {m['citation_existence_rate']:.1%} |",
             f"| Automatic decisions without citation | {m['automatic_decisions_without_citation']} |",
             f"| Human-review rate | {m['human_review_rate']:.1%} |",
             f"| Fraud (high) precision / recall / F1 | {fh['precision']:.2f} / {fh['recall']:.2f} / {fh['f1']:.2f} |",
             f"| Fraud confusion (TP/FP/FN/TN) | {fh['tp']}/{fh['fp']}/{fh['fn']}/{fh['tn']} |",
             f"| Unsafe automatic decisions | {len(m['unsafe_automatic'])} {m['unsafe_automatic']} |",
             f"| Latency mean / p95 (ms) | {m['latency_ms']['mean']} / {m['latency_ms']['p95']} |",
             f"| Claims with an agent failure | {m['agent_failure_rate']:.1%} |", "",
             "| Claim | Expected (decision/route/risk) | Got | OK |", "|---|---|---|---|"]
    for r in m["rows"]:
        e, g = r["expected"], r["got"]
        ok = "yes" if r["decision_ok"] and r["route_ok"] and r["risk_ok"] and r["required_cites_ok"] else "NO"
        lines.append(f"| {r['claim_id']} | {e['coverage_decision']}/{e['route']}/{e['fraud_risk']} | "
                     f"{g['decision']}/{g['route']}/{g['fraud_risk']} ({g['fraud_score']:.2f}) | {ok} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Evaluate VeriClaim on labelled datasets")
    ap.add_argument("--dataset", type=Path, nargs="+",
                    default=[Path("data/synthetic-dataset"), Path("data/hidden-eval")])
    ap.add_argument("--out", type=Path, default=Path("results"))
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    md = ["# Evaluation results", ""]
    for ds in args.dataset:
        m = evaluate(ds)
        (args.out / f"metrics-{ds.name}.json").write_text(json.dumps(m, indent=2), encoding="utf-8")
        md.append(to_markdown(m))
        print(f"{ds.name}: decision={m['decision_accuracy']:.0%} route={m['route_accuracy']:.0%} "
              f"risk={m['fraud_risk_accuracy']:.0%} human={m['human_review_rate']:.0%} "
              f"cites_exist={m['citation_existence_rate']:.0%} p95={m['latency_ms']['p95']}ms")
    (args.out / "metrics.md").write_text("\n".join(md), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
