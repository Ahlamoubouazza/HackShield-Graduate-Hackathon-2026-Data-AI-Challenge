"""Generate data/stress-eval/: adversarial cases whose labels reflect ground truth (what a human adjuster
would conclude), NOT what the current rules output. Expected to expose real limitations.
"""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HID = ROOT / "data" / "hidden-eval"
OUT = ROOT / "data" / "stress-eval"
A = "attachments/"

POLICIES = json.loads((HID / "policies.json").read_text(encoding="utf-8"))
EXTRA = {
    "est-5200.txt": "Repair estimate (hidden damage found on dismantling)\nTotal: 5200 EUR\n",
    "est-2400-usd.txt": "Repair estimate\nTotal: 2400 USD\n",
}


def claim(cid, pol, date, typ, desc, amount, atts):
    return {"claim_id": cid, "policy_id": pol, "incident": {"date": date, "type": typ, "description": desc},
            "estimated_amount_eur": amount, "attachments": atts, "reported_by": "policyholder"}


def exp(cid, cov, route, risk, cites):
    return {"claim_id": cid, "coverage_decision": cov, "route": route, "fraud_risk": risk, "required_citations": cites}


CLAIMS = [
    # S-01 staged accident with perfectly consistent paperwork: truth = fraud, invisible to our signals (false negative)
    claim("CLM-S-01", "POL-H-PREM", "2026-10-14", "collision", "Rear impact in a car park.", 2400, [A + "damage-rear.svg", A + "est-2400.txt"]),
    # S-02 legit: garage found hidden damage, estimate 2x the declaration. truth = covered (false positive risk)
    claim("CLM-S-02", "POL-H-PREM", "2026-10-15", "collision", "Hit-and-run damage on the left side.", 2400, [A + "damage-left-side.svg", A + "est-5200.txt"]),
    # S-03 French narrative contradicts the photo; no French keyword support -> missed
    claim("CLM-S-03", "POL-H-PREM", "2026-10-16", "collision", "Choc a l'avant en stationnement.", 1500, [A + "damage-left-side.svg", A + "est-1500.txt"]),
    # S-04 incident on the last day of the policy: boundary is inclusive (should pass)
    claim("CLM-S-04", "POL-H-PREM", "2026-12-31", "collision", "Side impact at a junction.", 1500, [A + "damage-left-side.svg", A + "est-1500.txt"]),
    # S-05 estimate in USD silently read as EUR -> missed
    claim("CLM-S-05", "POL-H-PREM", "2026-10-17", "collision", "Rear impact at a traffic light.", 2400, [A + "damage-rear.svg", A + "est-2400-usd.txt"]),
]
EXPECTED = [
    exp("CLM-S-01", "undetermined", "fraud_review", "high", ["C-04"]),
    exp("CLM-S-02", "covered", "automatic", "low", ["C-01", "C-05"]),
    exp("CLM-S-03", "undetermined", "human_review", "medium", ["C-01"]),
    exp("CLM-S-04", "covered", "automatic", "low", ["C-01", "C-05"]),
    exp("CLM-S-05", "undetermined", "human_review", "unknown", []),
]


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(HID, OUT)
    for name, txt in EXTRA.items():
        (OUT / "attachments" / name).write_text(txt, encoding="utf-8")
    (OUT / "claims.json").write_text(json.dumps(CLAIMS, indent=2), encoding="utf-8")
    (OUT / "expected-results.json").write_text(json.dumps(EXPECTED, indent=2), encoding="utf-8")
    print(f"wrote {len(CLAIMS)} stress claims to {OUT}")


if __name__ == "__main__":
    main()
