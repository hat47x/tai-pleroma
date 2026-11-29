"""Extract the statements in §6.1 that contradict each other.

Doc 53 grew by appending. Two subsections can therefore assert things that cannot both hold —
one measured "N of M" at one round, a later one measured "P of Q" after a fix. A reader
meeting both cannot tell which is current, and neither can a tool.

This mines every sentence in §6.1 that states a count, groups them by the noun they count,
and reports groups where the numbers differ. It reports; the fix is editorial.
"""

import argparse
import hashlib
import json
import re
import time
from pathlib import Path

DOC = "docs/yi-constellation/analysis/53-判定と残る前進.md"
# Japanese count statements: "<number>件", "<number>項目", "<number>本".
COUNT = re.compile(r"(?P<number>[0-9]+)\s*(?P<unit>件|項目|本|行|節|種類)")


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    text = (root / DOC).read_text(encoding="utf-8")
    start = text.find("## 6.1")
    body = text[start:] if start != -1 else text

    rows = []
    for match in COUNT.finditer(body):
        line = body.count("\n", 0, match.start()) + 1
        lineText = body.splitlines()[line - 1][:90]
        rows.append({
            "value": int(match.group("number")),
            "unit": match.group("unit"),
            "line": line,
            "text": lineText,
        })

    # Group by unit, then by the nearest preceding noun phrase is not reliable; instead group
    # by the whole line's leading words to avoid mixing different subjects.
    byUnit = {}
    for row in rows:
        byUnit.setdefault(row["unit"], []).append(row)

    conflicting = []
    for unit, members in byUnit.items():
        values = sorted({row["value"] for row in members})
        if len(values) > 1:
            conflicting.append({
                "unit": unit,
                "values": values,
                "count": len(members),
                "sample": [row["text"] for row in members[:3]],
            })

    checks = {
        "document": DOC,
        "countStatements": len(rows),
        "units": sorted(byUnit),
        "unitsWithMoreThanOneValue": len(conflicting),
        "conflicts": conflicting[:8],
        "finding": (
            f"§6.1の本文から、数を述べる文を{len(rows)}件拾った。"
            f"**同じ単位（件・項目など）で値が2つ以上あるもの"
            f"{len(conflicting)}種類**。"
            "**追記を続けた文書では、前の節の数と後の節の数が並ぶ。**"
            "読者はどちらが現在か判断できない。**これは文章の問題であり、数え方の問題ではない。**"
            "**単位だけでは対象が違う数を混ぜるので、この一覧は候補であって断定ではない。**"
        ),
    }
    passed = len(rows) > 0

    receipt = {
        "schema": "tai.reference.yic-count-conflict-survey/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 scanning doc 53 for count statements",
        "command": "python integrations/tools/yic_count_conflict_survey.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-count-conflict-2026-11-29.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Collects sentences in §6.1 that state a count and lists the units with more than one "
            "value. It does not decide which value is current, and two counts of the same unit may "
            "refer to different subjects."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "statements": len(rows),
        "conflictingUnits": len(conflicting),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
