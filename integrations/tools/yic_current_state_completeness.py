"""Check that the current-state block names the handover, and keep the block's date current.

The block promises "read only this section and you know the present". The handover is the single
artifact that says what was finished, what awaits a decision, and what was never verified — so the
block must point at it, not merely at the counts.

This extends the completeness check: besides the G1 readiness verdict, the block must name the
handover and its three buckets.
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
    namesTheHandover = "YIC-terminal-state-2026-12-05.json" in block
    namesTheThreeBuckets = all(
        token in block for token in ("終えた", "判断待ち", "未検証")
    )

    checks = {
        "document": DOC,
        "blockPresent": bool(block),
        "blockDate": blockDate.isoformat() if blockDate else None,
        "ageDays": ageDays,
        "withinTolerance": ageDays is not None and -1 <= ageDays <= MAX_DAYS,
        "statesWhetherG1IsDecisionReady": statesReadiness,
        "namesTheHandover": namesTheHandover,
        "namesTheHandoverBuckets": namesTheThreeBuckets,
        "finding": (
            "先頭の「現在の状態」の節が、**Ownerが最も必要とするもの**を載めているか。"
            f"**G1の判断可能性: {statesReadiness}**、"
            f"**引き渡しへの言及: {namesTheHandover}**、"
            f"**引き渡しの3分類: {namesTheThreeBuckets}**、"
            f"**節の日付は{blockDate}で、{ageDays}日**（許容{MAX_DAYS}日）。"
            "**「ここだけ読めば分かる」という約束は、最も必要な事実がそこにあるときだけ果たされる。**"
        ),
    }
    passed = (
        bool(block) and statesReadiness and namesTheHandover and namesTheThreeBuckets
        and checks["withinTolerance"]
    )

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
            "Checks that the block states the G1 readiness verdict, names the handover with its three "
            "buckets, and is dated within seven days. It does not check every claim inside the block."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "blockDate": checks["blockDate"],
        "ageDays": ageDays,
        "readiness": statesReadiness,
        "handover": namesTheHandover,
        "buckets": namesTheThreeBuckets,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
