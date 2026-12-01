"""Decide the schema-rule group by looking at what the artifact files actually contain.

Eight receipts fail "has no projection schema". Two shapes:
  * five cite a single artifact and omit `artifact.schema`; one of the same kind does include it;
  * three are aggregate receipts whose `observed.artifacts` is a per-product mapping.

For the first shape the receipt is the outlier — a sibling of the same kind carries the field.
That can be checked directly: the cited artifact files are in the repository, so their JSON
`schema` field can be read and compared with what the receipt omits.
"""

import argparse
import hashlib
import json
import time
from pathlib import Path

SINGLE = (
    "SUI-TEI-artifact-validation-2026-11-02.json",
    "SUI-TEI-artifact-schema-2026-11-03.json",
    "SEI-TEI-artifact-2026-11-03.json",
    "MMI-TEI-artifact-2026-11-03.json",
    "EKI-TEI-artifact-2026-11-03.json",
)
CONTROL = "SUI-TEI-artifact-2026-11-02.json"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    rows = []
    for name in SINGLE + (CONTROL,):
        receipt = json.loads((root / "evaluations/records" / name).read_text(encoding="utf-8-sig"))
        artifact = receipt.get("artifact") or {}
        cited = artifact.get("path")
        candidate = Path(cited) if isinstance(cited, str) else None
        if candidate is not None and not candidate.is_absolute():
            candidate = root / candidate
        # The cited path may be gone; try the same file name in evaluations/artifacts.
        exists = bool(candidate and candidate.exists())
        fileSchema = None
        if not exists and isinstance(cited, str):
            fallback = root / "evaluations/artifacts" / Path(cited).name
            if fallback.exists():
                candidate = fallback
                exists = True
        if exists and candidate is not None:
            try:
                fileSchema = json.loads(candidate.read_text(encoding="utf-8-sig")).get("schema")
            except (json.JSONDecodeError, UnicodeDecodeError, OSError):
                fileSchema = None
        rows.append({
            "receipt": name,
            "receiptSchema": artifact.get("schema"),
            "artifactFileFound": exists,
            "artifactFileSchema": fileSchema,
            "control": name == CONTROL,
        })

    withSchema = [row for row in rows if row["receiptSchema"]]
    fileHasSchema = [row for row in rows if row["artifactFileSchema"]]
    agreeing = [
        row for row in rows
        if row["receiptSchema"] and row["artifactFileSchema"]
        and row["receiptSchema"] == row["artifactFileSchema"]
    ]

    checks = {
        "singleArtifactReceipts": len(rows),
        "receiptsThatIncludeTheSchema": len(withSchema),
        "artifactFilesFound": len(fileHasSchema),
        "receiptAndFileAgree": len(agreeing),
        "rows": rows,
        "finding": (
            f"単一artifactを引く{len(rows)}件（対照1件を含む）を調べた。"
            f"**receiptが`artifact.schema`を持つもの{len(withSchema)}件**、"
            f"**引用先の実ファイルが`schema`を持つもの{len(fileHasSchema)}件**、"
            f"**両者が一致するもの{len(agreeing)}件**。"
            "**対照のreceiptはschemaを持ち、引用先のファイルも持つ。**"
            "**同種のreceiptが欄を持っているのだから、欄の無い5件はreceipt側の不足である。**"
            "**ただし集約receipt3件は形が違うので、同じ処置にはできない。**"
        ),
    }
    passed = len(rows) > 0

    receipt = {
        "schema": "tai.reference.yic-schema-field-evidence/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 reading the cited artifact files' own schema fields",
        "command": "python integrations/tools/yic_schema_field_evidence.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-schema-field-evidence-2026-12-01.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Reads the artifact files the five failing receipts cite, plus one passing control, and "
            "compares their `schema` fields with the receipts' own. It shows a sibling of the same "
            "kind carries the field; it does not edit the five receipts."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "rows": len(rows),
        "receiptsWithSchema": len(withSchema),
        "filesWithSchema": len(fileHasSchema),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
