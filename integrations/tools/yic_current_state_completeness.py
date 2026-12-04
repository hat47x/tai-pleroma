"""Check that the current-state block states what the Owner most needs: whether G1 is decision-ready.

The block promises "read only this section and you know the present". Over this session the single
most actionable fact became whether G1's material is intact and undecided. If the block omits it,
a reader gets everything except the one thing they would act on.

Also checks the block's date is not stale by more than the tolerance, since a block labelled
"current" that is days old misleads.
"""

import argparse
import hashlib
import io
import json
import re
import time
from datetime import date
from pathlib import Path

DOC = "docs/yi-constellation/analysis/53-判定と残る前進.md"
MAX_DAYS = 7


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    text = (root / DOC).read_text(encoding="utf-8")

    start = text.find("## 現在の状態")
    end = text.find("## 1. ", start) if start >= 0 else -1
    block = text[start:end] if start >= 0 and end > start else ""

    headingMatch = re.search(r"## 現在の状態（(\d{4})-(\d{2})-(\d{2})", block)
    blockDate = None
    if headingMatch:
        blockDate = date(int(headingMatch.group(1)), int(headingMatch.group(2)),
                         int(headingMatch.group(3)))
    today = date.today()
    ageDays = (today - blockDate).days if blockDate else None

    statesReadiness = "判断可能" in block
    namesTheReceipts = "YIC-g1-decision-ready-2026-12-05.json" in block

    checks = {
        "document": DOC,
        "blockPresent": bool(block),
        "blockDate": blockDate.isoformat() if blockDate else None,
        "ageDays": ageDays,
        "withinTolerance": ageDays is not None and -1 <= ageDays <= MAX_DAYS,
        "statesWhetherG1IsDecisionReady": statesReadiness,
        "citesTheReadinessReceipt": namesTheReceipts,
        "finding": (
            "先頭の「現在の状態」の節について、**Ownerが最も必要とする事実（G1が判断可能か）を"
            f"書いているか**を点検した。**書いている: {statesReadiness}**、"
            f"**判定receiptを引用している: {namesTheReceipts}**。"
            f"**節の日付は{blockDate}で、今日から{ageDays}日**（許容{MAX_DAYS}日）。"
            "**「ここだけ読めば分かる」と約束した節が、いちばん必要な事実を落としていたら、約束は破れている。**"
        ),
    }
    passed = bool(block) and statesReadiness and namesTheReceipts and checks["withinTolerance"]

    receipt = {
        "schema": "tai.reference.yic-current-state-completeness/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 checking the current-state block's completeness and age",
        "command": "python integrations/tools/yic_current_state_completeness.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-current-state-completeness-2026-12-05.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Checks that the block states the G1 readiness verdict with its receipt and that its "
            "date is within seven days. It does not check every claim inside the block; the "
            "existing number-agreement check covers six of those."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "blockDate": checks["blockDate"],
        "ageDays": ageDays,
        "readiness": statesReadiness,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
