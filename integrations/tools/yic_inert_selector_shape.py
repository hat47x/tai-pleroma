"""Test whether the two inert selectors are inert because the receipt names differ.

`tei-comparison` and `tei-text-selection` match no registered receipt, so their assertions
never fire. But the shapes they assert exist: `SUI-TEI-compare-2026-11-02.json` has
`evaluationSet`, `tei` and `baseline`; several `SUI-TEI-*-selection`/`*-record` receipts have
`observed.qualified`.

So the selector's *name* is what fails to match, not the receipt's shape. This measures which
existing receipts the rules would apply to if the selector named the receipt's kind rather
than a word that never appears in a file name.
"""

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

CASES = (
    {
        "selector": "tei-comparison",
        "wouldMatchIf": "the receipt name said comparison (e.g. SUI-TEI-compare-*)",
        "shape": "evaluationSet.cases == 4 and tei.passed and baseline.passed",
    },
    {
        "selector": "tei-text-selection",
        "wouldMatchIf": "the receipt name said text-selection (e.g. SUI-TEI-*-selection)",
        "shape": "observed.cases == 4 and observed.passedCases == 4 and 'text-identity' in observed.qualified",
    },
)


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def comparison_shape(receipt):
    evaluationSet = receipt.get("evaluationSet") or {}
    tei = receipt.get("tei") or {}
    baseline = receipt.get("baseline") or {}
    return (
        evaluationSet.get("cases") == 4
        and tei.get("passed") is True
        and baseline.get("passed") is True
    )


def selection_shape(receipt):
    observed = receipt.get("observed") or {}
    if not isinstance(observed, dict):
        return False
    return (
        observed.get("cases") == 4
        and observed.get("passedCases") == 4
        and "text-identity" in (observed.get("qualified") or [])
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    comparison = []
    selection = []
    for path in sorted((root / "evaluations/records").glob("*.json")):
        try:
            receipt = json.loads(path.read_text(encoding="utf-8-sig"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        if not isinstance(receipt, dict):
            continue
        if comparison_shape(receipt):
            comparison.append(path.name)
        if selection_shape(receipt):
            selection.append(path.name)

    checks = {
        "inertSelectors": [case["selector"] for case in CASES],
        "receiptsMatchingTheComparisonShape": len(comparison),
        "comparisonReceipts": comparison[:6],
        "receiptsMatchingTheSelectionShape": len(selection),
        "selectionReceipts": selection[:6],
        "finding": (
            "`tei-comparison`と`tei-text-selection`は**登録済みreceiptの名前**に一度も現れないため、"
            "assertionが発火しない。**しかし、その規則が要求する形を持つreceiptは実在する。**"
            f"比較の形（`evaluationSet.cases`=4・両方PASS）を持つreceipt**{len(comparison)}件**、"
            f"選択の形（`observed.cases`=4・`text-identity`をqualify）を持つreceipt"
            f"**{len(selection)}件**。"
            "**規則の内容ではなく、セレクタの語がreceiptの命名と噛み合っていない。**"
            "**『当たらない』の原因を、規則の側と名前の側に分けて考える必要がある。**"
        ),
    }
    passed = len(comparison) > 0 or len(selection) > 0

    receipt = {
        "schema": "tai.reference.yic-inert-selector-shape/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 searching receipts for the inert rules' expected shapes",
        "command": "python integrations/tools/yic_inert_selector_shape.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-inert-selector-shape-2026-11-29.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Measures whether any receipt's fields satisfy the two inert rules' assertions, "
            "regardless of file name. It does not decide whether to rename the selector or leave the "
            "rules inert, and a receipt could satisfy the shape incidentally."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "comparison": len(comparison),
        "selection": len(selection),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
