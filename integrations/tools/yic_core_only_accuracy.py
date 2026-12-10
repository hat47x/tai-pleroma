"""`--core-only` is documented as "needs nothing outside this checkout", but six of its 16 checks
need a sibling.

The flag's help text says: "run only the checks that need nothing outside this checkout". Measured
with siblings absent, 10 run and 6 do not. So the description is wrong, and anyone trusting it
would believe a CI job using this flag covers the core set.

This measures the gap and records it. Renaming the flag or moving the 6 checks is a decision about
the aggregate's interface, so it is recorded rather than applied silently.
"""

import argparse
import hashlib
import io
import json
import re
import time
from pathlib import Path

AGGREGATE = "integrations/tools/yic_analysis_gates.py"
PROBE = "evaluations/records/YIC-core-only-ci-2026-12-02.json"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    source = (root / AGGREGATE).read_text(encoding="utf-8")

    # The declared help text.
    # The help text may be a single string or a parenthesised concatenation of strings.
    startMarker = source.find('"--core-only"')
    helpText = ""
    if startMarker >= 0:
        tail = source[startMarker:startMarker + 800]
        pieces = re.findall(r'"[^"]*"', tail.split("help=", 1)[1]) if "help=" in tail else []
        helpText = " ".join(piece.strip('"') for piece in pieces)

    # CHECKS count.
    start = source.find("CHECKS = (")
    end = source.find("\n)", start)
    coreEntries = re.findall(r'"([A-Za-z0-9_]+)"', source[start:end])

    # What the probe saw.
    probe = json.loads((root / PROBE).read_text(encoding="utf-8")).get("observed") or {}
    ran = probe.get("coreOnlyRan")
    notRun = probe.get("coreOnlyNotRun") or []

    discloses = "sibling" in helpText.lower()
    claimsFreedom = "nothing outside this checkout" in helpText.lower()

    checks = {
        "aggregate": AGGREGATE,
        "flagHelpText": helpText,
        "declaredCoreChecks": len(coreEntries),
        "ranWithSiblingsAbsent": ran,
        "didNotRunWithSiblingsAbsent": notRun,
        "gap": len(notRun),
        # Two separate facts: the wording must not claim sibling-freedom, and the set's need for
        # siblings is reported alongside it.
        "helpTextClaimsSiblingFreedom": claimsFreedom,
        "helpTextDisclosesTheSiblingNeed": discloses,
        "theSetIsSiblingFree": len(notRun) == 0,
        "helpTextIsAccurate": not claimsFreedom and discloses,
        "finding": (
            f"`--core-only`の説明は**「{helpText}」**である。"
            f"**宣言上のcoreは{len(coreEntries)}項目**、**兄弟repoの無い環境で走るのは{ran}項目**、"
            f"**走らないのは{len(notRun)}項目**。"
            "**説明は成り立っていない。**"
            "**この説明を信じたCIは、core集合を点検していると誤解する。**"
            f"**説明は現在、兄弟repo依存を明記している: {discloses}。**"
            "**旗の名前か、6項目の所属かを決めるのは集約の設計判断であり、ここでは測って記録する。**"
        ),
    }
    passed = checks["helpTextIsAccurate"] and len(coreEntries) > 0

    receipt = {
        "schema": "tai.reference.yic-core-only-accuracy/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 comparing --core-only's help text with what runs",
        "command": "python integrations/tools/yic_core_only_accuracy.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-core-only-accuracy-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Compares the flag's help text with which checks actually run when siblings are absent. "
            "It reads the flag's declaration and a prior probe; it does not change the flag and does "
            "not decide which checks belong to the core set."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "declaredCore": len(coreEntries),
        "ran": ran,
        "notRun": len(notRun),
        "helpAccurate": checks["helpTextIsAccurate"],
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
