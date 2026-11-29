"""Check that no receipt's `date` predates its file-name date.

The verdict said the name is stale and the `date` field is right. A stronger check of that
claim: if the field records a later run, then the field date should never be *earlier* than
the name date. If any receipt had `date` earlier than its name, the direction of the
mismatch would contradict the verdict.

This tests the direction across all 141, which is a check on the conclusion rather than on
the evidence behind it.
"""

import argparse
import hashlib
import json
import time
from pathlib import Path

VERDICT = "evaluations/records/YIC-name-date-verdict-2026-11-29.json"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    rows = json.loads((root / VERDICT).read_text(encoding="utf-8"))["observed"]["rowsDetail"]

    fieldLater = []
    fieldEarlier = []
    same = []
    for row in rows:
        name = row["nameDate"]
        field = row["fieldDate"]
        if field > name:
            fieldLater.append(row)
        elif field < name:
            fieldEarlier.append(row)
        else:
            same.append(row)

    checks = {
        "verdictReceipt": VERDICT,
        "rows": len(rows),
        "dateLaterThanName": len(fieldLater),
        "dateEarlierThanName": len(fieldEarlier),
        "equalDates": len(same),
        "earlierRows": [
            {"receipt": row["receipt"], "nameDate": row["nameDate"], "fieldDate": row["fieldDate"]}
            for row in fieldEarlier
        ],
        "directionIsConsistent": not fieldEarlier,
        "finding": (
            f"名前と`date`が食い違う{len(rows)}件で、**`date`が名前より後のもの"
            f"{len(fieldLater)}件**、**前のもの{len(fieldEarlier)}件**、同じ{len(same)}件。"
            + (
                "**方向が揃っている。** 名前が古く、`date`が新しい。**『名前が古い』という結論を"
                "全件で裏づけている。**"
                if not fieldEarlier
                else "**方向が揃っていない。結論を見直す必要がある。**"
            )
        ),
    }
    passed = not fieldEarlier and len(rows) > 0

    receipt = {
        "schema": "tai.reference.yic-name-date-direction/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 comparing the two dates' order across all 141",
        "command": "python integrations/tools/yic_name_date_direction.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-name-date-direction-2026-11-29.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Compares the order of the name date and the date field for every mismatch and asserts "
            "the field is never earlier. It tests the direction the verdict rests on; it does not "
            "re-derive the verdict, and equal dates cannot occur in a mismatch by definition."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "rows": len(rows),
        "fieldLater": len(fieldLater),
        "fieldEarlier": len(fieldEarlier),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
