# VeriClaim - explainable auto-claim triage (HackShield E2)

Prototype that turns an automobile claim file into a **traceable decision**: `covered`, `not_covered`, or
`undetermined` routed to human review / fraud review, with an explainable fraud-risk score and cited evidence.
Fully local and deterministic: no API key, no cloud, no paid service.

## Pipeline

```
claim file -> Validation -> Orchestrator (plain code, fixed order, error isolation)
   -> form/policy agent | estimate agent (txt/pdf) | image agent
   -> EvidenceStore (Pydantic)
   -> Contract reasoner (clauses C-01..C-05, TF-IDF retrieval fallback) | Fraud aggregator (weighted signals)
   -> Auditor (every citation must exist in the store)
   -> Blind arbiter (reads ONLY the EvidenceStore) -> decision JSON
```

Multi-modal inputs: **claim form + repair estimate (text/PDF) + damage photo**. Error states implemented:
`invalid_input`, `low_quality`, `extraction_failed`, `citation_invalid`, `needs_human_review`.

## Install

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"                                # pydantic (runtime); pytest, matplotlib, reportlab, pypdf (dev)
```

Python >= 3.10. No `.env` is needed (nothing secret is used).

## Run

```bash
python -m vericlaim                                    # all 4 supplied claims -> results/CLM-SYN-00X.json
python -m vericlaim --claim CLM-SYN-003 --show-evidence
python -m vericlaim --dataset data/hidden-eval         # our own held-out split
```

## Test and evaluate

```bash
pytest -q                                              # 39 tests (4 supplied cases, perturbations, blind arbiter, citation validator)
python scripts/make_hidden_split.py                    # (re)generate data/hidden-eval (14 claims)
python scripts/make_stress_split.py                    # (re)generate data/stress-eval (5 adversarial claims)
python -m vericlaim.evaluate --dataset data/synthetic-dataset data/hidden-eval data/stress-eval
python scripts/make_report.py                          # builds report/VeriClaim_Report.pdf from results/*.json
```

Each run also writes a draft settlement letter `results/<claim>.letter.txt` and the EvidenceStore exported to the official contract `results/<claim>.evidence-store.json` (validated against `contracts/evidence-store.schema.json` by the tests).

Outputs: `results/metrics.md`, `results/metrics-<dataset>.json`, `results/<claim>.json`, `results/example-decision.json`.

## Evaluation datasets

| Split | Claims | Purpose |
|---|---|---|
| `data/synthetic-dataset` | 4 | supplied development cases (labels visible) |
| `data/hidden-eval` | 14 | edge cases we authored (missing/invalid files, boundary dates, currencies, thresholds) |
| `data/stress-eval` | 5 | adversarial cases labelled from ground truth, **expected to expose limits** |

`hidden-eval` was written by us from the contract text, so it checks robustness, not independent generalisation.
VehiDE images are **not** used in this version (the image agent is a placeholder behind a stable interface).

## Layout

```
src/vericlaim/   schemas.py validation.py agents.py contract.py fraud.py arbiter.py letter.py export.py orchestrator.py evaluate.py cli.py
tests/           test_pipeline.py
scripts/         make_hidden_split.py make_stress_split.py make_report.py
results/         decisions + metrics        report/  team.json + PDF
```

## Safety rules honoured

Synthetic data only; no secrets or personal data committed; fraud signals are indicators, never proof (clause C-04);
decisions without a valid citation are rejected and sent to a human.
