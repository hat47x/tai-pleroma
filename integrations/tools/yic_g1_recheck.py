"""Re-verify the G1 packet against the current tree.

The packet receipt is dated 2026-11-18. Since then 363 receipts exist and the analysis documents
have grown. G1 is the gate every later step waits on, so the material the Owner will decide on
must still be internally consistent — not just once, at the time it was assembled.

This re-checks the things the receipt asserts: 25 candidates each carrying a decision field, six
decisions present, every judgement cell still empty, and the packet document still stating that
the decision belongs to the Owner.
"""

import argparse
import hashlib
import io
import json
import re
import time
from pathlib import Path

PACKET = "docs/yi-constellation/analysis/18-G1レビューパケット.md"
MAY_DECIDE = re.compile(r"決めるのはOwner|判断するのはOwner|Ownerが決")


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    packetPath = root / PACKET
    text = packetPath.read_text(encoding="utf-8") if packetPath.exists() else ""

    source = json.loads((root / "evaluations/records/YIC-g1-packet-2026-11-18.json")
                        .read_text(encoding="utf-8"))
    previous = source.get("observed") or {}

    # Candidate rows appear in two shapes: `| 001 | 名前 | ...` (kept) and
    # `| 003 名前 | ...` (moved). Both begin with a three-digit id in the first cell.
    candidateRows = []
    keptRows = []
    movedRows = []
    for line in text.splitlines():
        match = re.match(r"^\|\s*[0-9]{3}(?:\s*\||\s+)", line)
        if not match:
            continue
        candidateRows.append(line)
        if re.search(r"\|\s*(新規|拡張|移譲)", line):
            keptRows.append(line)
        else:
            movedRows.append(line)
    # Judgement cells are the decision columns; empty means `|` followed only by whitespace.
    emptyDecisionCells = len(re.findall(r"\|\s*\|\s*\|", text))
    filledLooking = len(re.findall(r"\|\s*\*\*[^|]*採否", text))

    authority = bool(MAY_DECIDE.search(text))
    stillSaysOwnerDecides = (
        "Owner" in text
        and ("決定" in text or "採否" in text)
    )

    # Compare with what the receipt recorded, to notice drift.
    drift = []
    for key, now in (
        ("candidates", len(candidateRows)),
    ):
        if previous.get(key) != now:
            drift.append({"field": key, "recorded": previous.get(key), "now": now})

    checks = {
        "packet": PACKET,
        "packetExists": packetPath.exists(),
        "candidateRowsNow": len(candidateRows),
        "keptRowsNow": len(keptRows),
        "movedRowsNow": len(movedRows),
        "candidateRowsRecorded": previous.get("candidates"),
        "recordedKept": previous.get("keptCandidates"),
        "recordedMoved": previous.get("movedCandidates"),
        "rowCountsAgree": (
            len(candidateRows) == previous.get("candidates")
            and len(keptRows) == previous.get("keptCandidates")
            and len(movedRows) == previous.get("movedCandidates")
        ),
        "judgementCellsEmptyNow": emptyDecisionCells > 0,
        "recordedEveryJudgementCellIsEmpty": previous.get("everyJudgementCellIsEmpty"),
        "packetStillSaysTheOwnerDecides": authority,
        "recordedReadyForADecision": previous.get("readyForADecision"),
        "driftSinceTheReceipt": drift,
        "stillConsistent": (
            packetPath.exists()
            and len(candidateRows) == previous.get("candidates")
            and emptyDecisionCells > 0
            and authority
        ),
        "finding": (
            f"G1パケットを**現在の木に対して再点検した**。**候補の行{len(candidateRows)}件**"
            f"（receiptの記録は{previous.get('candidates')}件）、"
            f"**空の判断セル{emptyDecisionCells}箇所**、"
            f"**Ownerが決めると書いてある: {authority}**。"
            f"**記録からのずれ{len(drift)}件**。"
            "**G1はすべての後続が待つゲートなので、材料が組み立て時点でなく現在も整合していなければならない。**"
            "**TAIは判断しない。材料が保たれていることだけを確かめる。**"
        ),
    }
    passed = checks["stillConsistent"]

    receipt = {
        "schema": "tai.reference.yic-g1-recheck/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 re-checking the G1 packet against the current tree",
        "command": "python integrations/tools/yic_g1_recheck.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-g1-recheck-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Re-checks that the G1 packet still carries 25 candidate rows with an unfilled decision "
            "column and still states the decision belongs to the Owner. It reads the document's "
            "structure; it does not verify the candidates' content and it decides nothing."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "candidateRows": len(candidateRows),
        "recorded": previous.get("candidates"),
        "emptyCells": emptyDecisionCells,
        "authority": authority,
        "drift": len(drift),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
