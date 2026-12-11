"""Build report/VeriClaim_Report.pdf from results/*.json and report/team.json."""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
RES, REP = ROOT / "results", ROOT / "report"


def load(name):
    p = RES / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


dev, hid, stress = load("metrics-synthetic-dataset.json"), load("metrics-hidden-eval.json"), load("metrics-stress-eval.json")
stress_before = load("metrics-stress-eval-before-fixes.json")
team = json.loads((REP / "team.json").read_text(encoding="utf-8"))

ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Heading1"], fontSize=15, spaceBefore=10, spaceAfter=6, keepWithNext=1, textColor=colors.HexColor("#1f3a5f"))
H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontSize=11.5, spaceBefore=8, spaceAfter=4, keepWithNext=1, textColor=colors.HexColor("#1f3a5f"))
B = ParagraphStyle("B", parent=ss["BodyText"], fontSize=9.5, leading=13)
SM = ParagraphStyle("SM", parent=B, fontSize=8.5, leading=11)
TITLE = ParagraphStyle("T", parent=ss["Title"], fontSize=22, textColor=colors.HexColor("#1f3a5f"))


def P(t, s=B):
    return Paragraph(t, s)


def bullets(items):
    return [P("&bull; " + i) for i in items]


def table(data, widths=None, header=True, font=8.5):
    t = Table([[Paragraph(str(c), ParagraphStyle("c", parent=B, fontSize=font, leading=font + 2)) for c in r] for r in data],
              colWidths=widths, repeatRows=1 if header else 0)
    st = [("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]
    if header:
        st.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dfe7f2")))
    t.setStyle(TableStyle(st))
    return t


# ------------------------------------------------------------------ figures
def fig_architecture(path):
    fig, ax = plt.subplots(figsize=(8.6, 3.3))
    ax.axis("off")
    boxes = [
        (0.0, 0.62, 1.5, 0.28, "Claim file\n(form + attachments)"), (1.9, 0.62, 1.6, 0.28, "Validation\ninvalid_input / low_quality"),
        (3.9, 0.62, 1.9, 0.28, "Orchestrator (code)\nfixed order, error isolation"),
        (1.0, 0.18, 1.5, 0.28, "Form + policy\nagent"), (2.7, 0.18, 1.5, 0.28, "Estimate agent\n(txt / pdf)"), (4.4, 0.18, 1.5, 0.28, "Image agent\n(photo zone)"),
        (6.2, 0.40, 1.5, 0.28, "EvidenceStore\n(Pydantic)"),
        (8.0, 0.74, 1.6, 0.22, "Contract reasoner\nC-01..C-05"), (8.0, 0.46, 1.6, 0.22, "Fraud aggregator\nweighted signals"),
        (8.0, 0.18, 1.6, 0.22, "Auditor\ncitations exist?"), (8.0, -0.10, 1.6, 0.22, "Blind arbiter\nstore only"),
    ]
    for x, y, w, h, t in boxes:
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02", fc="#eef3fa", ec="#1f3a5f", lw=1))
        ax.text(x + w / 2, y + h / 2, t, ha="center", va="center", fontsize=6.8)
    arrows = [((1.5, .76), (1.9, .76)), ((3.5, .76), (3.9, .76)), ((4.85, .62), (4.85, .46)), ((4.85, .46), (3.45, .46)),
              ((4.85, .46), (5.15, .46)), ((5.8, .32), (6.2, .5)), ((7.7, .54), (8.0, .85)), ((7.7, .54), (8.0, .57)),
              ((8.8, .74), (8.8, .68)), ((8.8, .46), (8.8, .40)), ((8.8, .18), (8.8, .12))]
    for a, b in arrows:
        ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="->", lw=0.9, color="#1f3a5f"))
    ax.text(3.2, -0.14, "Output: decision JSON (decision, route, fraud score + signals, citations, confidence, explanation)", fontsize=6.8, ha="center")
    ax.set_xlim(-0.1, 9.8)
    ax.set_ylim(-0.2, 1.05)
    fig.savefig(path, dpi=170, bbox_inches="tight")
    plt.close(fig)


def fig_scores(path):
    rows = []
    for tag, m in (("dev", dev), ("hidden", hid), ("stress", stress)):
        for r in m["rows"]:
            rows.append((r["claim_id"].replace("CLM-", ""), r["got"]["fraud_score"], r["got"]["fraud_risk"], r["expected"]["fraud_risk"]))
    fig, ax = plt.subplots(figsize=(8.6, 3.0))
    col = {"low": "#4c9f70", "medium": "#e0a030", "high": "#c0392b", "unknown": "#8a8f98"}
    ax.bar(range(len(rows)), [r[1] for r in rows], color=[col[r[2]] for r in rows])
    ax.axhline(0.25, ls="--", lw=0.8, color="#e0a030")
    ax.axhline(0.50, ls="--", lw=0.8, color="#c0392b")
    ax.text(len(rows) - 0.5, 0.26, "medium 0.25", fontsize=6.5, ha="right")
    ax.text(len(rows) - 0.5, 0.51, "high 0.50", fontsize=6.5, ha="right")
    ax.set_xticks(range(len(rows)))
    ax.set_xticklabels([r[0] for r in rows], rotation=90, fontsize=6)
    ax.set_ylabel("fraud score", fontsize=8)
    ax.set_title("Fraud score per claim (colour = predicted risk level; grey = unknown/insufficient evidence)", fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=170)
    plt.close(fig)


fa, fs = REP / "_fig_arch.png", REP / "_fig_scores.png"
fig_architecture(fa)
fig_scores(fs)


def mrow(m):
    fh = m["fraud_high"]
    return [m["dataset"].split("/")[-1], m["n_claims"], f"{m['decision_accuracy']:.0%}", f"{m['route_accuracy']:.0%}",
            f"{m['fraud_risk_accuracy']:.0%}", f"{m['required_citations_recall']:.0%}", f"{m['citation_existence_rate']:.0%}",
            f"{m['human_review_rate']:.0%}", f"{fh['precision']:.2f} / {fh['recall']:.2f} / {fh['f1']:.2f}", len(m["unsafe_automatic"]),
            f"{m['latency_ms']['mean']:.2f} / {m['latency_ms']['p95']:.2f}"]


# ------------------------------------------------------------------ document
S = []
S += [Spacer(1, 1.2 * cm), P("VeriClaim", TITLE), P("Explainable and traceable automobile-claim triage", ss["Heading2"]),
      P("HackShield Graduate Hackathon E2 - Phase 1 report (AI challenge)"), Spacer(1, 0.5 * cm)]
S += [P("1. Team", H1), table([["Team name (as registered)", team["team_name"]]] +
                              [[f"Member {i + 1}", f"{m['name']} - {m['email']}"] for i, m in enumerate(team["members"])],
                              widths=[5 * cm, 11.5 * cm], header=False)]

S += [P("Contents: 1 Team - 2 Description - 3 Architecture - 4 Datasets - 5 Technologies - 6 Modifications - 7 Protocol - 8 Results - 9 Examples - 10 Fraud - 11 Decisions - 12 Time/cost/limits - 13 Challenges - 14 Letter - 15 Error states - 16 Fraud signals - 17 Self-assessment - Appendices A-C", SM)]
S += [P("2. Project description", H1),
      P("VeriClaim receives an automobile claim (form + attachments), extracts structured evidence from at least two modalities "
        "(claim form and repair estimate, plus a damage photo), identifies the applicable contract clauses, computes an explainable "
        "fraud-risk score and returns one of: <b>covered</b>, <b>not covered</b>, or <b>undetermined</b> routed to human review or fraud "
        "review. Every statement in the decision cites an <font face='Courier'>evidence_id</font> that exists in an EvidenceStore. "
        "Missing documents, contradictory information and invalid outputs are first-class states, not exceptions."),
      P("Design principle: <b>a slower but traceable decision is better than a fast opaque one</b>. We therefore chose deterministic, "
        "auditable components over a generative model, and made the system abstain (human review) whenever evidence is missing or "
        "ambiguous.")]

S += [P("3. Architecture and workflow", H1), Image(str(fa), width=17 * cm, height=6.5 * cm),
      P("Figure 1 - Pipeline. The orchestrator is plain Python: step order, error isolation and routing never depend on a model.", SM)]
S += bullets([
    "<b>Validation</b>: Pydantic claim schema, policy lookup, ISO dates, file existence/type/size. Failures become <i>invalid_input</i> / <i>low_quality</i>.",
    "<b>Specialist agents</b> write Evidence (id, source, field, value, confidence, raw reference). Each agent runs in an isolated try/except: a crash is recorded as <i>extraction_failed</i> and routes to a human.",
    "<b>Contract reasoner</b>: parses clauses C-01..C-05 from the contract; deterministic rules decide applicability (period, coverage list, exclusion, evidence requirement, deductible). A TF-IDF retriever handles incident types without a rule and abstains below a similarity threshold.",
    "<b>Fraud aggregator</b>: additive weighted signals, each citing its evidence; thresholds 0.25 (medium) and 0.50 (high). A high score only triggers <i>fraud review</i> (clause C-04: a signal is not proof).",
    "<b>Auditor + blind arbiter</b>: the arbiter reads only the EvidenceStore (tested by deleting every raw file before re-running it). The auditor rejects any decision citing an id absent from the store (<i>citation_invalid</i>) and downgrades it to human review.",
])

S += [P("4. Datasets and sources", H1), table([
    ["Dataset", "Source / licence", "Use"],
    ["data/synthetic-dataset (4 claims, 4 policies, contract)", "Challenge repository, fully synthetic", "Development and the mandatory test cases"],
    ["data/hidden-eval (14 claims)", "Authored by our team, synthetic (scripts/make_hidden_split.py)", "Edge cases written from the contract text before looking at output"],
    ["data/stress-eval (5 claims)", "Authored by our team, synthetic (scripts/make_stress_split.py)", "Adversarial cases labelled from ground truth, expected to expose limits"],
    ["VehiDE (13,945 photos, Apache-2.0 per its page)", "Recommended by the challenge; not downloaded or used in this version", "Future work for the image agent"],
], widths=[5.6 * cm, 5.7 * cm, 5.2 * cm]),
      P("No personal data, API key or unauthorised dataset is committed. All names, amounts and events are fictional.", SM)]

S += [P("5. Models, algorithms and technologies", H1)] + bullets([
    "Python 3.10+, Pydantic v2 (schemas, EvidenceStore, Decision), pytest; optional pypdf for PDF estimates.",
    "Estimate agent: regular expressions with locale-aware amount parsing (1 100,00 / 1.850,50), total-line preference, currency guard (a non-EUR estimate is refused rather than read as EUR).",
    "Image agent: file readability and damage zone from the photo label (placeholder behind a stable interface; a VehiDE detector can replace it without changing the EvidenceStore).",
    "Contract reasoner: rules + TF-IDF cosine retrieval (no external dependency). Fraud: rule-based weighted signals.",
    "<b>No LLM and no external service is used</b>; estimated cost per claim is 0 EUR and the system runs offline.",
])

S += [P("6. Modifications to the starter project", H1)] + bullets([
    "Added a complete package <font face='Courier'>src/vericlaim</font> (schemas, validation, agents, contract, fraud, arbiter, orchestrator, CLI, evaluator).",
    "Added two evaluation splits (hidden-eval, stress-eval) with generator scripts, 39 automated tests, a metrics/report pipeline and a README.",
    "Added a settlement-letter drafter (src/vericlaim/letter.py) that quotes only figures and clauses present in the EvidenceStore.",
    "Added an export of the EvidenceStore to the official contract (contracts/evidence-store.schema.json), validated by an automated test with jsonschema.",
    "Provided data (claims, policies, expected results, contract) were not modified.",
])

S += [PageBreak(), P("7. Test cases and experimental protocol", H1),
      P("The four supplied claims were used for development. To avoid tuning only on them we wrote a 14-claim <b>hidden-eval</b> split "
        "(labels fixed from the contract text before inspecting any output) and a 5-claim <b>stress-eval</b> split labelled from ground truth. "
        "The 39 pytest tests cover: the four supplied cases (decision, route, risk, required citations, deductible arithmetic), the blind-arbiter "
        "property, the citation validator, perturbations (missing file, unsupported type, negative amount, bad date, date outside the policy, "
        "inflated amount, crashing agents), the parsers and the retriever.")]
S += [table([["Supplied case", "Expected", "Observed"]] + [
    [r["claim_id"], f"{r['expected']['coverage_decision']} / {r['expected']['route']} / {r['expected']['fraud_risk']}",
     f"{r['got']['decision']} / {r['got']['route']} / {r['got']['fraud_risk']} (score {r['got']['fraud_score']:.2f}); cites {', '.join(r['got']['citations'][:4])}"]
    for r in dev["rows"]], widths=[2.6 * cm, 4.6 * cm, 9.3 * cm])]

S += [P("8. Results and evaluation metrics", H1),
      table([["Dataset", "N", "Dec. acc.", "Route acc.", "Risk acc.", "Cites req.", "Cites exist", "Human rate", "Fraud P / R / F1", "Unsafe auto", "ms mean / p95"]]
            + [mrow(dev), mrow(hid), mrow(stress)],
            widths=[2.5 * cm, 0.7 * cm, 1.1 * cm, 1.2 * cm, 1.1 * cm, 1.2 * cm, 1.2 * cm, 1.2 * cm, 2.6 * cm, 1.2 * cm, 2.1 * cm], font=7),
      P("<i>Unsafe auto</i> = automatic decisions where a human review was expected (the costly error). <i>Fraud P/R/F1</i> treats risk level "
        "'high' as the positive class.", SM), Spacer(1, 0.2 * cm), Image(str(fs), width=17 * cm, height=5.9 * cm)]

S += [P("Interpretation - read before trusting the numbers", H2)] + bullets([
    "<b>The 100% on the supplied and hidden splits is not evidence of generalisation.</b> The supplied cases were used to build the rules and we authored hidden-eval ourselves from the same contract text; it verifies robustness on edge cases, not independent accuracy.",
    "<b>The stress split is the honest signal.</b> Before fixes it scored "
    f"{stress_before['decision_accuracy']:.0%} decision accuracy with {len(stress_before['unsafe_automatic'])} unsafe automatic decisions; we then fixed two real bugs "
    f"(non-EUR currency read as EUR; French narrative ignored) and it rose to {stress['decision_accuracy']:.0%}. This is a regression-fix on 5 hand-made cases, not a benchmark.",
    "Samples are tiny (4 / 14 / 5): no confidence interval would be meaningful. Fraud precision/recall are computed on a handful of positives.",
    "Citation validity is 100% by construction (the auditor enforces it); required-citation recall measures whether the right clauses were cited.",
])

S += [P("9. Examples: correct predictions, errors and false positives", H1), table([
    ["Claim", "Outcome", "Why"],
    ["CLM-SYN-001 (correct)", "covered, automatic, eligible 1550 EUR", "Collision inside the policy period; estimate 1850 EUR minus 300 EUR deductible; cites C-01, C-05."],
    ["CLM-SYN-003 (correct)", "fraud review, risk high (0.85)", "Declared 9800 vs estimate 1850 (x5.3, +0.45), unverifiable wording 'alleged/overnight' (+0.20), 'major' damage vs small estimate (+0.20). Not an accusation: explanation states these are indicators."],
    ["CLM-SYN-004 (correct)", "not covered, automatic", "Mechanical failure excluded (C-02); the weak amount mismatch (+0.15) stays below the review threshold."],
    ["CLM-S-01 (<b>false negative</b>)", "covered, automatic, risk low", "A staged claim with perfectly consistent form, photo and estimate. None of our signals can see it; detecting it needs history, network or image-forensics data we do not have."],
    ["CLM-S-02 (<b>false positive</b>)", "human review, risk medium (0.45)", "Legitimate claim whose estimate is 2.2x the declaration (hidden damage found by the garage). The amount-mismatch signal fires; a human clears it. Cost: one avoidable review."],
], widths=[3.4 * cm, 4.2 * cm, 8.9 * cm])]

S += [P("10. Fraud-detection performance", H1),
      P(f"Dev: precision/recall/F1 for 'high' = {dev['fraud_high']['precision']:.2f}/{dev['fraud_high']['recall']:.2f}/{dev['fraud_high']['f1']:.2f}; "
        f"hidden-eval: {hid['fraud_high']['precision']:.2f}/{hid['fraud_high']['recall']:.2f}/{hid['fraud_high']['f1']:.2f}; "
        f"stress-eval: {stress['fraud_high']['precision']:.2f}/{stress['fraud_high']['recall']:.2f}/{stress['fraud_high']['f1']:.2f} "
        f"(confusion TP/FP/FN/TN = {stress['fraud_high']['tp']}/{stress['fraud_high']['fp']}/{stress['fraud_high']['fn']}/{stress['fraud_high']['tn']}). "
        "The score only detects <b>internal contradictions</b> (amount, date, narrative, photo zone, policy age). It cannot detect consistent fabrications. "
        "Thresholds (0.25 / 0.50) were set by hand, not learned, and no ROC analysis was possible with so few positives.")]

S += [P("11. Decision accuracy and human-review rate", H1),
      P(f"Coverage-decision accuracy: {dev['decision_accuracy']:.0%} (dev), {hid['decision_accuracy']:.0%} (hidden), {stress['decision_accuracy']:.0%} (stress). "
        f"Human-review rate: {dev['human_review_rate']:.0%} / {hid['human_review_rate']:.0%} / {stress['human_review_rate']:.0%}. "
        "The review rate is high on purpose: the design favours abstention over a confident wrong automatic decision. Every ambiguous case "
        "in the three splits can be routed to a human, and there are zero automatic decisions without a valid citation.")]

S += [P("12. Processing time, cost and limitations", H1), table([
    ["Item", "Value"],
    ["Pipeline latency", f"mean {dev['latency_ms']['mean']:.2f} ms, p95 {dev['latency_ms']['p95']:.2f} ms per claim (median of 20 runs, local CPU, excludes Python start-up)"],
    ["Estimated cost per claim", "0 EUR (no API, no GPU). An LLM or vision-model version would add latency and cost, which we did not measure."],
    ["Failure behaviour", "Agent crash, missing/invalid file, unreadable estimate, bad schema, unknown policy: all end in human review with an explicit error state."],
], widths=[4.2 * cm, 12.3 * cm])]
S += bullets([
    "No real image understanding: the image agent checks presence and the damage zone from the file label, not pixel content. VehiDE is not used.",
    "Estimate extraction is regex-based and tuned to simple text layouts; scanned PDFs need OCR (not implemented).",
    "English and French keywords only; the contract has five clauses, so coverage reasoning is rule-based and not general.",
    "Fraud signals are hand-weighted; consistent fabrications are invisible; thresholds were not calibrated on real data.",
    "Evaluation sets are tiny and partly self-authored; metrics are indicative only.",
    "The blind-arbiter property is verified by test, but the arbiter is rules (no model), so the usual 'LLM sees raw files' risk is not exercised.",
])

S += [P("13. Challenges and future improvements", H1)] + bullets([
    "Challenge: the labels invite overfitting on four cases; we mitigated with a second split and a deliberately adversarial third, and fixed the bugs it exposed.",
    "Challenge: separating <i>missing evidence</i> (unknown risk) from <i>low risk</i>; handled with an explicit 'unknown' level rather than a score of zero.",
    "Next: train/plug a VehiDE damage detector (zone, severity) behind the image-agent interface and cross-check severity against the estimate.",
    "Next: OCR for scanned estimates, currency conversion, claim-history and duplicate-photo checks, learned fraud scoring with calibration on labelled data.",
    "Next: LLM-based narrative extraction with a schema-validated output and regeneration loop, keeping the blind arbiter and the citation auditor unchanged.",
])


# ===================================================== extra sections (appendices)
S += [PageBreak(), P("14. Settlement letter (output layer)", H1),
      P("For every decision the system drafts a letter for adjuster approval. The letter is built only from the Decision and the EvidenceStore: "
        "amounts, deductible and clauses are copied from stored evidence, never generated. Rules: (a) accepted claims state the estimate, the "
        "deductible and the settled amount; (b) declines quote the exclusion clause; (c) missing evidence produces a request for documents; "
        "(d) a fraud review is <b>never described as fraud</b> to the policyholder (clause C-04) - the letter only announces an additional "
        "verification, and fraud signals stay in the internal decision file. A regression test caught a first version that leaked the fraud clause "
        "into the customer letter; it was fixed and is now covered by test_letter_fraud_review_never_accuses.")]
ex = (RES / "CLM-SYN-001.letter.txt")
if ex.exists():
    S += [P("Example (CLM-SYN-001):", H2)] + [P(l.replace("&", "&amp;").replace("<", "&lt;"), SM) for l in ex.read_text(encoding="utf-8").splitlines() if l.strip()]

S += [P("15. Error states and system behaviour", H1), table([
    ["State", "Trigger", "System behaviour"],
    ["invalid_input", "Bad schema/date, unknown policy, missing file, unsupported file type", "Claim is not assessed automatically; routed to human review with the reason"],
    ["low_quality", "Empty attachment", "Human review"],
    ["extraction_failed", "No amount found, non-EUR estimate, an agent crashes", "Failure is isolated to that agent; remaining steps still run; human review"],
    ["citation_invalid", "Decision cites an evidence id absent from the store", "Decision rejected by the auditor, downgraded to human review, invalid id removed"],
    ["needs_human_review", "Missing evidence (C-03), medium/high fraud risk, any ambiguity", "Route human_review or fraud_review; never an automatic accusation"],
], widths=[3.2 * cm, 6.3 * cm, 7.0 * cm]),
      P("The graph always runs to the end: a failing component becomes a state, not an exception.", SM)]

S += [P("16. Fraud signals and weights", H1), table([
    ["Signal", "Weight", "Fires when"],
    ["amount_mismatch_strong", "0.45", "declared and estimated amounts differ by more than x2"],
    ["amount_mismatch_weak", "0.15", "differ by more than x1.25"],
    ["hedged_narrative", "0.20", "description uses unverifiable wording (alleged, overnight, unwitnessed...)"],
    ["severity_vs_estimate", "0.20", "description claims major damage but the estimate is below 3000 EUR"],
    ["estimate_before_incident", "0.50", "estimate dated before the declared incident"],
    ["photo_vs_narrative", "0.30", "photo damage zone differs from the narrative zone"],
    ["recent_policy_start", "0.20", "incident within 30 days of policy start"],
], widths=[4.6 * cm, 1.6 * cm, 10.3 * cm]),
      P("Score = sum of weights capped at 1.0. Risk: low below 0.25, medium from 0.25, high from 0.50; 'unknown' when core evidence is missing. "
        "Weights are expert-set, not learned.", SM)]

S += [P("17. Self-assessment against the grading grid", H1), table([
    ["Criterion (points)", "Our position", "Honest gap"],
    ["Working prototype (25)", "Full pipeline, CLI, 39 tests, error states, letter", "No web portal or API server"],
    ["Multimodal approach (20)", "Form + estimate (txt/pdf) + photo, merged in one EvidenceStore", "Photo analysis is label-based, VehiDE detector not built; no audio"],
    ["Fraud and decision (15)", "Explainable weighted signals, clause citations, abstention", "Cannot detect consistent fabrications; no learned model"],
    ["Evaluation (15)", "3 splits, perturbations, latency, FP/FN examples", "Splits are tiny and partly self-authored"],
    ["Traceability (10)", "Every claim cites an existing evidence id; blind arbiter tested", "-"],
    ["Code and documentation (10)", "Typed modules, README, tests, reproducible scripts", "-"],
    ["Demo (5)", "CLI demo on CLM-SYN-001 and CLM-SYN-003", "No video/UI"],
], widths=[3.8 * cm, 7.2 * cm, 5.5 * cm])]

S += [PageBreak(), P("Appendix A. All evaluated claims", H1)]
for title, m in (("hidden-eval (14 claims)", hid), ("stress-eval (5 claims)", stress)):
    S += [P(title, H2), table([["Claim", "Expected (decision/route/risk)", "Got (score)", "OK"]] + [
        [r["claim_id"], f"{r['expected']['coverage_decision']}/{r['expected']['route']}/{r['expected']['fraud_risk']}",
         f"{r['got']['decision']}/{r['got']['route']}/{r['got']['fraud_risk']} ({r['got']['fraud_score']:.2f})",
         "yes" if r["decision_ok"] and r["route_ok"] and r["risk_ok"] and r["required_cites_ok"] else "NO"] for r in m["rows"]],
        widths=[2.6 * cm, 5.6 * cm, 7.0 * cm, 1.3 * cm], font=8)]
S += [P("Appendix B. How to reproduce", H1)] + [P(l, ParagraphStyle("code", parent=SM, fontName="Courier", fontSize=8)) for l in [
    "pip install -e \".[dev]\"", "pytest -q", "python -m vericlaim                      # decisions + letters in results/",
    "python -m vericlaim --claim CLM-SYN-003 --show-evidence", "python -m vericlaim.evaluate --dataset data/synthetic-dataset data/hidden-eval data/stress-eval",
    "python scripts/make_report.py"]]
S += [P("Appendix C. Repository layout", H1), table([
    ["Path", "Content"],
    ["src/vericlaim/", "schemas, validation, agents, contract, fraud, arbiter, letter, orchestrator, evaluate, cli"],
    ["tests/test_pipeline.py", "39 automated tests"],
    ["data/", "supplied synthetic dataset + our hidden-eval and stress-eval splits"],
    ["results/", "decision JSON, letters, metrics (json + markdown), example-decision.json"],
    ["scripts/", "split generators and report builder"],
    ["report/", "team.json and VeriClaim_Report.pdf"],
], widths=[4.5 * cm, 12 * cm])]

def _footer(canvas, doc_):
    canvas.saveState(); canvas.setFont("Helvetica", 7.5); canvas.setFillColor(colors.grey)
    canvas.drawString(2 * cm, 1.0 * cm, "VeriClaim - HackShield E2 - Team " + team["team_name"])
    canvas.drawRightString(A4[0] - 2 * cm, 1.0 * cm, f"Page {doc_.page}"); canvas.restoreState()

doc = SimpleDocTemplate(str(REP / "VeriClaim_Report.pdf"), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=1.8 * cm,
                        title="VeriClaim - HackShield E2 report", author=team["team_name"])
doc.build(S, onFirstPage=_footer, onLaterPages=_footer)
print("wrote", REP / "VeriClaim_Report.pdf")
