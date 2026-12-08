"""Measure the checker's selector reach under the comparison it actually performs.

The checker selects per-receipt rules with `selector in relative_lower`, where
`relative_lower` is a lower-cased path. A selector containing an upper-case letter can
never match, even when it names a registered receipt. The previous reading compared
`selector.lower() in name.lower()`, which made those dead selectors look live and
reported only two "inert" selectors.

This reads the checker's own selector list, counts reach under both comparisons, and
reports the difference.
"""

import argparse
import ast
import hashlib
import json
import time
from pathlib import Path

CHECKER = "tools/check-synthetic-receipts/check.py"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    text = (root / CHECKER).read_text(encoding="utf-8")
    tree = ast.parse(text)

    names = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Assign)
            and node.targets
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id in ("RECORDS", "REAL_RECORDS")
            and isinstance(node.value, (ast.Tuple, ast.List))
        ):
            for element in node.value.elts:
                if isinstance(element, ast.Constant) and isinstance(element.value, str):
                    names.append(element.value)

    selectors = sorted({
        line.strip().split('"')[1]
        for line in text.splitlines()
        if line.strip().startswith('if "') and 'in relative_lower:' in line
    })

    rows = []
    for selector in selectors:
        actual = [name for name in names if selector in name.lower()]
        probe = [name for name in names if selector.lower() in name.lower()]
        rows.append({
            "selector": selector,
            "actualReach": len(actual),
            "probeReach": len(probe),
            "caseDead": not actual and bool(probe),
            "never": not actual and not probe,
            "examples": actual[:2],
        })

    case_dead = [row["selector"] for row in rows if row["caseDead"]]
    never = [row["selector"] for row in rows if row["never"]]
    checks = {
        "checker": CHECKER,
        "registeredNames": len(names),
        "selectors": len(selectors),
        "selectorsReachingNothing": never,
        "inertCount": len(never),
        "caseDeadSelectors": case_dead,
        "caseDeadCount": len(case_dead),
        "probeInertCount": len([row for row in rows if row["probeReach"] == 0]),
        "comparesAgainst": "relative_lower (the selector itself is not folded)",
        "finding": (
            f"checkerの全{len(selectors)}セレクタを、実際の比較（小文字のパスに対する生のセレクタ）で数えた。"
            f"登録{len(names)}件のうち、**大小文字の違いで当たらないセレクタは{len(case_dead)}件**、"
            f"**大小文字を問わず当たらないセレクタは{len(never)}件**。"
            "以前の読みは`selector.lower() in name.lower()`で数えており、"
            "大小文字で死んでいる規則を見えなくしていた。"
            "§6.1.14.2の「大小文字40件を直した」は、比較側だけを`relative_lower`にしたため、"
            "セレクタ側の大文字が残った。"
        ),
    }
    # This check reports the inert list; it does not fail on it. The list is the finding,
    # and the checker already surfaces it as `inertRules`.
    passed = len(selectors) > 0 and len(names) > 0

    receipt = {
        "schema": "tai.reference.yic-selector-reach/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 parsing the checker's selectors and receipt lists",
        "command": "python integrations/tools/yic_rule_liveness_check.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-rule-liveness-2026-11-18.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Parses the first selector literal on every `if ... in relative_lower` line and "
            "counts reach two ways: the checker's actual comparison (raw selector in the "
            "lower-cased path) and the earlier probe (both sides folded). It does not count "
            "exclusion predicates after `and` on compound lines; it does not run the checker and "
            "does not judge whether a reachable selector asserts the right thing."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "selectors": len(selectors),
        "caseDead": len(case_dead),
        "never": len(never),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
