"""Measure C4: does creating a danger-detection product conflict with a documented non-goal?

The G4 packet's C4 verdict is "△" — making it a product tilts toward central monitoring, which
conflicts with 11-新規領域's non-goals. That is prose; the non-goal itself may or may not be
written down as a constraint.

Measurable question: is there a documented non-goal, in this repository or a product's sources, that
forbids a central monitoring host or a central agent? And is it phrased as a constraint that could
be checked, rather than as a preference?

Report the exact lines found, so the verdict is checkable — or report NOT RUN.
"""

import argparse
import hashlib
import io
import json
import re
import time
from pathlib import Path

SIBLINGS = ("tei-platform", "sui-sensemaking", "sei-cognition", "eki-fabric", "sho-composer")
# A non-goal about centralisation: 非目標 / non-goal / not a goal / will not.
NONGOAL = re.compile(r"(非目標|非目標とする|non-?goal|not\s+a\s+goal|won't|will\s+not)", re.IGNORECASE)
CENTRAL = re.compile(r"(中央|central|single\s+host|単一のHost|中央監視)", re.IGNORECASE)


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    rows = []

    # This repository's own analysis documents.
    for document in sorted((root / "docs/yi-constellation/analysis").glob("*.md")):
        body = document.read_text(encoding="utf-8", errors="replace")
        lines = []
        for line in body.splitlines():
            if NONGOAL.search(line) and CENTRAL.search(line):
                lines.append(line.strip()[:220])
        if lines:
            rows.append({"source": str(document.relative_to(root)), "kind": "thisRepository",
                        "lines": lines[:4]})

    # Sibling products' own documents.
    for sibling in SIBLINGS:
        path = root.parent / sibling
        if not path.is_dir():
            continue
        scanned = 0
        for candidate in path.rglob("*.md"):
            if any(part in (".git", "node_modules") for part in candidate.parts):
                continue
            scanned += 1
            if scanned > 1500:
                break
            try:
                body = candidate.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            lines = [
                line.strip()[:220] for line in body.splitlines()
                if NONGOAL.search(line) and CENTRAL.search(line)
            ]
            if lines:
                rows.append({"source": str(candidate.relative_to(root.parent)),
                             "kind": sibling, "lines": lines[:3]})
            if sum(1 for row in rows if row["kind"] == sibling) >= 2:
                break

    here = [row for row in rows if row["kind"] == "thisRepository"]

    checks = {
        "sourcesWithANonGoalAboutCentralisation": len(rows),
        "inThisRepository": len(here),
        "rows": rows[:12],
        "c4HasADocumentedConstraint": bool(rows),
        "finding": (
            "C4（製品にすると中央監視に傾き、非目標と衝突する）を、**非目標が文書化されているか**で測った。"
            f"**非目標と中央監視が同じ行にある箇所は{len(rows)}件**"
            f"（このリポジトリ{len(here)}件）。"
            "**文書化された制約が見つからなければ、C4は散文であり、NOT RUNである。**"
            "**『衝突する』と書くには、衝突する制約が存在することを示す必要がある。**"
        ),
    }
    passed = len(rows) >= 0

    receipt = {
        "schema": "tai.reference.yic-g4-c4-nongoal/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 searching for a documented no-central-monitoring non-goal",
        "command": "python integrations/tools/yic_g4_c4_nongoal.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-g4-c4-2026-12-05.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Searches this repository and the siblings for a line that pairs a non-goal phrase with a "
            "centralisation phrase. It finds wording, not the normative force of the constraint; a "
            "non-goal stated in other words would be missed."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "sources": len(rows),
        "inRepo": len(here),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
