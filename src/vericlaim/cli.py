"""CLI: run one claim or a whole dataset and print/write explainable decisions."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .export import to_contract
from .letter import draft_letter
from .orchestrator import load_dataset, run_claim

DEFAULT_DATASET = Path("data/synthetic-dataset")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="vericlaim", description="Explainable auto-claim triage")
    ap.add_argument("--dataset", type=Path, default=DEFAULT_DATASET, help="folder with claims/policies/contracts")
    ap.add_argument("--claim", help="claim_id to run (default: all)")
    ap.add_argument("--out", type=Path, default=Path("results"), help="output folder for decision JSON")
    ap.add_argument("--show-evidence", action="store_true", help="print the EvidenceStore too")
    args = ap.parse_args(argv)

    claims, policies, clauses, _ = load_dataset(args.dataset)
    args.out.mkdir(parents=True, exist_ok=True)
    for raw in claims:
        if args.claim and raw["claim_id"] != args.claim:
            continue
        res = run_claim(raw, policies, clauses, args.dataset)
        d = res.decision
        (args.out / f"{d.claim_id}.json").write_text(d.model_dump_json(indent=2), encoding="utf-8")
        (args.out / f"{d.claim_id}.evidence-store.json").write_text(json.dumps(to_contract(res.store), indent=2, default=str), encoding="utf-8")
        (args.out / f"{d.claim_id}.letter.txt").write_text(draft_letter(d, res.store), encoding="utf-8")
        print(f"{d.claim_id}: {d.decision:<12} route={d.route:<13} fraud={d.fraud_risk} ({d.fraud_score:.2f})"
              f" conf={d.confidence:.2f} cites={d.citations}")
        print(f"   {d.explanation}")
        if args.show_evidence:
            print(json.dumps({k: v.value for k, v in res.store.items.items()}, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
