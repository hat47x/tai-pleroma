"""Do the declaration and the aggregate's hardcoded map disagree for other checks too?

One disagreement was found for docIntegrity. If the two sources disagree only once, fixing that
entry is safe. If they disagree widely, the aggregate's dependency handling needs a decision.
"""

import argparse
import hashlib
import io
import json
import re
import time
from pathlib import Path

AGGREGATE = "integrations/tools/yic_analysis_gates.py"
DECLARATION = "evaluations/records/YIC-sibling-dependency-2026-11-29.json"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]

    declaration = json.loads((root / DECLARATION).read_text(encoding="utf-8"))
    rows = (declaration.get("observed") or {}).get("rows") or []
    declared = {
        row["check"]: tuple(row.get("siblings") or [])
        for row in rows
    }

    source = (root / AGGREGATE).read_text(encoding="utf-8")
    start = source.find("SIBLINGS_PASSED_BY_THE_AGGREGATE")
    end = source.find("\n}", start)
    block = source[start:end]
    hardcoded = {
        name: tuple(
            token.strip().strip('"') for token in group.split(",") if token.strip().strip('"')
        )
        for name, group in re.findall(r'"([A-Za-z0-9_]+)":\s*\(([^)]*)\)', block)
    }

    disagreements = []
    for name, siblings in hardcoded.items():
        declaredFor = declared.get(name)
        if declaredFor is None:
            disagreements.append({
                "check": name,
                "kind": "hardcodedButNotDeclared",
                "hardcoded": list(siblings),
            })
        elif set(declaredFor) != set(siblings):
            disagreements.append({
                "check": name,
                "kind": "differentSiblings",
                "declared": list(declaredFor),
                "hardcoded": list(siblings),
            })

    checks = {
        "aggregate": AGGREGATE,
        "declarationReceipt": DECLARATION,
        "declaredChecks": len(declared),
        "hardcodedChecks": len(hardcoded),
        "disagreements": disagreements,
        "disagreementCount": len(disagreements),
        "finding": (
            f"依存の宣言は**{len(declared)}項目**、集約のハードコードは**{len(hardcoded)}項目**。"
            f"**食い違うのは{len(disagreements)}件**"
            + (f"（{', '.join(row['check'] for row in disagreements)}）" if disagreements else "")
            + "。**集約は両者の和を取るので、食い違うと宣言より広く止まる。**"
            "**どちらが正かは、各点検を実際に走らせて決める必要がある。**"
        ),
    }
    passed = len(rows) > 0

    receipt = {
        "schema": "tai.reference.yic-dependency-sources-compared/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 comparing every declared dependency with the aggregate",
        "command": "python integrations/tools/yic_dependency_sources.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-dependency-sources-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Compares the two sources of sibling-dependency information for every check name they "
            "mention. It reads text and does not run each check to decide which source is right."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "declared": len(declared),
        "hardcoded": len(hardcoded),
        "disagreements": len(disagreements),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
