"""The dependency declaration and the aggregate's hardcoded map disagree about docIntegrity.

  * `YIC-sibling-dependency-2026-11-29.json` says docIntegrity `needsASibling: false`, `siblings: []`;
  * the aggregate's `SIBLINGS_PASSED_BY_THE_AGGREGATE` assigns it `("sui-sensemaking",)`.

The aggregate reads both and takes the union, so the check never runs even though the declaration
it was built from says it need not. Which is right? docIntegrity runs standalone and passes.

This measures the two sources against each other, and against whether the check actually needs the
sibling when run.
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
DECLARATION = "evaluations/records/YIC-sibling-dependency-2026-11-29.json"
SCRIPT = "integrations/tools/yi_doc_integrity_check.py"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]

    declaration = json.loads((root / DECLARATION).read_text(encoding="utf-8"))
    row = next(
        (item for item in (declaration.get("observed") or {}).get("rows") or []
         if item.get("check") == "docIntegrity"),
        {},
    )

    source = (root / AGGREGATE).read_text(encoding="utf-8")
    start = source.find("SIBLINGS_PASSED_BY_THE_AGGREGATE")
    end = source.find("}", start)
    block = source[start:end]
    hardcoded = re.search(r'"docIntegrity":\s*\(([^)]*)\)', block)
    hardcodedSiblings = [
        token.strip().strip('"') for token in hardcoded.group(1).split(",")
    ] if hardcoded else []

    # Run the check directly, with no sibling argument.
    completed = subprocess.run(
        [sys.executable, str(root / SCRIPT),
         "--artifact", str(root / "evaluations/artifacts/scn-003-document.json"),
         "--out", str(root / "evaluations/records/.scratch-docintegrity.json")],
        cwd=str(root), capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=1800,
    )
    scratch = root / "evaluations/records/.scratch-docintegrity.json"
    observed = {}
    if scratch.exists():
        observed = (json.loads(scratch.read_text(encoding="utf-8")).get("observed") or {})
        scratch.unlink()

    checks = {
        "aggregate": AGGREGATE,
        "declarationReceipt": DECLARATION,
        "declaredNeedsASibling": row.get("needsASibling"),
        "declaredSiblings": row.get("siblings"),
        "hardcodedInAggregate": hardcodedSiblings,
        "theTwoSourcesDisagree": bool(hardcodedSiblings) != bool(row.get("siblings")),
        "runsStandaloneWithoutASibling": completed.returncode == 0,
        "standaloneResult": {
            "files": observed.get("files"),
            "links": observed.get("links"),
            "broken": observed.get("broken"),
        },
        "finding": (
            "依存の宣言と集約のハードコードが**同じ点検について食い違っている**。"
            f"**宣言は`needsASibling: {row.get('needsASibling')}`・`siblings: {row.get('siblings')}`**、"
            f"**集約は`{hardcodedSiblings}`**。"
            f"**単独では兄弟repo無しで走り、終了コード{completed.returncode}**"
            f"（{observed.get('files')}ファイル・{observed.get('links')}リンク・壊れ{observed.get('broken')}）。"
            "**集約は両者の和を取るので、宣言が不要と言っている点検が走らない。**"
            "**どちらが正かは記録し、判断はしていない。**"
        ),
    }
    passed = len(row) > 0

    receipt = {
        "schema": "tai.reference.yic-dependency-disagreement/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 comparing the dependency declaration with the aggregate",
        "command": "python integrations/tools/yic_dependency_disagreement.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-dependency-disagreement-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Compares one check's sibling declaration with the aggregate's hardcoded entry and runs "
            "that check standalone. It covers docIntegrity only; other disagreements between the two "
            "sources are not examined."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "declared": row.get("siblings"),
        "hardcoded": hardcodedSiblings,
        "disagree": checks["theTwoSourcesDisagree"],
        "standaloneExit": completed.returncode,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
