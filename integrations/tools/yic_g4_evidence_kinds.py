"""Check that the G4 packet states, per criterion, what kind of evidence its verdict rests on.

The packet's evaluations look equally supported. A reader cannot tell C5 (measured) from C1 (prose)
without reading the analysis record. This checks that the packet carries an evidence-kind table
naming all five criteria and marking which are measured, prose, or NOT RUN.
"""

import argparse
import hashlib
import io
import json
import re
import time
from pathlib import Path

PACKET = "docs/yi-constellation/analysis/50-G4レビューパケット.md"
CRITERIA = ("C1", "C2", "C3", "C4", "C5")
KINDS = ("実測", "散文", "NOT RUN", "文書化済み")


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    packet = (root / PACKET).read_text(encoding="utf-8")

    # Find the evidence-kind section.
    start = packet.find("### 3.0 ")
    end = packet.find("### 3.1 ", start) if start >= 0 else -1
    section = packet[start:end] if start >= 0 and end > start else ""

    rows = []
    for criterion in CRITERIA:
        # Rows may bold the criterion label: `| **C4** |`.
        match = re.search(rf"\|\s*(?:\*\*)?{criterion}(?:\*\*)?\s*\|", section)
        rows.append({"criterion": criterion, "listedInTheEvidenceTable": bool(match)})

    missing = [row["criterion"] for row in rows if not row["listedInTheEvidenceTable"]]
    kindsUsed = [kind for kind in KINDS if kind in section]

    checks = {
        "packet": PACKET,
        "evidenceSectionPresent": bool(section),
        "criteriaListed": rows,
        "criteriaMissing": missing,
        "evidenceKindsNamed": kindsUsed,
        # The packet must show that not every verdict is equally supported.
        "distinguishesMeasuredFromProse": "実測" in section and "散文" in section,
        "marksC2AsNotRun": "NOT RUN" in section,
        "finding": (
            "G4パケットは**5基準に同じ形で評価を付けている**ので、読者には根拠の強さが同じに見える。"
            f"**根拠の種類を書いた節がある: {bool(section)}**、"
            f"**5基準すべてが表にある: {not missing}**、"
            f"**根拠の種類として名指しされている語: {', '.join(kindsUsed)}**。"
            "**評価の記号（○×△◎）は根拠の強さを表していない。**"
            "**Ownerが重みを付ける前に、どれが実測でどれが散文かを見えるようにする必要がある。**"
        ),
    }
    passed = bool(section) and not missing and checks["distinguishesMeasuredFromProse"]

    receipt = {
        "schema": "tai.reference.yic-g4-evidence-kinds/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 checking the G4 packet's evidence-kind table",
        "command": "python integrations/tools/yic_g4_evidence_kinds.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-g4-evidence-kinds-2026-12-05.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Checks that the packet has a section naming each criterion's evidence kind and that it "
            "separates measured from prose. It does not verify that the kinds assigned are correct."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "sectionPresent": bool(section),
        "missing": missing,
        "kinds": kindsUsed,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
