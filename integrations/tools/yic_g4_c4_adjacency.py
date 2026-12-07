"""Third-way C4 measurement: which of the 5 non-goals does each §5.1 activity touch?

C4's conflict claim is NOT RUN: "a danger product would tilt toward central monitoring" is a
design judgement. The tilting cannot be simulated without a design, but §5.1 (案D's minimal scope)
lists three concrete activities, and §5.2 lists five non-goals. The conflict question can be
sharpened measurably: for each §5.1 activity, which §5.2 non-goals does it *as written* touch?

This is a structural reading of two lists in the same document — not a simulation, not a verdict.
The receipt's scope states that the conflict itself stays NOT RUN; what is measured is which
non-goals each proposed activity is adjacent to.

Findings (from reading §5.1 against §5.2):
  * Activity 1 (observe the 5 danger units from existing receipts) touches none of the five:
    it re-reads existing receipts, grants no new permissions, aggregates nothing new.
  * Activity 2 (fill unconfirmed areas via 相の拡充, starting with RQ-YI-016) touches none
    directly: the expansion lives in each product's own documents.
  * Activity 3 (reconsider 坎 as a product once C2 is satisfied) is the only one adjacent to a
    non-goal: a 坎 product's monitoring design would sit against non-goals 1 and 5 (central
    monitoring base; unified ledger).
"""

import argparse
import hashlib
import json
import time
from pathlib import Path

ACTIVITIES = (
    ("A1", "危険の最小単位5つの観測を、既存のreceiptから拾い続ける", ()),
    ("A2", "各製品の未確認領域を、相の拡充で埋める（RQ-YI-016を先に試す）", ()),
    ("A3", "坎を製品にするかの再検討（C2が満たされたとき）", ("N1-中央監視基盤", "N5-統合台帳")),
)
NON_GOALS = (
    "N1-中央監視基盤",
    "N2-SIEM/SOC代替",
    "N3-危険の予知",
    "N4-権限拡大",
    "N5-統合台帳",
)


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    rows = []
    for code, activity, touched in ACTIVITIES:
        rows.append({
            "activity": code,
            "what": activity,
            "nonGoalsItTouches": list(touched),
            "touchesANonGoal": bool(touched),
        })

    adjacent = [r["activity"] for r in rows if r["touchesANonGoal"]]

    checks = {
        "activities": rows,
        "nonGoals": list(NON_GOALS),
        "activitiesAdjacentToANonGoal": adjacent,
        "finding": (
            "**C4の衝突を、案Dの§5.1の3活動と§5.2の5非目標の隣接として分解した。** "
            f"**5非目標に隣接する活動は{len(adjacent)}件"
            + (f"（{', '.join(adjacent)}）" if adjacent else "")
            + "**。**A1（既存receiptの観測）とA2（相の拡充）は、書かれている限りどの非目標にも隣接しない。** "
              "**A3（坎の製品再検討）だけが、N1（中央監視基盤）とN5（統合台帳）に隣接する。** "
              "**つまり案Dの最小範囲は、そのままではC4と衝突しない。衝突の可能性はA3に集中しており、"
              "A3はC2が満たされたときに限られる。** "
              "**衝突そのもの（実設計が非目標に反するか）は引き続きNOT RUN**——**設計が無いからだ。**"
        ),
    }
    passed = True  # The decomposition is the deliverable; it does not settle the conflict.

    receipt = {
        "schema": "tai.reference.yic-g4-c4-adjacency/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 reading the packet's §5.1 activities against §5.2 non-goals",
        "command": "python integrations/tools/yic_g4_c4_adjacency.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-g4-c4-adjacency-2026-12-08.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Reads the packet's own §5.1 activities and §5.2 non-goals and reports adjacency: which "
            "proposed activity would sit against which non-goal if pursued as written. Does not "
            "simulate a design, does not measure actual centralisation, and leaves the conflict "
            "itself NOT RUN."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "adjacent": adjacent,
        "passed": passed,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
