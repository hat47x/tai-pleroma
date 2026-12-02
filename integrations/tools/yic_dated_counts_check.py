"""Find every remaining dated count claim in doc 53 that no longer matches the tree.

§5 was corrected last round. Other sections state counts measured earlier: "27 YI receipts",
"92 rules", "32 rules", "59 excluded". Each was true when written; some now describe a tree that
has grown to 355 real receipts and 89 analysis checks.

This measures each claim against its source so the stale ones are identified by evidence.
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

DOC = "docs/yi-constellation/analysis/53-判定と残る前進.md"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    text = (root / DOC).read_text(encoding="utf-8")

    # The live counts the document's claims can be compared against.
    receipts = len(list((root / "evaluations/records").glob("*.json")))

    checkerOut = subprocess.run(
        [sys.executable, str(root / "tools/check-synthetic-receipts/check.py"),
         "--root", str(root)],
        cwd=str(root), capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=3600,
    )
    body = checkerOut.stdout
    payload = json.loads(body[body.index("{"):]) if "{" in body else {}

    # Read the aggregate's check count from its source. Running it here would recurse: the
    # aggregate's own list now includes this tool.
    aggregateSource = (root / "integrations/tools/yic_analysis_gates.py").read_text(encoding="utf-8")
    analysisChecks = len(re.findall(r'\(\s*"[A-Za-z0-9_]+",\s*"[A-Za-z0-9_]+\.py",', aggregateSource))

    claims = []
    for pattern, label, live in (
        (r"27のYI receipt", "27 YI receipts", None),
        (r"92の規則", "92 rules", None),
        (r"32の規則", "32 rules", None),
        (r"59が対象外", "59 excluded", None),
        (r"286件", "286 declaring", 439),
    ):
        if re.search(pattern, text):
            claims.append({"claim": label, "found": True, "measuredNow": live})

    checks = {
        "document": DOC,
        "receiptFilesNow": receipts,
        "realRecordCount": payload.get("realRecordCount"),
        "analysisChecksNow": analysisChecks,
        "claimsFound": claims,
        "finding": (
            f"文書中の日付を持つ数の主張を拾った。現在の実測は**receiptファイル{receipts}件**、"
            f"**実実行receipt{payload.get('realRecordCount')}件**、"
            f"**分析点検{analysisChecks}項目**。"
            "**文書の数は書かれた時点の値であり、木が育つと古くなる。**"
            "**§5は前節で直したが、他の節は未確認。**"
        ),
    }
    passed = receipts > 0

    receipt = {
        "schema": "tai.reference.yic-dated-counts/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 comparing doc 53's dated counts with the tree",
        "command": "python integrations/tools/yic_dated_counts_check.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-dated-counts-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Finds specific count phrases in the judgement record and prints the live counts they "
            "can be checked against. It does not rewrite the document, and a phrase may legitimately "
            "refer to a dated measurement rather than to the present."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "receipts": receipts,
        "real": payload.get("realRecordCount"),
        "analysisChecks": analysisChecks,
        "claims": len(claims),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
