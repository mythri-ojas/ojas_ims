"""Reconcile unique P022 catalogue identities against accepted phase evidence."""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CATALOGUE = ROOT / "docs" / "P022_UAT_SCENARIO_CATALOGUE.md"
OUT = Path(__file__).resolve().parent

PLANNED = {
    "AUTH": 25,
    "DASH": 20,
    "ENQ": 30,
    "COURSE": 15,
    "FAC": 20,
    "BATCH": 25,
    "ADM": 30,
    "PAY": 40,
    "RCT": 25,
    "DUES": 55,
    "FUP": 45,
    "EXP": 50,
    "REC": 25,
    "FCOMP": 45,
    "UFIN": 50,
    "CENTRE": 30,
    "UX": 20,
    "E2E": 15,
}


def catalogue_ids() -> list[str]:
    text = CATALOGUE.read_text(encoding="utf-8")
    found = []
    seen = set()
    for sid in re.findall(r"`(UAT-[A-Z0-9]+-\d{3})`", text):
        prefix = sid.split("-")[1]
        if prefix not in PLANNED:
            continue
        if sid in seen:
            continue
        seen.add(sid)
        found.append(sid)
    return found


def matrix_ids(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    result = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.search(r"`?(UAT-[A-Z0-9]+-\d{3})`?", line)
        if not match or not line.strip().startswith("|"):
            continue
        sid = match.group(1)
        status = "PASS" if "PASS" in line else ("NOT EXECUTED" if "NOT EXECUTED" in line else "")
        if status:
            result[sid] = status
    return result


def json_status(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    result = {}
    for row in json.loads(path.read_text(encoding="utf-8")):
        sid = row.get("scenario_id", "")
        if re.fullmatch(r"UAT-[A-Z0-9]+-\d{3}", sid):
            result[sid] = row.get("technical_status") or row.get("status") or ""
    return result


def main() -> None:
    ids = catalogue_ids()
    evidence = {}
    sources = [
        ROOT / "docs" / "P022_B1_SCENARIO_EXECUTION_MATRIX.md",
        ROOT / "docs" / "P022_B2_SCENARIO_EXECUTION_MATRIX.md",
        ROOT / "docs" / "P022_B3_SCENARIO_EXECUTION_MATRIX.md",
        ROOT / "docs" / "P022_B4_SCENARIO_EXECUTION_MATRIX.md",
        ROOT / "docs" / "P022_B5_SCENARIO_EXECUTION_MATRIX.md",
    ]
    jsons = [
        ROOT / "docs" / "verification" / "p022-b1" / "scenario-results.json",
        ROOT / "docs" / "verification" / "p022-b2" / "scenario-results.json",
        ROOT / "docs" / "verification" / "p022-b3" / "scenario-results.json",
        ROOT / "docs" / "verification" / "p022-b4" / "scenario-results.json",
        ROOT / "docs" / "verification" / "p022-b5" / "scenario-results.json",
        ROOT / "docs" / "verification" / "p022-ba" / "scenario-results.json",
    ]
    for path in sources:
        for sid, status in matrix_ids(path).items():
            evidence.setdefault(sid, {"status": status, "sources": []})
            if status == "PASS":
                evidence[sid]["status"] = "PASS"
            evidence[sid]["sources"].append(path.name)
    for path in jsons:
        for sid, status in json_status(path).items():
            evidence.setdefault(sid, {"status": status, "sources": []})
            if status == "PASS":
                evidence[sid]["status"] = "PASS"
            evidence[sid]["sources"].append(path.parent.name + "/scenario-results.json")

    rows = []
    by_prefix = defaultdict(Counter)
    for sid in ids:
        prefix = sid.split("-")[1]
        rec = evidence.get(sid)
        status = rec["status"] if rec else "NOT EXECUTED"
        if status not in {"PASS", "FAIL", "BLOCKED", "NOT EXECUTED", "NOT APPLICABLE", "RETEST PASS"}:
            status = status or "NOT EXECUTED"
        rows.append(
            {
                "scenario_id": sid,
                "prefix": prefix,
                "technical_status": status,
                "evidence": rec["sources"] if rec else [],
                "human_review_status": "PENDING HUMAN REVIEW",
            }
        )
        by_prefix[prefix][status] += 1

    counts = Counter(row["technical_status"] for row in rows)
    prefix_counts = {prefix: dict(by_prefix[prefix]) for prefix in PLANNED}
    missing_planned = {
        prefix: PLANNED[prefix] - sum(1 for sid in ids if sid.split("-")[1] == prefix)
        for prefix in PLANNED
    }
    summary = {
        "catalogue_unique": len(ids),
        "planned_total": sum(PLANNED.values()),
        "status_counts": dict(counts),
        "prefix_counts": prefix_counts,
        "planned_delta": missing_planned,
        "not_executed_ids": [row["scenario_id"] for row in rows if row["technical_status"] != "PASS"],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "catalogue-reconciliation.json").write_text(
        json.dumps({"summary": summary, "rows": rows}, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
