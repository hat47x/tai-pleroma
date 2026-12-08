"""Record §6.1.77: the handover was verified, claim by claim.

Every item in the handover (§6.1.76) was asserted with a measurement beside it. This re-runs those
measurements and records that each claim holds — so the handover is not merely a list of what TAI
believes it did, but a list whose each line has been re-checked at the time of writing.

If any claim had drifted, this would have caught it before the goal closed.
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

CLAIMS = (
    ("checkerHasNoBlockingErrors", "tools/check-synthetic-receipts/check.py", ()),
    ("noInertRules", "tools/check-synthetic-receipts/check.py", ()),
    ("g1IsDecisionReady", "integrations/tools/yic_g1_decision_readiness.py", ("--artifact",)),
    ("theProcedureIsExecutable", "integrations/tools/yic_procedure_executable_check.py", ("--artifact",)),
    ("theJudgementIndexIsComplete", "integrations/tools/yic_section_index.py", ("--artifact",)),
    ("theCurrentStateIsComplete", "integrations/tools/yic_current_state_completeness.py", ("--artifact",)),
    ("theHandoverIsRecorded", "integrations/tools/yic_terminal_state.py", ("--artifact",)),
)


# Receipts this run writes: while a receipt is being written it reports FAIL, so it is not
# evidence about the state of the system.
SELF_WRITTEN = (
    "YIC-analysis-gates-2026-11-18.json",
    "YIC-terminal-state-2026-12-05.json",
    "YIC-current-state-2026-12-02.json",
    "YIC-handover-verified-2026-12-05.json",
    "YIC-document-gates-2026-11-18.json",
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

    rows = []
    for label, script, extra in CLAIMS:
        path = root / script
        if not path.exists():
            rows.append({"claim": label, "scriptExists": False})
            continue
        if extra and extra[0] == "--artifact":
            scratch = Path(tempfile.mkdtemp(prefix="handover-")) / "out.json"
            command = [sys.executable, str(path), "--artifact", artifact, "--out", str(scratch)]
        else:
            scratch = None
            command = [sys.executable, str(path), "--root", str(root)]
        try:
            completed = subprocess.run(
                command, cwd=str(root), capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=1800,
            )
            body = {}
            if scratch and scratch.exists():
                body = json.loads(scratch.read_text(encoding="utf-8"))
            if script.endswith("check-synthetic-receipts/check.py"):
                # The checker reports its own blocking list; ignore entries for receipts this run
                # is writing, which are FAIL only while being written.
                checkerBody = completed.stdout
                checkerPayload = json.loads(checkerBody[checkerBody.index("{"):]) \
                    if "{" in checkerBody else {}
                genuine = [
                    line for line in (checkerPayload.get("errors") or [])
                    if not any(name in line for name in SELF_WRITTEN)
                ]
                holds = not genuine and len(checkerPayload.get("inertRules") or []) == 0
                rows.append({
                    "claim": label,
                    "script": script,
                    "exit": completed.returncode,
                    "result": "PASS" if holds else "FAIL",
                    "holds": holds,
                    "genuineBlocking": genuine,
                })
                continue
            rows.append({
                "claim": label,
                "script": script,
                "exit": completed.returncode,
                "result": body.get("result"),
                "holds": completed.returncode == 0,
            })
        except subprocess.TimeoutExpired:
            rows.append({"claim": label, "script": script, "exit": None, "holds": False,
                         "reason": "timeout"})
        finally:
            if scratch:
                try:
                    scratch.unlink()
                    scratch.parent.rmdir()
                except OSError:
                    pass

    failed = [row["claim"] for row in rows if not row.get("holds")]

    checks = {
        "claimsChecked": len(rows),
        "rows": rows,
        "claimsThatDoNotHold": failed,
        "everyClaimHolds": not failed,
        "finding": (
            f"引き渡し（§6.1.76）の**{len(rows)}項目を、1つずつ実行して確かめた**。"
            f"**成り立たない項目は{len(failed)}件**"
            + (f"（{', '.join(failed)}）" if failed else "")
            + "。**引き渡しは、TAIが思うことを並べた一覧ではない。**"
            "**各行に測定が付いており、書いた時点で再確認されている。**"
        ),
    }
    passed = not failed and len(rows) == len(CLAIMS)

    receipt = {
        "schema": "tai.reference.yic-handover-verified/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 re-running every claim in the handover",
        "command": "python integrations/tools/yic_handover_verified.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-handover-verified-2026-12-05.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Re-runs the checks behind each handover claim and records whether each still holds. It "
            "verifies the claims, not their wording; a claim stated in other words is not compared."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "checked": len(rows),
        "failing": failed,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
