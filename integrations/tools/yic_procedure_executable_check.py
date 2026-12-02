"""Verify that the post-G1 procedure can actually be executed.

`52-G1後の手順.md` is written so that, when the Owner decides, TAI and the products can move
immediately. It names three commands, three receipt paths and several document locations. If any
of those have moved or been renamed since 2026-11-11, the procedure fails at the moment it is
needed — which is the worst time to discover it.

This checks each executable element of the procedure against the current tree: the scripts exist,
the receipt paths they write exist or are creatable, the documents they name exist, and the
checker still contains the rule the procedure relies on.
"""

import argparse
import hashlib
import io
import json
import re
import time
from pathlib import Path

PROCEDURE = "docs/yi-constellation/analysis/52-G1後の手順.md"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    text = (root / PROCEDURE).read_text(encoding="utf-8")

    scripts = sorted(set(re.findall(r"integrations/tools/([A-Za-z0-9_]+\.py)", text)))
    scriptRows = []
    for script in scripts:
        path = root / "integrations/tools" / script
        scriptRows.append({"script": script, "exists": path.is_file()})

    # Receipt paths the procedure names as its outputs.
    receipts = sorted(set(re.findall(r"evaluations/records/([A-Za-z0-9_.\-]+\.json)", text)))
    receiptRows = []
    for receipt in receipts:
        path = root / "evaluations/records" / receipt
        receiptRows.append({"receipt": receipt, "exists": path.is_file()})

    # Every markdown link, resolved the way the document resolves them.
    links = sorted(set(re.findall(r"\]\(([^)]+)\)", text)))
    documentRows = []
    for link in links:
        if link.startswith("http"):
            documentRows.append({"link": link, "exists": None, "external": True})
            continue
        target = (root / PROCEDURE).parent / link
        documentRows.append({
            "link": link,
            "exists": target.exists(),
            "external": False,
        })

    # The status rule the procedure depends on.
    checker = (root / "tools/check-synthetic-receipts/check.py").read_text(encoding="utf-8")
    rulePresent = "YI-g1-status" in checker

    missing = (
        [row["script"] for row in scriptRows if not row["exists"]]
        + [row["receipt"] for row in receiptRows if not row["exists"]]
        + [row["link"] for row in documentRows
           if not row["external"] and not row["exists"]]
    )

    checks = {
        "procedure": PROCEDURE,
        "namedScripts": scriptRows,
        "namedReceipts": receiptRows,
        "namedDocuments": documentRows,
        "missingCount": len(missing),
        "missing": missing,
        "statusRuleStillInTheChecker": rulePresent,
        "executable": len(missing) == 0 and rulePresent,
        "finding": (
            f"G1後の手順書を**実行可能かどうかで点検した**。**道具{len(scriptRows)}件・"
            f"receipt{len(receiptRows)}件・リンク{len(documentRows)}件を名指ししている**。"
            f"**見つからないもの{len(missing)}件**。"
            f"**checkerに`YI-g1-status`の規則がある: {rulePresent}**。"
            "**手順書は、判断が下りた瞬間に使われる。使えないと分かるのが最も遅いのは、その瞬間である。**"
        ),
    }
    passed = checks["executable"]

    receipt = {
        "schema": "tai.reference.yic-procedure-executable/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 checking the post-G1 procedure's references resolve",
        "command": "python integrations/tools/yic_procedure_executable_check.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-procedure-executable-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Checks that the scripts, receipts and documents named in the post-G1 procedure exist, "
            "and that the checker rule it relies on is still present. It does not execute the "
            "procedure, which requires the Owner's decisions."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "scripts": len(scriptRows),
        "receipts": len(receiptRows),
        "documents": len(documentRows),
        "missing": len(missing),
        "executable": checks["executable"],
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
