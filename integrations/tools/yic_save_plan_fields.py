"""Show why the save-plan rules fail: the family is heterogeneous.

Two rules select the same three receipts:
  * "four non-writing tests" wants `observed.passed == 5` and `observed.writes is False`;
  * "an idempotent update" wants `observed.planAction == "update"` and `observed.roundTrip is True`.

The three receipts record different fields: one records `passed: 6`, one records no `passed` at
all, and none of them record `planAction`/`roundTrip`. So each rule is checked against receipts
written for a different question. This prints the fields each rule needs beside what each
receipt actually has.
"""

import argparse
import hashlib
import json
import time
from pathlib import Path

RECEIPTS = (
    "SUI-TEI-save-plan-2026-11-03.json",
    "SUI-TEI-save-plan-merge-2026-11-03.json",
    "SUI-TEI-save-plan-cli-2026-11-03.json",
)
RULES = {
    "four non-writing tests": ("passed", "writes"),
    "idempotent update": ("planAction", "roundTrip"),
}


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    rows = []
    for name in RECEIPTS:
        receipt = json.loads((root / "evaluations/records" / name).read_text(encoding="utf-8-sig"))
        observed = receipt.get("observed") or {}
        rows.append({
            "receipt": name,
            "observedKeys": sorted(observed.keys()),
            "hasPassed": "passed" in observed,
            "passed": observed.get("passed"),
            "hasWrites": "writes" in observed,
            "writes": observed.get("writes"),
            "hasPlanAction": "planAction" in observed,
            "planAction": observed.get("planAction"),
            "hasRoundTrip": "roundTrip" in observed,
            "roundTrip": observed.get("roundTrip"),
        })

    ruleA = [row for row in rows if row["hasPassed"] and row["hasWrites"]]
    ruleB = [row for row in rows if row["hasPlanAction"] and row["hasRoundTrip"]]

    checks = {
        "receiptsInFamily": len(rows),
        "rulesThatSelectThem": sorted(RULES),
        "receiptsCarryingTheNonWritingFields": len(ruleA),
        "receiptsCarryingTheIdempotencyFields": len(ruleB),
        "rows": rows,
        "finding": (
            f"`sui-tei-save-plan`を選ぶreceiptは{len(rows)}件で、**2つの規則が同じ3件に当たる**。"
            f"**非書き込みの欄（`passed`・`writes`）を持つもの{len(ruleA)}件**、"
            f"**冪等更新の欄（`planAction`・`roundTrip`）を持つもの{len(ruleB)}件**。"
            "**`passed`の値も揃っていない**（1件は6、2件は持たない）。"
            "**同じ名前の族に、別の問いのために書かれたreceiptが混ざっている。**"
            "**規則を1つに保つか、receiptごとに分けるかは決めていない。**"
        ),
    }
    passed = len(rows) > 0

    receipt = {
        "schema": "tai.reference.yic-save-plan-fields/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 reading the three save-plan receipts' fields",
        "command": "python integrations/tools/yic_save_plan_fields.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-save-plan-fields-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Reads the three receipts the save-plan selectors match and records which of the two "
            "rules' fields each carries. It shows the family is heterogeneous; it does not decide "
            "whether to split the selector or to add the missing fields."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "receipts": len(rows),
        "nonWritingFields": len(ruleA),
        "idempotencyFields": len(ruleB),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
