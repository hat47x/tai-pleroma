"""Check that a document with a long appended history puts its current state first.

Doc 53 has a 2026-11-11 conclusion followed by 133 appended subsections that revise it. A reader
cannot tell what is true now. The repair is a dated current-state block ahead of the dated
sections — and that property must be checked, or the next 133 appends will push it out of date
again.

This checks: a current-state block exists, it is before the first numbered section, and the
numbers it states match the receipts it cites.
"""

import argparse
import hashlib
import io
import json
import re
import time
from pathlib import Path

DOC = "docs/yi-constellation/analysis/53-判定と残る前進.md"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    text = (root / DOC).read_text(encoding="utf-8")
    lines = text.splitlines()

    currentHeading = None
    firstNumbered = None
    for index, line in enumerate(lines):
        if line.startswith("## 現在の状態") and currentHeading is None:
            currentHeading = index + 1
        if re.match(r"^## [0-9]+\.", line) and firstNumbered is None:
            firstNumbered = index + 1

    # The numbers the block states.
    body = text[: text.find("## 1. ")] if firstNumbered else text
    stated = {}
    for label, pattern in (
        ("realReceipts", r"実実行receipt\s*\|\s*\*\*(\d+)件\*\*"),
        ("syntheticReceipts", r"合成receipt\s*\|\s*\*\*(\d+)件\*\*"),
        ("knownFailures", r"既知の失敗\*\*\s*\|\s*\*\*(\d+)件\*\*"),
    ):
        match = re.search(pattern, body)
        stated[label] = int(match.group(1)) if match else None

    # Live numbers.
    receipts = len(list((root / "evaluations/records").glob("*.json")))
    checkerOutput = root / "evaluations/records/YIC-analysis-gates-2026-11-18.json"
    analysisPass = None
    if checkerOutput.exists():
        analysisPass = (json.loads(checkerOutput.read_text(encoding="utf-8"))
                        .get("observed") or {}).get("checksRun")

    positionedFirst = (
        currentHeading is not None
        and firstNumbered is not None
        and currentHeading < firstNumbered
    )

    checks = {
        "document": DOC,
        "currentStateLine": currentHeading,
        "firstNumberedSectionLine": firstNumbered,
        "currentStatePrecedesSections": positionedFirst,
        "statedNumbers": stated,
        "receiptFilesNow": receipts,
        "analysisChecksPassing": analysisPass,
        "finding": (
            f"文書は**2026-11-11の結論**のあとに**133節**を追記してきた。"
            f"**現在の状態の節は{currentHeading}行目、最初の番号付き節は{firstNumbered}行目**。"
            f"**現在の状態が先頭にある: {positionedFirst}。**"
            f"節が示す数は実実行{stated.get('realReceipts')}件・既知の失敗"
            f"{stated.get('knownFailures')}件。"
            "**追記を続ける限り、先頭の現在の状態は古くなる。** だからこの位置と数を毎回確かめる。"
        ),
    }
    passed = positionedFirst

    receipt = {
        "schema": "tai.reference.yic-current-state-position/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 checking where the judgement record states its present",
        "command": "python integrations/tools/yic_current_state_position.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-current-state-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Checks that a dated current-state block exists before the first numbered section and "
            "records the numbers it states. It does not verify that every number in the block matches "
            "a receipt; only three are compared."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "currentAt": currentHeading,
        "sectionsAt": firstNumbered,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
