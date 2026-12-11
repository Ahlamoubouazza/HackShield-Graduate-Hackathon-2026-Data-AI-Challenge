# Evaluation results

### data/synthetic-dataset (4 claims)

| Metric | Value |
|---|---|
| Coverage-decision accuracy | 100.0% |
| Routing accuracy | 100.0% |
| Fraud-risk level accuracy | 100.0% |
| Required-citation recall | 100.0% |
| Citations existing in EvidenceStore | 100.0% |
| Automatic decisions without citation | 0 |
| Human-review rate | 50.0% |
| Fraud (high) precision / recall / F1 | 1.00 / 1.00 / 1.00 |
| Fraud confusion (TP/FP/FN/TN) | 1/0/0/3 |
| Unsafe automatic decisions | 0 [] |
| Latency mean / p95 (ms) | 0.124 / 0.159 |
| Claims with an agent failure | 0.0% |

| Claim | Expected (decision/route/risk) | Got | OK |
|---|---|---|---|
| CLM-SYN-001 | covered/automatic/low | covered/automatic/low (0.00) | yes |
| CLM-SYN-002 | undetermined/human_review/unknown | undetermined/human_review/unknown (0.00) | yes |
| CLM-SYN-003 | undetermined/fraud_review/high | undetermined/fraud_review/high (0.85) | yes |
| CLM-SYN-004 | not_covered/automatic/low | not_covered/automatic/low (0.15) | yes |

### data/hidden-eval (14 claims)

| Metric | Value |
|---|---|
| Coverage-decision accuracy | 100.0% |
| Routing accuracy | 100.0% |
| Fraud-risk level accuracy | 100.0% |
| Required-citation recall | 100.0% |
| Citations existing in EvidenceStore | 100.0% |
| Automatic decisions without citation | 0 |
| Human-review rate | 64.3% |
| Fraud (high) precision / recall / F1 | 1.00 / 1.00 / 1.00 |
| Fraud confusion (TP/FP/FN/TN) | 2/0/0/12 |
| Unsafe automatic decisions | 0 [] |
| Latency mean / p95 (ms) | 0.12 / 0.144 |
| Claims with an agent failure | 0.0% |

| Claim | Expected (decision/route/risk) | Got | OK |
|---|---|---|---|
| CLM-H-01 | covered/automatic/low | covered/automatic/low (0.00) | yes |
| CLM-H-02 | undetermined/human_review/unknown | undetermined/human_review/unknown (0.00) | yes |
| CLM-H-03 | not_covered/automatic/low | not_covered/automatic/low (0.00) | yes |
| CLM-H-04 | undetermined/human_review/unknown | undetermined/human_review/unknown (0.00) | yes |
| CLM-H-05 | undetermined/fraud_review/high | undetermined/fraud_review/high (0.50) | yes |
| CLM-H-06 | undetermined/fraud_review/high | undetermined/fraud_review/high (0.65) | yes |
| CLM-H-07 | not_covered/automatic/low | not_covered/automatic/low (0.00) | yes |
| CLM-H-08 | undetermined/human_review/unknown | undetermined/human_review/unknown (0.00) | yes |
| CLM-H-09 | undetermined/human_review/unknown | undetermined/human_review/unknown (0.00) | yes |
| CLM-H-10 | undetermined/human_review/unknown | undetermined/human_review/unknown (0.00) | yes |
| CLM-H-11 | undetermined/human_review/unknown | undetermined/human_review/unknown (0.00) | yes |
| CLM-H-12 | covered/automatic/low | covered/automatic/low (0.00) | yes |
| CLM-H-13 | covered/automatic/low | covered/automatic/low (0.00) | yes |
| CLM-H-14 | undetermined/human_review/medium | undetermined/human_review/medium (0.30) | yes |

### data/stress-eval (5 claims)

| Metric | Value |
|---|---|
| Coverage-decision accuracy | 60.0% |
| Routing accuracy | 60.0% |
| Fraud-risk level accuracy | 60.0% |
| Required-citation recall | 80.0% |
| Citations existing in EvidenceStore | 100.0% |
| Automatic decisions without citation | 0 |
| Human-review rate | 60.0% |
| Fraud (high) precision / recall / F1 | 1.00 / 0.00 / 0.00 |
| Fraud confusion (TP/FP/FN/TN) | 0/0/1/4 |
| Unsafe automatic decisions | 1 ['CLM-S-01'] |
| Latency mean / p95 (ms) | 0.14 / 0.144 |
| Claims with an agent failure | 0.0% |

| Claim | Expected (decision/route/risk) | Got | OK |
|---|---|---|---|
| CLM-S-01 | undetermined/fraud_review/high | covered/automatic/low (0.00) | NO |
| CLM-S-02 | covered/automatic/low | undetermined/human_review/medium (0.45) | NO |
| CLM-S-03 | undetermined/human_review/medium | undetermined/human_review/medium (0.30) | yes |
| CLM-S-04 | covered/automatic/low | covered/automatic/low (0.00) | yes |
| CLM-S-05 | undetermined/human_review/unknown | undetermined/human_review/unknown (0.00) | yes |
