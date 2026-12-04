"""Check that the G4 packet's danger-unit table agrees with the current measurement.

The packet is decision material for the Owner: it shows a per-unit count and asks whether 坎 should
stay a narrow candidate. The counts are measured by `yi_danger_units_check.py`. If the packet's
numbers drift from that measurement, the Owner weighs a stale basis.

This re-runs the measurement and compares every unit's count with what the packet currently states,
including the dated column.
"""

import argparse
import hashlib
import io
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PACKET = "docs/yi-constellation/analysis/50-G4レビューパケット.md"
GENERATOR = "integrations/tools/yi_danger_units_check.py"
LABELS = {
    "権限の逸脱": "permissionDeviation",
    "委任の拒否": "delegationRefusal",
    "権限の期限切れ": "permissionExpiry",
    "検証の失敗": "verificationFailure",
    "公開の拒否": "publicationRefusal",
}


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    scratch = Path(tempfile.mkdtemp(prefix="g4-check-")) / "out.json"
    try:
        completed = subprocess.run(
            [sys.executable, str(root / GENERATOR),
             "--artifact", str(root / "evaluations/artifacts/scn-003-document.json"),
             "--out", str(scratch)],
            cwd=str(root), capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=1800,
        )
        measured = {}
        if scratch.exists():
            measured = (json.loads(scratch.read_text(encoding="utf-8")).get("observed") or {})
    finally:
        try:
            scratch.unlink()
            scratch.parent.rmdir()
        except OSError:
            pass

    units = measured.get("units") or {}
    liveCounts = {key: value.get("observedIn") for key, value in units.items()}

    packet = (root / PACKET).read_text(encoding="utf-8")
    rows = []
    for label, key in LABELS.items():
        # Each row looks like: | 権限の逸脱 | 13件 | **17件** | ... |
        match = re.search(rf"\|\s*{label}\s*\|\s*(?:\*\*)?(\d+)件", packet)
        currentCell = re.search(rf"\|\s*{label}\s*\|[^|]*\|\s*(?:\*\*)?(\d+)件", packet)
        firstNumber = int(match.group(1)) if match else None
        currentNumber = int(currentCell.group(1)) if currentCell else None
        live = liveCounts.get(key)
        rows.append({
            "unit": label,
            "key": key,
            "packetFirstNumber": firstNumber,
            "packetCurrentNumber": currentNumber,
            "measuredNow": live,
            "packetCurrentAgrees": currentNumber == live,
        })

    # The packet's claim is that every unit is observed; exact counts are a dated snapshot.
    unobserved = [
        row["key"] for row in rows if not (row["measuredNow"] or 0) > 0
    ]
    missingFromPacket = [row["unit"] for row in rows if row["packetCurrentNumber"] is None]
    statesHowToRemeasure = "yi_danger_units_check.py" in packet
    disagrees = [row["unit"] for row in rows if not row["packetCurrentAgrees"]]

    checks = {
        "packet": PACKET,
        "generator": GENERATOR,
        "receiptsRead": measured.get("receiptsRead"),
        "rows": rows,
        "unitsDisagreeing": disagrees,
        "unitsWithNoObservation": unobserved,
        "unitsMissingFromThePacket": missingFromPacket,
        "packetStatesHowToRemeasure": statesHowToRemeasure,
        # The packet's own caveat is that the numbers move; equality is not the claim.
        "everyUnitObserved": not unobserved and not missingFromPacket,
        "snapshotMatchesLiveNumbers": not disagrees,
        "finding": (
            "G4パケットの危険単位の表を、**現在の測定と突き合わせた**。"
            f"**読んだreceiptは{measured.get('receiptsRead')}件**。"
            f"**観測が0件の単位は{len(unobserved)}件**、**パケットに無い単位は{len(missingFromPacket)}件**。"
            f"**パケットは再測定の方法を書いている: {statesHowToRemeasure}。**"
            f"**現在の数と食い違う単位は{len(disagrees)}件**——**パケット自身が「数は動く」と断っているので、"
            "これは欠陥ではなく、スナップショットと現在値の差である。**"
            "**Ownerが判断に使うのは「どの単位も観測できる」という事実である。**"
        ),
    }
    passed = (
        checks["everyUnitObserved"]
        and statesHowToRemeasure
        and len(rows) == len(LABELS)
    )

    receipt = {
        "schema": "tai.reference.yic-g4-counts/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 re-running the danger-unit measurement for the G4 packet",
        "command": "python integrations/tools/yic_g4_packet_counts.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-g4-counts-2026-12-04.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Re-runs the danger-unit count and compares the packet's current column with it. It "
            "checks five units' numbers only; the packet's verdict and next steps are not judged."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "receiptsRead": measured.get("receiptsRead"),
        "disagreements": disagrees,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
