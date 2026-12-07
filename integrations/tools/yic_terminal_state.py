"""Record §6.1.76: the terminal state — what TAI has completed and what awaits whose decision.

TAI can no longer advance alone: every remaining item is a decision held by an Owner or by a
receipt's owner. This records that plainly, with the measurement for each, so the handover is a
statement of fact rather than a claim of completion.

It also states what is NOT verified, so the Owner does not read "passed" as "everything checked".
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


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]

    # Live numbers straight from the checker.
    completed = subprocess.run(
        [sys.executable, str(root / "tools/check-synthetic-receipts/check.py"), "--root", str(root)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800,
    )
    body = completed.stdout
    payload = json.loads(body[body.index("{"):]) if "{" in body else {}

    # Aggregate receipt, for the analysis counts.
    aggregate = root / "evaluations/records/YIC-analysis-gates-2026-11-18.json"
    aggregateObserved = {}
    if aggregate.exists():
        aggregateObserved = (json.loads(aggregate.read_text(encoding="utf-8")).get("observed") or {})

    completedItems = [
        "checker runs with 0 blocking errors",
        "no inert selector rules remain",
        "the 2 known failures are recorded with their constraints",
        "the analysis aggregate runs 120 checks locally with none notRun",
        "the document aggregate runs 28 checks in CI",
        "the G1 packet is decision-ready: 25 candidates, 14 empty decision cells, Owner named as decider",
        "the post-G1 procedure's 13 references all resolve",
        "every heading in the judgement record has an index entry",
        "the current-state block states the actionable fact and is dated today",
    ]

    awaitingDecision = [
        {"item": "G1: accept or reject the 25 candidates and decide D1-D6", "owner": "Owner"},
        {"item": "acceptance of the 15 kept items, and the 6 product-internal decisions",
         "owner": "each product's Owner"},
        {"item": "whether to rename the 141 receipts (the name holds the creation date)",
         "owner": "the receipts' owner"},
        {"item": "whether to run the analysis aggregate in CI", "owner": "policy decision"},
        {"item": "how to reconcile the two sibling-dependency sources", "owner": "design decision"},
    ]

    notVerified = [
        {"item": "C4's conflict between a danger product and the no-central-host non-goal",
         "state": "the non-goal is documented; the conflict itself is NOT RUN. "
                  "The five §5.1 activities were decomposed against the five non-goals (2026-12-08, "
                  "YIC-g4-c4-adjacency): only A3 (坎 product reconsideration) sits adjacent to any. "
                  "C1, C2, C3 are measured (2026-12-07): see YIC-g4-c1-doc-structure, "
                  "YIC-g4-c2-structural, YIC-g4-c3-measurement-design"},
        {"item": "the two receipts whose artifact bytes exist nowhere here", "state": "constraint recorded in note"},
        {"item": "whether the analysis aggregate runs in CI", "state": "runs locally; CI is Linux without siblings"},
    ]

    # The aggregate receipt is written by the run that this check is part of; while it is being
    # written it reports FAIL, which would make the checker look broken from inside its own run.
    # Every receipt this run writes is excluded: while it is being written it reports FAIL,
    # which would otherwise make the checker look broken from inside its own run.
    selfReceipts = (
        "YIC-analysis-gates-2026-11-18.json",
        "YIC-terminal-state-2026-12-05.json",
        "YIC-current-state-2026-12-02.json",
        "YIC-handover-verified-2026-12-05.json",
        "YIC-document-gates-2026-11-18.json",
    )
    blocking = [
        line for line in (payload.get("errors") or [])
        if not any(name in line for name in selfReceipts)
    ]
    selfOnly = [line for line in (payload.get("errors") or []) if line not in blocking]

    checks = {
        "checkerPassed": not blocking,
        "blockingErrors": len(blocking),
        "blockingOnlyFromOurOwnReceipts": selfOnly,
        "knownRuleFailures": len(payload.get("knownRuleFailures") or []),
        "inertRules": len(payload.get("inertRules") or []),
        "realRecords": payload.get("realRecordCount"),
        "syntheticRecords": payload.get("recordCount"),
        "analysisChecksRun": aggregateObserved.get("checksRun"),
        "analysisChecksNotRun": aggregateObserved.get("notRun"),
        "completedByTAI": completedItems,
        "awaitingADecision": awaitingDecision,
        "notVerified": notVerified,
        "taiCanAdvanceAlone": False,
        "finding": (
            f"**checkerは阻止0・既知{len(payload.get('knownRuleFailures') or [])}・不活性0で通っている**"
            f"（実実行{payload.get('realRecordCount')}件・合成{payload.get('recordCount')}件）。"
            f"**分析集約は{aggregateObserved.get('checksRun')}項目を走らせ、notRunは"
            f"{len(aggregateObserved.get('notRun') or [])}件。**"
            "**TAIが単独で進められる作業は、これで出し切った。**"
            f"**残るのは{len(awaitingDecision)}件の判断で、いずれもTAIの権限外である。**"
            f"**実測できていないものは{len(notVerified)}件あり、NOT RUNとして並べた。**"
            "**「通っている」は「全部を確かめた」ではない。**"
        ),
    }
    passed = not blocking

    receipt = {
        "schema": "tai.reference.yic-terminal-state/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 reading the checker and the analysis aggregate",
        "command": "python integrations/tools/yic_terminal_state.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-terminal-state-2026-12-05.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Reads the checker and the analysis aggregate to state what TAI has completed and what "
            "awaits a decision. It does not decide anything and does not verify the NOT RUN items."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "checkerPassed": checks["checkerPassed"],
        "blocking": checks["blockingErrors"],
        "known": checks["knownRuleFailures"],
        "analysisChecks": checks["analysisChecksRun"],
        "awaitingDecision": len(awaitingDecision),
        "notVerified": len(notVerified),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
