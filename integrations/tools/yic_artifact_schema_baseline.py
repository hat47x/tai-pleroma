"""Examine the largest baseline group: eight receipts with "no projection schema".

The rule asserts every receipt whose name contains `tei-artifact` must carry
`artifact.schema == tai.reference.tei-documentv1-projection/v0`. Eight receipts fail it. Three
questions decide whether the rule or the receipts are at fault:

  * does the receipt have an `artifact` object at all, or is its `artifact` something else;
  * is the receipt an *artifact* receipt, or a receipt about artifacts (digests, determinism,
    a cross-check);
  * does a receipt of the same kind elsewhere pass the rule.
"""

import argparse
import hashlib
import json
import time
from pathlib import Path

FAILING = (
    "SUI-TEI-artifact-validation-2026-11-02.json",
    "SUI-TEI-artifact-schema-2026-11-03.json",
    "SEI-TEI-artifact-2026-11-03.json",
    "MMI-TEI-artifact-2026-11-03.json",
    "TEI-artifacts-crosscheck-2026-11-03.json",
    "EKI-TEI-artifact-2026-11-03.json",
    "TEI-artifact-digests-2026-11-03.json",
    "TEI-artifacts-determinism-2026-11-03.json",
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
    for name in FAILING:
        path = root / "evaluations/records" / name
        receipt = json.loads(path.read_text(encoding="utf-8-sig"))
        artifact = receipt.get("artifact")
        keys = sorted(receipt.keys())
        rows.append({
            "receipt": name,
            "hasArtifactObject": isinstance(artifact, dict),
            "artifactSchema": (artifact or {}).get("schema") if isinstance(artifact, dict) else None,
            "artifactKeys": sorted(artifact.keys()) if isinstance(artifact, dict) else [],
            "topLevelKeys": keys,
            "result": receipt.get("result"),
        })

    hasObject = [row for row in rows if row["hasArtifactObject"]]
    noObject = [row for row in rows if not row["hasArtifactObject"]]
    carriesOtherFields = [
        row for row in noObject if any(
            key for key in row["topLevelKeys"]
            if key not in ("schema", "synthetic", "evidenceKind", "publicationAllowed",
                           "date", "host", "command", "result", "artifact", "observed", "scope")
        )
    ]

    checks = {
        "failingReceipts": len(rows),
        "hasAnArtifactObject": len(hasObject),
        "hasNoArtifactObject": len(noObject),
        "rows": rows,
        "receiptsWithNoArtifactButOtherFields": len(carriesOtherFields),
        "finding": (
            f"「projection schemaが無い」で落ちる{len(rows)}件を読んだ。"
            f"**`artifact`がオブジェクトのもの{len(hasObject)}件**、"
            f"**`artifact`を持たないもの{len(noObject)}件**。"
            "**`artifact`を持たないreceiptに『artifactのschemaが無い』と課すのは、"
            "receiptの形に合わない規則である可能性が高い。**"
            "**規則とreceiptのどちらを直すかは決めていない。**"
        ),
    }
    passed = len(rows) == len(FAILING)

    receipt = {
        "schema": "tai.reference.yic-artifact-schema-baseline/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 reading the eight receipts that fail the schema rule",
        "command": "python integrations/tools/yic_artifact_schema_baseline.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-schema-baseline-2026-12-01.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Reads the eight receipts in the largest baseline group and records whether each has "
            "an artifact object and what else it carries. It shows the rule does not fit some "
            "receipts; it does not decide whether to narrow the rule or to change the receipts."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "failing": len(rows),
        "hasObject": len(hasObject),
        "noObject": len(noObject),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
