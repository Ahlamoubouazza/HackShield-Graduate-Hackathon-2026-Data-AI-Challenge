"""Generate data/hidden-eval/: 14 synthetic claims + labels, written BEFORE looking at system output.

Purpose: measure generalisation on cases that were not used to tune thresholds/rules.
Same schema as data/synthetic-dataset. All data fictional.
"""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "hidden-eval"
ATT = OUT / "attachments"

POLICIES = [
    {"policy_id": "POL-H-PREM", "product": "auto-premium", "effective_from": "2026-01-01", "effective_to": "2026-12-31",
     "coverage": ["collision_damage", "theft", "glass"], "deductible_eur": 500},
    {"policy_id": "POL-H-STD", "product": "auto-standard", "effective_from": "2026-06-01", "effective_to": "2026-12-31",
     "coverage": ["collision_damage"], "deductible_eur": 750},
    {"policy_id": "POL-H-BASIC", "product": "auto-basic", "effective_from": "2026-01-01", "effective_to": "2026-12-31",
     "coverage": ["third_party_liability"], "deductible_eur": 0},
    {"policy_id": "POL-H-FUT", "product": "auto-standard", "effective_from": "2026-12-01", "effective_to": "2027-11-30",
     "coverage": ["collision_damage"], "deductible_eur": 400},
]

ESTIMATES = {  # file -> text
    "est-2400.txt": "Repair estimate\nLabour: 900 EUR\nParts: 1500 EUR\nTotal: 2400 EUR\n",
    "est-600.txt": "Repair estimate\nTotal: 600 EUR\n",
    "est-1100.txt": "Repair estimate\nTotal: 1 100,00 EUR\n",
    "est-1500.txt": "Repair estimate\nParts: 1000 EUR\nTotal: 1500 EUR\n",
    "est-1200-dated-before.txt": "Repair estimate dated 2026-08-01\nTotal: 1200 EUR\n",
    "est-garbage.txt": "Estimate pending. Call the garage for details.\n",
    "est-3800.txt": "Repair estimate\nTotal: 3800 EUR\n",
    "empty.txt": "",
}
SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50"><rect width="100" height="50"/></svg>'
IMAGES = ["damage-left-side.svg", "damage-front-bumper.svg", "damage-rear.svg"]

D = {"coll": "collision"}


def claim(cid, pol, date, typ, desc, amount, atts):
    return {"claim_id": cid, "policy_id": pol,
            "incident": {"date": date, "type": typ, "description": desc},
            "estimated_amount_eur": amount, "attachments": atts, "reported_by": "policyholder"}


def exp(cid, cov, route, risk, cites):
    return {"claim_id": cid, "coverage_decision": cov, "route": route, "fraud_risk": risk, "required_citations": cites}


CLAIMS, EXPECTED = [], []


def add(c, e):
    CLAIMS.append(c)
    EXPECTED.append(e)


A = "attachments/"
add(claim("CLM-H-01", "POL-H-PREM", "2026-09-10", "collision", "Rear impact in a car park.", 2400, [A + "damage-rear.svg", A + "est-2400.txt"]),
    exp("CLM-H-01", "covered", "automatic", "low", ["C-01", "C-05"]))
add(claim("CLM-H-02", "POL-H-PREM", "2026-08-02", "glass", "Cracked windscreen on motorway.", 400, [A + "damage-front-bumper.svg"]),
    exp("CLM-H-02", "undetermined", "human_review", "unknown", []))
add(claim("CLM-H-03", "POL-H-FUT", "2026-11-10", "collision", "Side impact at a junction.", 1500, [A + "damage-left-side.svg", A + "est-1500.txt"]),
    exp("CLM-H-03", "not_covered", "automatic", "low", ["C-01"]))
add(claim("CLM-H-04", "POL-H-PREM", "2026-10-05", "collision", "Front impact.", 1800, []),
    exp("CLM-H-04", "undetermined", "human_review", "unknown", ["C-03"]))
add(claim("CLM-H-05", "POL-H-PREM", "2026-10-20", "collision", "Rear impact at a traffic light.", 1200, [A + "damage-rear.svg", A + "est-1200-dated-before.txt"]),
    exp("CLM-H-05", "undetermined", "fraud_review", "high", ["C-01", "C-04"]))
add(claim("CLM-H-06", "POL-H-PREM", "2026-10-22", "collision", "Damage discovered after an unwitnessed overnight event.", 7000, [A + "damage-left-side.svg", A + "est-1500.txt"]),
    exp("CLM-H-06", "undetermined", "fraud_review", "high", ["C-01", "C-04"]))
add(claim("CLM-H-07", "POL-H-PREM", "2026-09-30", "mechanical_failure", "Gearbox failure on the road.", 3800, [A + "est-3800.txt"]),
    exp("CLM-H-07", "not_covered", "automatic", "low", ["C-02"]))
add(claim("CLM-H-08", "POL-H-PREM", "2026-10-03", "collision", "Side impact.", 1500, [A + "does-not-exist.svg", A + "est-1500.txt"]),
    exp("CLM-H-08", "undetermined", "human_review", "unknown", []))
add(claim("CLM-H-09", "POL-H-PREM", "2026-10-03", "collision", "Side impact.", 1500, [A + "unsupported.bin", A + "est-1500.txt"]),
    exp("CLM-H-09", "undetermined", "human_review", "unknown", []))
add(claim("CLM-H-10", "POL-UNKNOWN", "2026-10-03", "collision", "Side impact.", 1500, [A + "damage-left-side.svg", A + "est-1500.txt"]),
    exp("CLM-H-10", "undetermined", "human_review", "unknown", []))
add(claim("CLM-H-11", "POL-H-PREM", "2026-10-03", "collision", "Front impact.", 1500, [A + "damage-front-bumper.svg", A + "est-garbage.txt"]),
    exp("CLM-H-11", "undetermined", "human_review", "unknown", []))
add(claim("CLM-H-12", "POL-H-STD", "2026-09-15", "collision", "Minor scrape on the left side.", 600, [A + "damage-left-side.svg", A + "est-600.txt"]),
    exp("CLM-H-12", "covered", "automatic", "low", ["C-01", "C-05"]))
add(claim("CLM-H-13", "POL-H-PREM", "2026-11-02", "collision", "Lateral impact while parking.", 1000, [A + "damage-left-side.svg", A + "est-1100.txt"]),
    exp("CLM-H-13", "covered", "automatic", "low", ["C-01", "C-05"]))
add(claim("CLM-H-14", "POL-H-PREM", "2026-10-12", "collision", "Front impact at low speed.", 1500, [A + "damage-left-side.svg", A + "est-1500.txt"]),
    exp("CLM-H-14", "undetermined", "human_review", "medium", ["C-01"]))  # photo/narrative zone contradiction (0.30) = medium


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "contracts").mkdir(parents=True)
    ATT.mkdir()
    for name, txt in ESTIMATES.items():
        (ATT / name).write_text(txt, encoding="utf-8")
    for name in IMAGES:
        (ATT / name).write_text(SVG, encoding="utf-8")
    (ATT / "unsupported.bin").write_bytes(b"MZ")
    (OUT / "claims.json").write_text(json.dumps(CLAIMS, indent=2), encoding="utf-8")
    (OUT / "policies.json").write_text(json.dumps(POLICIES, indent=2), encoding="utf-8")
    (OUT / "expected-results.json").write_text(json.dumps(EXPECTED, indent=2), encoding="utf-8")
    src = ROOT / "data" / "synthetic-dataset" / "contracts" / "auto-policy-synthetic.md"
    shutil.copy(src, OUT / "contracts" / "auto-policy-synthetic.md")
    print(f"wrote {len(CLAIMS)} hidden-eval claims to {OUT}")


if __name__ == "__main__":
    main()
