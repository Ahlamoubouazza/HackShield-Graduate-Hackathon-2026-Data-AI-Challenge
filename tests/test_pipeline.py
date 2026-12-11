"""Automated tests: 4 supplied cases, hidden split, perturbations, blind arbiter, citation validator."""
import copy
import json
import shutil
from pathlib import Path

import pytest

from vericlaim.agents import parse_estimate_text, zone_from_description, zone_from_name
from vericlaim.arbiter import arbiter, audit
from vericlaim.contract import retrieve
from vericlaim.orchestrator import load_dataset, run_claim
from vericlaim.schemas import Decision, Evidence, EvidenceStore

ROOT = Path(__file__).resolve().parents[1]
DEV = ROOT / "data" / "synthetic-dataset"
HIDDEN = ROOT / "data" / "hidden-eval"


@pytest.fixture(scope="module")
def dev():
    claims, policies, clauses, expected = load_dataset(DEV)
    return {c["claim_id"]: c for c in claims}, policies, clauses, {e["claim_id"]: e for e in expected}


def _run(dev, cid, **kw):
    claims, policies, clauses, _ = dev
    return run_claim(claims[cid], policies, clauses, DEV, **kw)


# ----------------------------------------------------------- the 4 supplied cases
@pytest.mark.parametrize("cid", ["CLM-SYN-001", "CLM-SYN-002", "CLM-SYN-003", "CLM-SYN-004"])
def test_supplied_case_matches_expected(dev, cid):
    res = _run(dev, cid)
    exp = dev[3][cid]
    d = res.decision
    assert d.decision == exp["coverage_decision"]
    assert d.route == exp["route"]
    assert d.fraud_risk == exp["fraud_risk"]
    for c in exp["required_citations"]:
        assert c in d.citations
    assert all(res.store.has(c) for c in d.citations)  # every citation exists in the EvidenceStore


def test_001_deductible_applied(dev):
    d = _run(dev, "CLM-SYN-001").decision
    assert d.eligible_amount_eur == 1850 - 300


def test_003_no_automatic_accusation(dev):
    d = _run(dev, "CLM-SYN-003").decision
    assert d.route == "fraud_review" and d.decision == "undetermined" and d.needs_human_review
    assert "not proof" in d.explanation  # C-04: a signal is not proof


def test_004_cites_exclusion_clause(dev):
    assert "C-02" in _run(dev, "CLM-SYN-004").decision.citations


def test_decision_json_is_valid_schema(dev):
    d = _run(dev, "CLM-SYN-001").decision
    Decision.model_validate(json.loads(d.model_dump_json()))


# ------------------------------------------------------------------ hidden split
def test_hidden_split_all_cases():
    if not HIDDEN.exists():
        pytest.skip("run scripts/make_hidden_split.py first")
    claims, policies, clauses, expected = load_dataset(HIDDEN)
    exp = {e["claim_id"]: e for e in expected}
    for raw in claims:
        d = run_claim(raw, policies, clauses, HIDDEN).decision
        e = exp[raw["claim_id"]]
        assert (d.decision, d.route, d.fraud_risk) == (e["coverage_decision"], e["route"], e["fraud_risk"]), raw["claim_id"]
        for c in e["required_citations"]:
            assert c in d.citations, raw["claim_id"]


def test_no_automatic_decision_without_citation():
    claims, policies, clauses, _ = load_dataset(HIDDEN)
    for raw in claims:
        d = run_claim(raw, policies, clauses, HIDDEN).decision
        if d.route == "automatic":
            assert d.citations, raw["claim_id"]


# ------------------------------------------------------ blind arbiter (EvidenceStore only)
def test_arbiter_runs_without_raw_files(dev, tmp_path):
    """Copy dataset, run pipeline, DELETE every raw attachment, re-run the arbiter on the stored evidence."""
    work = tmp_path / "ds"
    shutil.copytree(ROOT / "data", work)
    claims, policies, clauses, _ = load_dataset(work / "synthetic-dataset")
    res = run_claim(claims[0], policies, clauses, work / "synthetic-dataset")
    shutil.rmtree(work / "sample-claim")  # raw pieces gone
    again = arbiter(EvidenceStore.model_validate(res.store.model_dump()))
    assert again.decision == res.decision.decision and again.route == res.decision.route
    assert again.citations == res.decision.citations


# --------------------------------------------------------------- citation validator
def test_auditor_rejects_unknown_citation(dev):
    res = _run(dev, "CLM-SYN-001")
    bad = res.decision.model_copy(update={"citations": res.decision.citations + ["ev-does-not-exist"]})
    assert audit(res.store, bad) == ["ev-does-not-exist"]


def test_orchestrator_downgrades_on_invalid_citation(dev, monkeypatch):
    import vericlaim.orchestrator as orch

    def bad_arbiter(store):
        d = arbiter(store)
        return d.model_copy(update={"citations": d.citations + ["ev-ghost"]})

    claims, policies, clauses, _ = dev
    res = run_claim(claims["CLM-SYN-001"], policies, clauses, DEV, agent_overrides={"arbiter": bad_arbiter})
    assert res.decision.route == "human_review" and res.decision.decision == "undetermined"
    assert "citation_invalid" in res.decision.error_states
    assert "ev-ghost" not in res.decision.citations


# ------------------------------------------------------------ perturbations / robustness
def _perturbed(dev, cid, mutate):
    claims, policies, clauses, _ = dev
    raw = copy.deepcopy(claims[cid])
    mutate(raw)
    return run_claim(raw, policies, clauses, DEV)


def test_missing_attachment_file_goes_to_human(dev):
    res = _perturbed(dev, "CLM-SYN-001", lambda r: r["attachments"].append("../sample-claim/nope.svg"))
    assert res.decision.route == "human_review" and "invalid_input" in res.decision.error_states


def test_unsupported_file_type(dev):
    res = _perturbed(dev, "CLM-SYN-001", lambda r: r["attachments"].append("../sample-claim/x.exe"))
    assert "invalid_input" in res.decision.error_states and res.decision.route == "human_review"


def test_bad_schema_negative_amount(dev):
    res = _perturbed(dev, "CLM-SYN-001", lambda r: r.update(estimated_amount_eur=-5))
    assert res.decision.route == "human_review" and "invalid_input" in res.decision.error_states


def test_bad_date_format(dev):
    res = _perturbed(dev, "CLM-SYN-001", lambda r: r["incident"].update(date="17/11/2026"))
    assert res.decision.route == "human_review"


def test_incident_outside_policy_period_not_covered(dev):
    res = _perturbed(dev, "CLM-SYN-001", lambda r: r["incident"].update(date="2025-06-01"))
    assert res.decision.decision == "not_covered" and "C-01" in res.decision.citations


def test_inflated_amount_triggers_fraud_review(dev):
    res = _perturbed(dev, "CLM-SYN-001", lambda r: r.update(estimated_amount_eur=15000))
    assert res.decision.fraud_risk in {"medium", "high"} and res.decision.route != "automatic"


def test_agent_crash_is_isolated(dev):
    def boom(*a, **k):
        raise RuntimeError("model unavailable")

    res = _run(dev, "CLM-SYN-001", agent_overrides={"estimate_agent": boom})
    assert "estimate_agent" in res.agent_failures
    assert res.decision.route == "human_review" and "extraction_failed" in res.decision.error_states


def test_image_agent_crash_does_not_block_documented_claim(dev):
    def boom(*a, **k):
        raise RuntimeError("vision model down")

    res = _run(dev, "CLM-SYN-001", agent_overrides={"image_agent": boom})
    assert "image_agent" in res.agent_failures
    assert res.decision.route == "human_review"  # we surface the failure rather than hide it


# ------------------------------------------------------------------- unit tests
def test_evidence_store_rejects_duplicates():
    s = EvidenceStore(claim_id="X")
    s.add(Evidence(evidence_id="a", source="form", field="f", value=1))
    with pytest.raises(ValueError):
        s.add(Evidence(evidence_id="a", source="form", field="f", value=2))


@pytest.mark.parametrize("text,amount", [
    ("Total: 1850 EUR", 1850.0), ("Total 1 100,00 EUR", 1100.0), ("Parts 200 EUR\nLabour 900 EUR", 900.0),
    ("Total: 1.850,50 €", 1850.5), ("nothing here", None)])
def test_estimate_parser(text, amount):
    assert parse_estimate_text(text)[0] == amount


def test_zone_helpers():
    assert zone_from_name("damage-left-side.svg") == "side"
    assert zone_from_description("Front impact at low speed") == "front"


def test_retriever_ranks_exclusion_for_mechanical():
    _, _, clauses, _ = load_dataset(DEV)
    assert retrieve("mechanical failure engine", clauses, 1)[0][0] == "C-02"
    assert retrieve("deductible subtracted", clauses, 1)[0][0] == "C-05"


# ------------------------------------------------- regression tests from the stress split
def test_foreign_currency_is_not_read_as_eur():
    from vericlaim.agents import detect_foreign_currency
    assert detect_foreign_currency("Total: 2400 USD") == "USD"
    assert detect_foreign_currency("Total: 2400 EUR") is None
    assert detect_foreign_currency("Total 1850") is None


def test_french_zone_vocabulary():
    assert zone_from_description("Choc à l'avant en stationnement.") == "front"
    assert zone_from_description("Choc arrière.") == "rear"
    assert zone_from_description("Choc côté gauche") == "side"


# ------------------------------------------------------------------ settlement letter
def test_letter_covered_has_amount_and_clauses(dev):
    from vericlaim.letter import draft_letter
    res = _run(dev, "CLM-SYN-001")
    txt = draft_letter(res.decision, res.store)
    assert "1550" in txt and "C-05" in txt and "C-01" in txt


def test_letter_decline_cites_exclusion(dev):
    from vericlaim.letter import draft_letter
    res = _run(dev, "CLM-SYN-004")
    assert "C-02" in draft_letter(res.decision, res.store)


def test_letter_fraud_review_never_accuses(dev):
    from vericlaim.letter import draft_letter
    res = _run(dev, "CLM-SYN-003")
    txt = draft_letter(res.decision, res.store).lower()
    assert "fraud" not in txt and "additional verification" in txt


def test_letter_cites_only_existing_evidence():
    claims, policies, clauses, _ = load_dataset(HIDDEN)
    from vericlaim.letter import draft_letter
    for raw in claims:
        res = run_claim(raw, policies, clauses, HIDDEN)
        txt = draft_letter(res.decision, res.store)
        assert all(res.store.has(c) for c in res.decision.citations) and txt.strip()


# --------------------------------------------- regression: real supplied estimate (French, dated 2026-11-18)
def test_real_estimate_format_parsed():
    txt = ("DOCUMENT SYNTHETIQUE - DEVIS DE REPARATION\nReference: DEV-001\nMontant total TTC: 1850 EUR\nDate du devis: 2026-11-18\n")
    assert parse_estimate_text(txt) == (1850.0, "2026-11-18")


def test_short_gap_estimate_date_is_not_a_fraud_signal(dev):
    d = _run(dev, "CLM-SYN-004").decision  # estimate dated 10 days before the incident in the supplied pack
    assert "estimate_before_incident" not in d.fraud_signals and d.route == "automatic"


# ----------------------------------------- official EvidenceStore contract (contracts/evidence-store.schema.json)
def test_exported_evidence_store_matches_official_schema():
    import jsonschema
    from vericlaim.export import to_contract
    schema_path = ROOT / "contracts" / "evidence-store.schema.json"
    if not schema_path.exists():
        pytest.skip("contracts/evidence-store.schema.json not present")
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    for ds in (DEV, HIDDEN):
        claims, policies, clauses, _ = load_dataset(ds)
        for raw in claims:
            res = run_claim(raw, policies, clauses, ds)
            jsonschema.validate(to_contract(res.store), schema)  # raises on any violation


def test_contract_consistency_status(dev):
    from vericlaim.export import to_contract
    assert to_contract(_run(dev, "CLM-SYN-001").store)["consistency"]["status"] == "consistent"
    assert to_contract(_run(dev, "CLM-SYN-003").store)["consistency"]["status"] == "inconsistent"
    assert to_contract(_run(dev, "CLM-SYN-002").store)["consistency"]["status"] == "ambiguous"
