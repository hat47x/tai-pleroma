"""Verify that the G1 packet's §5 evidence classification matches the evidence receipt, that
every cited observation still exists, and that each decision's evidence note cites the
measurement belonging to that decision.

§5 says "D1・D4・D6は観測を持ち、D2・D3・D5は文書だけ". The classification lives in
`YI-g1-evidence-2026-11-11.json` as `hasObservation` per decision. If the packet's prose and the
receipt disagree, one of them misleads the Owner about how well-grounded each decision is.

Also: an observation whose file is gone is not an observation the Owner can inspect.
And an evidence note filed under the wrong decision moves the Owner's attention to the wrong
question; that defect existed in the packet from 2026-11-11 to 2026-12-09.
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

# Which decision each measurement receipt belongs under. A receipt cited under another
# decision is a misplaced note, not a new argument for that decision.
RECEIPT_OWNERS = {
    "YI-context-handoff": {"D1"},
    "YI-centre-handoff": {"D1"},
    "YI-stage3-inventory": {"D1"},
    "YI-naming-radius": {"D2"},
    "YI-sho-actual": {"D3", "D6"},
    "YI-danger-units": {"D4"},
    "YI-publication-refusal": {"D4"},
    "YI-acceptance-authority": {"D5"},
    "YI-empty-reference": {"D6"},
}
REQUIRED_RECEIPTS = {
    "D1": {"YI-stage3-inventory", "YI-context-handoff", "YI-centre-handoff"},
    "D2": {"YI-naming-radius"},
    "D3": {"YI-sho-actual"},
    "D4": {"YI-danger-units", "YI-publication-refusal"},
    "D5": {"YI-acceptance-authority"},
    "D6": {"YI-empty-reference"},
}
DECISION_HEADING = re.compile(r"^### (D[1-6]) .+$", re.M)


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def receipt_stem(relative):
    """`evaluations/records/YI-sho-actual-2026-11-11.json` -> `YI-sho-actual`."""
    stem = Path(relative).name
    return re.sub(r"-20\d\d-\d\d-\d\d\.json$", "", stem)


def decision_blocks(packet):
    """Return {D1..D6: block text}, each trimmed at the next decision or `## ` heading."""
    matches = list(DECISION_HEADING.finditer(packet))
    blocks = {}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(packet)
        block = packet[match.start():end]
        cut = re.search(r"^## ", block, re.M)
        if cut:
            block = block[:cut.start()]
        blocks[match.group(1)] = block
    return blocks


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
    packet_path = root / PACKET
    packet = packet_path.read_text(encoding="utf-8")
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

    # Where each decision's note places its measurement links. The Owner reads the
    # decision's own section; a link filed under the next question is not read there.
    blocks = decision_blocks(packet)
    citations = {}
    brokenLinks = []
    for decision_id, block in blocks.items():
        cited = set()
        for target in re.findall(r"\]\(([^)]+)\)", block):
            marker = "evaluations/records/"
            if marker in target:
                cited.add(target[target.index(marker):])
                if not (packet_path.parent / target).is_file():
                    brokenLinks.append({"decision": decision_id, "target": target})
        citations[decision_id] = sorted(cited)

    missingDecisions = sorted(set(REQUIRED_RECEIPTS) - set(blocks))
    requiredMissing = []
    for decision_id, cited in citations.items():
        required = REQUIRED_RECEIPTS.get(decision_id, set())
        present = {receipt_stem(relative) for relative in cited}
        for stem in sorted(required - present):
            requiredMissing.append({"decision": decision_id, "receipt": stem})

    placementErrors = []
    for decision_id, cited in citations.items():
        for relative in cited:
            owners = RECEIPT_OWNERS.get(receipt_stem(relative))
            if owners is None:
                placementErrors.append({
                    "decision": decision_id,
                    "receipt": relative,
                    "problem": "no owner is declared for this receipt",
                })
            elif decision_id not in owners:
                placementErrors.append({
                    "decision": decision_id,
                    "receipt": relative,
                    "problem": f"belongs to {sorted(owners)}",
                })
    withoutCitation = [decision_id for decision_id, cited in citations.items() if not cited]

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
        "citationsPerDecision": citations,
        "citationPlacementErrors": placementErrors,
        "decisionsWithoutACitation": withoutCitation,
        "missingDecisions": missingDecisions,
        "requiredReceiptsMissing": requiredMissing,
        "brokenCitationLinks": brokenLinks,
        "finding": (
            f"G1の証拠点検のreceiptでは、**観測を持つ判断は{receiptWith}**、"
            f"**文書だけの判断は{receiptWithout}**である。"
            f"パケット§5の散文: 観測{proseWithObservation}・文書{proseDocumentOnly}。"
            f"**食い違い{len(disagreements)}件**。"
            f"**引用された証拠のうち、ファイルが見つからないもの{len(missingFiles)}件**。"
            f"**証拠を1件も挙げていない判断{len(noEvidence)}件**（{noEvidence}）。"
            f"**判断の節に置かれた測定リンクの誤配置{len(placementErrors)}件**、"
            f"**測定へのリンクが無い判断{len(withoutCitation)}件**（{withoutCitation}）。"
            f"**欠けている判断{len(missingDecisions)}件**（{missingDecisions}）、"
            f"**必須receiptの欠落{len(requiredMissing)}件**、"
            f"**解決しないリンク{len(brokenLinks)}件**。"
            "**Ownerが読むのは散文と表であり、receiptの分類が正しいとは限らない。**"
            "**測定リンクが別の判断の節にあれば、Ownerはその判断の根拠を読めない。**"
        ),
    }
    passed = (
        bool(prose)
        and not disagreements
        and not missingFiles
        and not placementErrors
        and not withoutCitation
        and not missingDecisions
        and not requiredMissing
        and not brokenLinks
    )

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
            "the receipt's per-decision flags, checks that cited evidence files exist, and checks "
            "that each decision's own section cites the receipts that belong to it (all six "
            "decisions, no cross-decision citation, no broken relative link). It does not judge "
            "whether the observations are sufficient or whether a quoted fact is accurate."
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
