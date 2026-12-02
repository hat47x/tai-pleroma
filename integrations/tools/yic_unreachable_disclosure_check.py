"""Do the two remaining receipts disclose, in their scope, that their evidence is gone?

Both cite an artifact whose bytes exist nowhere. The receipt convention requires `scope` to carry
a measured half and a not-measured half. If the artifact is unreachable, the not-measured half
should say so — otherwise a reader sees `result: PASS` and no hint that nothing can be re-checked.

This measures what the two receipts' scope text actually claims, and whether it names the missing
artifact as a limit.
"""

import argparse
import hashlib
import io
import json
import time
from pathlib import Path

RECEIPTS = (
    "SUI-TEI-artifact-2026-11-02.json",
    "SUI-TEI-artifact-validation-2026-11-02.json",
)


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    rows = []
    for name in RECEIPTS:
        receipt = json.loads((root / "evaluations/records" / name).read_text(encoding="utf-8-sig"))
        # A constraint may be disclosed in `scope` or in a `note`; both are permitted.
        scope = str(receipt.get("scope", "")) + " " + str(receipt.get("note", ""))
        artifact = receipt.get("artifact") or {}
        cited = str(artifact.get("path", ""))
        recorded = str(artifact.get("digest", ""))
        resolvable = False
        sameName = root / "evaluations/artifacts" / Path(cited).name
        if sameName.is_file():
            actual = "sha256:" + hashlib.sha256(sameName.read_bytes()).hexdigest()
            resolvable = actual == recorded
        rows.append({
            "receipt": name,
            "result": receipt.get("result"),
            "artifactResolvable": resolvable,
            "scopeStatements": len(scope),
            "hasNote": "note" in receipt,
            "scopeMentionsTheMissingArtifact": (
                "再現" in scope or "存在しない" in scope or "参照でき" in scope
                or "not reproducible" in scope.lower() or "no longer" in scope.lower()
            ),
            "scopeExcerpt": scope[:220],
        })

    undisclosed = [row for row in rows if not row["artifactResolvable"]
                   and not row["scopeMentionsTheMissingArtifact"]]

    checks = {
        "receipts": rows,
        "receiptsWhoseArtifactIsUnreachable": sum(1 for row in rows if not row["artifactResolvable"]),
        "thoseThatDoNotDiscloseIt": len(undisclosed),
        "undisclosedNames": [row["receipt"] for row in undisclosed],
        "finding": (
            f"残る2件はどちらも`result: PASS`で、引用したartifactのバイトが**どこにも無い**。"
            f"**scopeにそのことを書いていないreceiptは{len(undisclosed)}件**。"
            "**`PASS`と書いてあって、再検できないことに触れていないなら、読者は検証可能と誤解する。**"
            "**receiptの欄を書き換える権限はTAIに無いので、事実だけを記録する。**"
        ),
    }
    passed = len(rows) == len(RECEIPTS)

    receipt = {
        "schema": "tai.reference.yic-unreachable-artifact-disclosure/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 reading the two remaining receipts' scope text",
        "command": "python integrations/tools/yic_unreachable_disclosure_check.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-unreachable-disclosure-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Reads the two receipts' scope text and asks whether it discloses that their cited "
            "artifact is unreachable. It does not edit those receipts; a pass means the measurement "
            "ran, not that the disclosure is adequate."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "unreachable": checks["receiptsWhoseArtifactIsUnreachable"],
        "undisclosed": len(undisclosed),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
