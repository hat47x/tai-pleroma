"""Check that the post-G1 procedure's recording section (§9) can actually be filled in.

The procedure tells whoever acts after the Owner decides to record: the decider, the date, the
target, the decision summary, and the condition for proceeding (see §1 step 3, which points at the
packet's §9). If the receipt or document that section writes into does not exist, the recording
step fails at the moment of recording.

This resolves the recording target named by the procedure and confirms the fields it asks for are
present in it.
"""

import argparse
import hashlib
import io
import json
import re
import time
from pathlib import Path

PROCEDURE = "docs/yi-constellation/analysis/52-G1後の手順.md"
PACKET = "docs/yi-constellation/analysis/18-G1レビューパケット.md"
# The fields the procedure asks the recorder to fill.
REQUIRED_FIELDS = ("判断者", "日付", "対象", "決定の要約", "次に進む条件")


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    procedure = (root / PROCEDURE).read_text(encoding="utf-8")
    packetPath = root / PACKET
    packet = packetPath.read_text(encoding="utf-8") if packetPath.exists() else ""

    # 1. The procedure names the packet as where the decision is recorded.
    namesPacket = "18-G1レビューパケット.md" in procedure
    # 2. The packet exists.
    packetExists = packetPath.exists()
    # 3. The packet has a §9 where the record is made.
    hasSectionNine = re.search(r"^##\s*9[.\s]", packet, re.M) is not None
    # 4. The fields the procedure names are present in that section.
    sectionNine = ""
    if hasSectionNine:
        start = packet.find("## 9")
        following = re.search(r"^##\s*10", packet[start:], re.M)
        sectionNine = packet[start:start + following.start()] if following else packet[start:]
    missingFields = [field for field in REQUIRED_FIELDS if field not in sectionNine]

    checks = {
        "procedure": PROCEDURE,
        "recordingTarget": PACKET,
        "procedureNamesTheTarget": namesPacket,
        "targetExists": packetExists,
        "targetHasARecordingSection": hasSectionNine,
        "requiredFields": list(REQUIRED_FIELDS),
        "missingFields": missingFields,
        "recordingIsPossible": (
            namesPacket and packetExists and hasSectionNine and not missingFields
        ),
        "finding": (
            "手順書は、判断の記録先を「G1パケットの§9」と案内する。"
            f"**手順書が記録先を指しているか: {namesPacket}**、"
            f"**記録先が在るか: {packetExists}**、"
            f"**§9の記録欄があるか: {hasSectionNine}**、"
            f"**手順書が挙げる欄{len(REQUIRED_FIELDS)}個のうち欠けているもの{len(missingFields)}件**"
            + (f"（{', '.join(missingFields)}）" if missingFields else "")
            + "。**記録の瞬間は、共有の余裕が最少の瞬間である。**"
            "**そこに書く場所と欄があるかを、判断の前に確かめる。**"
        ),
    }
    passed = checks["recordingIsPossible"]

    receipt = {
        "schema": "tai.reference.yic-g1-recording-target/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 checking the post-G1 procedure's recording target",
        "command": "python integrations/tools/yic_g1_recording_target.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-g1-recording-target-2026-12-06.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Checks that the recording target the procedure names exists and has a section with the "
            "fields the procedure asks for. It does not verify that filling them would be correct."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "namesTarget": namesPacket,
        "targetExists": packetExists,
        "hasSectionNine": hasSectionNine,
        "missingFields": missingFields,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
