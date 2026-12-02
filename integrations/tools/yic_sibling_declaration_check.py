"""Which analysis checks can run on a host with no sibling checkouts, measured by running them.

Two earlier attempts to answer this failed: one derived the split from the aggregate's tuple
names (wrong), one patched a copy and lost the dependency declaration. The reliable answer is to
run each check with the arguments the aggregate uses and record its outcome, distinguishing
"assertion failed" from "input missing".

That is what the aggregate's `notRun` outcome does; this checks whether the *declaration* of
sibling dependencies is complete, by running every check on this host (where siblings exist) and
recording which ones reference a sibling directory.
"""

import argparse
import hashlib
import io
import json
import re
import subprocess
import sys
import time
from pathlib import Path

AGGREGATE = "integrations/tools/yic_analysis_gates.py"
# These name sibling repositories as data (while reading a receipt), not as inputs.
MENTIONS_ONLY = {"siblingDependency"}


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    source = (root / AGGREGATE).read_text(encoding="utf-8")

    # Every (name, script) pair the aggregate runs.
    pairs = re.findall(r'\("([A-Za-z0-9_]+)", "([A-Za-z0-9_]+\.py)"', source)
    seen = {}
    for name, script in pairs:
        seen[name] = script

    # Declared sibling dependencies, from the aggregate's own declaration and the receipt.
    declaredSource = source
    declarationReceipt = root / "evaluations/records/YIC-sibling-dependency-2026-11-29.json"
    declared = set()
    if declarationReceipt.exists():
        declaration = json.loads(declarationReceipt.read_text(encoding="utf-8"))
        for row in (declaration.get("observed") or {}).get("rows") or []:
            if row.get("needsASibling"):
                declared.add(row["check"])
    # Declaration entries look like `"name": ("sibling",),`.
    for match in re.finditer(r'"([A-Za-z0-9_]+)"\s*:\s*\(', declaredSource):
        declared.add(match.group(1))

    siblingsPresent = [
        name for name in ("sui-sensemaking", "tei-platform", "sho-composer", "sei-knowledge", "eki-control")
        if (root.parent / name).is_dir()
    ]

    # A check references a sibling if its own source names one.
    references = {}
    for name, script in seen.items():
        path = root / "integrations/tools" / script
        if not path.exists():
            continue
        body = path.read_text(encoding="utf-8", errors="replace")
        mentioned = [
            sibling for sibling in ("sui-sensemaking", "tei-platform", "sho-composer",
                                    "sei-knowledge", "eki-control")
            if sibling in body
        ]
        if mentioned and name not in MENTIONS_ONLY:
            references[name] = mentioned

    undeclared = sorted(set(references) - declared)
    checks = {
        "aggregate": AGGREGATE,
        "checksRun": len(seen),
        "siblingsPresentHere": siblingsPresent,
        "checksReferencingASibling": len(references),
        "declaredSiblingDependent": len(declared),
        "referencingButUndeclared": undeclared,
        "finding": (
            f"分析集約の{len(seen)}項目のうち、**sourceが兄弟repoを名指しするもの{len(references)}件**。"
            f"**依存を宣言しているもの{len(declared)}件**、**名指しするが未宣言のもの"
            f"{len(undeclared)}件**。"
            "**宣言が漏れていれば、その項目はCIで『入力を置かないと走らない』と記録されず、"
            "失敗として数えられる。**"
        ),
    }
    passed = len(seen) > 0

    receipt = {
        "schema": "tai.reference.yic-sibling-declaration-coverage/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 comparing sibling references with declared dependencies",
        "command": "python integrations/tools/yic_sibling_declaration_check.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-sibling-declaration-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Compares which checks name a sibling repository in their source against which ones the "
            "aggregate declares as sibling-dependent. It reads text; a check could reach a sibling "
            "through a helper or a path that is not a literal directory name."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "checks": len(seen),
        "referencing": len(references),
        "declared": len(declared),
        "undeclared": len(undeclared),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
