"""Verify that the G1 packet's §5 evidence classification matches the evidence receipt, and that
every cited observation still exists.

§5 says "D1・D4・D6は観測を持ち、D2・D3・D5は文書だけ". The classification lives in
`YI-g1-evidence-2026-11-11.json` as `hasObservation` per decision. If the packet's prose and the
receipt disagree, one of them misleads the Owner about how well-grounded each decision is.

Also: an observation whose file is gone is not an observation the Owner can inspect.
"""

import argparse
import hashlib
import io
import json
import re
import time
from pathlib import Path

PACKET = "docs/yi-constellation/analysis/18-G1レビューパケット.md"
EVIDENCE = "evaluations/records/YI-g1-evidence-2026-11-11.json"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    receipt = json.loads((root / EVIDENCE).read_text(encoding="utf-8"))
    decisions = (receipt.get("observed") or {}).get("decisions") or []

    # Normalise decisions into a comparable form.
    rows = []
    for item in decisions:
        cited = item.get("evidencePresent") or []
        missing = []
        for entry in cited:
            path = entry.get("path")
            if path and not (root / path).exists():
                missing.append(path)
        rows.append({
            "id": item.get("id"),
            "hasObservation": item.get("hasObservation"),
            "observationCount": item.get("observationCount"),
            "citedEvidenceCount": len(cited),
            "citedButMissing": missing,
        })

    # What the packet's §5 prose says.
    packet = (root / PACKET).read_text(encoding="utf-8")
    # Find the §5 line that cites the evidence receipt, then split it at "は文書だけ".
    prose = None
    for line in packet.splitlines():
        if "YI-g1-evidence-2026-11-11.json" not in line or "観測を持ち" not in line:
            continue
        head, _, rest = line.partition("観測を持ち")
        # Only the ids between the opening clause and the boundary belong to the first group.
        start = head.rfind("うち")
        firstGroup = head[start:] if start >= 0 else head
        secondGroup = rest.split("は文書だけ")[0]
        prose = (firstGroup, secondGroup)
        break
    proseWithObservation = re.findall(r"D\d", prose[0]) if prose else []
    proseDocumentOnly = re.findall(r"D\d", prose[1]) if prose else []

    receiptWith = [row["id"] for row in rows if row["hasObservation"]]
    receiptWithout = [row["id"] for row in rows if not row["hasObservation"]]

    disagreements = []
    if prose:
        if sorted(proseWithObservation) != sorted(receiptWith):
            disagreements.append({
                "kind": "withObservation",
                "packetSays": proseWithObservation,
                "receiptSays": receiptWith,
            })
        if sorted(proseDocumentOnly) != sorted(receiptWithout):
            disagreements.append({
                "kind": "documentOnly",
                "packetSays": proseDocumentOnly,
                "receiptSays": receiptWithout,
            })

    missingFiles = [f"{row['id']}:{path}" for row in rows for path in row["citedButMissing"]]
    noEvidence = [row["id"] for row in rows if row["citedEvidenceCount"] == 0]

    checks = {
        "evidenceReceipt": EVIDENCE,
        "decisions": rows,
        "withObservationPerTheReceipt": receiptWith,
        "documentOnlyPerTheReceipt": receiptWithout,
        "proseFound": bool(prose),
        "proseLineExcerpt": (prose[0][-140:] if prose else ""),
        "proseDisagreements": disagreements,
        "citedEvidenceMissing": missingFiles,
        "decisionsWithNoCitedEvidence": noEvidence,
        "finding": (
            f"G1の証拠点検のreceiptでは、**観測を持つ判断は{receiptWith}**、"
            f"**文書だけの判断は{receiptWithout}**である。"
            f"パケット§5の散文: 観測{proseWithObservation}・文書{proseDocumentOnly}。"
            f"**食い違い{len(disagreements)}件**。"
            f"**引用された証拠のうち、ファイルが見つからないもの{len(missingFiles)}件**。"
            f"**証拠を1件も挙げていない判断{len(noEvidence)}件**（{noEvidence}）。"
            "**Ownerが読むのは散文と表であり、receiptの分類が正しいとは限らない。**"
        ),
    }
    passed = bool(prose) and not disagreements and not missingFiles

    out = {
        "schema": "tai.reference.yic-g1-evidence-classification/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 comparing the G1 packet's evidence prose with its receipt",
        "command": "python integrations/tools/yic_g1_evidence_classification.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-g1-evidence-classification-2026-12-05.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Compares the packet's one prose sentence about which decisions hold observations with "
            "the receipt's per-decision flags, and checks that cited evidence files exist. It does "
            "not judge whether the observations are sufficient."
        ),
    }
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "receiptWith": receiptWith,
        "receiptWithout": receiptWithout,
        "proseWith": proseWithObservation,
        "disagreements": len(disagreements),
        "missing": len(missingFiles),
        "noEvidence": noEvidence,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
