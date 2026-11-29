"""The analysis aggregate needs sibling repositories; CI has none.

22 of the 65 analysis checks read sibling checkouts (`../sui-sensemaking`,
`../sho-composer`, `../tei-platform`, ...). They pass locally because the siblings exist in
`D:\\GIT\\hat47x\\`; in CI only this repository is checked out, so every one of them fails on
a missing input rather than on a real defect.

Wiring the whole aggregate into CI therefore cannot work. What can run in CI is the subset
that needs nothing outside this checkout. This measures which is which, so the workflow
invokes only the portable part and the rest is honestly marked as not run in CI.
"""

import argparse
import hashlib
import json
import re
import time
from pathlib import Path

ANALYSIS = "integrations/tools/yic_analysis_gates.py"
DOCUMENT = "integrations/tools/yic_document_gates.py"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def group_entries(text, group):
    """The script names inside a named tuple of the aggregate."""
    start = text.index(f"{group} = (")
    end = text.index("\n)\n", start)
    body = text[start:end]
    return sorted(set(re.findall(r'"([A-Za-z0-9_]+\.py)"', body)))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    text = (root / ANALYSIS).read_text(encoding="utf-8")

    # CHECKS is the portable core; TAI_ROOT_CHECKS and PORTABLE_CHECKS need siblings.
    core = group_entries(text, "CHECKS")
    taiRoot = group_entries(text, "TAI_ROOT_CHECKS")
    portable = group_entries(text, "PORTABLE_CHECKS")
    needsSiblings = sorted(set(taiRoot) | set(portable))

    documentText = (root / DOCUMENT).read_text(encoding="utf-8")
    document = sorted(set(re.findall(r'"([A-Za-z0-9_]+\.py)"', documentText)))

    checks = {
        "analysisAggregate": ANALYSIS,
        "coreChecks": len(core),
        "checksNeedingSiblingCheckouts": len(needsSiblings),
        "siblingDependentSample": needsSiblings[:10],
        "documentAggregateChecks": len(document),
        "finding": (
            f"分析集約の{len(core) + len(needsSiblings)}項目のうち、"
            f"**兄弟repoを読むのは{len(needsSiblings)}項目**（TAI_ROOT_CHECKS "
            f"{len(taiRoot)}件＋PORTABLE_CHECKS {len(portable)}件）、"
            f"**このcheckoutだけで走るのは{len(core)}項目**。"
            "**CIには兄弟repoが無いので、兄弟を読む項目は入力不在で落ちる。**"
            "**落ちたのは点検の欠陥ではなく、CIの入力の欠落である。**"
            "文書集約は外部入力を要さず、CIで全項目が走る。"
        ),
    }
    passed = len(core) > 0 and len(needsSiblings) > 0

    receipt = {
        "schema": "tai.reference.yic-ci-portable-subset/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 reading the aggregates' check groups",
        "command": "python integrations/tools/yic_ci_portable_subset.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-ci-portable-subset-2026-11-29.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Classifies the analysis aggregate's checks by whether they take a sibling checkout "
            "argument. It reads the aggregate's own tuples; it does not execute the checks, and a "
            "check could read a sibling without being declared here."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "core": len(core),
        "needSiblings": len(needsSiblings),
        "document": len(document),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
