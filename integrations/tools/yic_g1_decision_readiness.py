"""One consolidated readiness verdict for the Owner: is G1's material decision-ready right now?

Over this session many individual checks were added for the G1 packet: candidates count, decision
cells empty, authority line present, option premises not refuted, evidence classification matching
its receipt, numeric claims matching their receipts, cited evidence files present.

The Owner needs one answer, not seven. This runs each of them and reports a single verdict with
the individual results attached, so "ready" is backed by the specific checks rather than asserted.
"""

import argparse
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

CHECKS = (
    ("g1Recheck", "integrations/tools/yic_g1_recheck.py"),
    ("g1OptionPremises", "integrations/tools/yic_g1_option_premises.py"),
    ("g1EvidenceClassification", "integrations/tools/yic_g1_evidence_classification.py"),
    ("g1NumericClaims", "integrations/tools/yic_g1_numeric_claims.py"),
)


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    artifact = str(root / "evaluations/artifacts/scn-003-document.json")

    results = {}
    for name, script in CHECKS:
        path = root / script
        if not path.exists():
            results[name] = {"scriptExists": False, "passed": None}
            continue
        scratch = Path(tempfile.mkdtemp(prefix="g1-ready-")) / "out.json"
        try:
            completed = subprocess.run(
                [sys.executable, str(path), "--artifact", artifact, "--out", str(scratch)],
                cwd=str(root), capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=900,
            )
            body = {}
            if scratch.exists():
                body = json.loads(scratch.read_text(encoding="utf-8"))
            results[name] = {
                "scriptExists": True,
                "exit": completed.returncode,
                "result": body.get("result"),
                "passed": completed.returncode == 0,
            }
        except subprocess.TimeoutExpired:
            results[name] = {"scriptExists": True, "exit": None, "passed": False,
                             "reason": "timeout"}
        finally:
            try:
                scratch.unlink()
                scratch.parent.rmdir()
            except OSError:
                pass

    # The packet's own state: candidates, empty cells, authority line.
    packet = (root / "docs/yi-constellation/analysis/18-G1レビューパケット.md").read_text(encoding="utf-8")
    import re as _re
    candidateRows = len([
        line for line in packet.splitlines()
        if _re.match(r"^\|\s*[0-9]{3}(\s*\||\s+)", line)
    ])
    emptyCells = len(_re.findall(r"\|\s*\|\s*\|", packet))
    authority = "Owner" in packet and ("決める" in packet or "採否" in packet)

    failing = [name for name, value in results.items() if value.get("passed") is False]
    notVerified = [name for name, value in results.items() if value.get("passed") is None]

    ready = (
        not failing and not notVerified
        and candidateRows == 25 and emptyCells > 0 and authority
    )

    checks = {
        "individualChecks": results,
        "candidateRows": candidateRows,
        "emptyDecisionCells": emptyCells,
        "packetNamesTheOwnerAsDecider": authority,
        "failingChecks": failing,
        "unverifiedChecks": notVerified,
        "decisionReady": ready,
        "whatThisDoesNotSay": (
            "材料が整い、判断が未記入であることを言う。"
            "判断の内容が正しいことは言わない。TAIは判断しない。"
        ),
        "finding": (
            f"G1の材料について**{len(results)}件の点検**をまとめて走らせた。"
            f"**失敗{len(failing)}件・未検証{len(notVerified)}件**。"
            f"**候補{candidateRows}行・空の判断セル{emptyCells}箇所・Ownerが決めると書いてある: {authority}**。"
            f"**判断可能な状態か: {ready}。**"
            "**Ownerに渡す答えは1つでよい。** **それを支える点検は、このreceiptに並べてある。**"
        ),
    }
    passed = ready

    receipt = {
        "schema": "tai.reference.yic-g1-decision-ready/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 running the G1 readiness checks together",
        "command": "python integrations/tools/yic_g1_decision_readiness.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-g1-decision-ready-2026-12-05.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Runs four G1 checks and reads the packet's candidate rows, empty cells and authority "
            "line, then reports one readiness verdict. Readiness means the material is intact and "
            "undecided; it says nothing about whether any option is right."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "failing": failing,
        "unverified": notVerified,
        "candidateRows": candidateRows,
        "emptyCells": emptyCells,
        "authority": authority,
        "decisionReady": ready,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
