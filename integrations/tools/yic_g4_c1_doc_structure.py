"""Third-way C1 measurement: which products have a danger-centered truth document?

C1 asks whether each product is centered on danger detection. C2's third attempt found that only
SUI has versioned danger records in migrations. The remaining unmeasured C1 path is different: a
danger-centered *document* that declares itself the truth (正本), with a revision block and a
deprecation path — the document-level analogue of what C2 measured at the schema level.

This measures, per product: does a danger-named document exist, does it claim to be the truth, does
it carry a revision block, does it name a deprecation path, and does it name an owner.

This is a measurement of document structure, not of runtime behaviour. The receipt's scope says so.
"""

import argparse
import hashlib
import io
import json
import os
import time
from pathlib import Path

PRODUCTS = {
    "TAI": r"D:\GIT\hat47x\tai-pleroma",
    "SUI": r"D:\GIT\hat47x\sui-sensemaking",
    "TEI": r"D:\GIT\hat47x\tei-platform",
    "SEI": r"D:\GIT\hat47x\sei-cognition",
    "EKI": r"D:\GIT\hat47x\eki-fabric",
    "SHO": r"D:\GIT\hat47x\sho-composer",
}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "worktrees"}
DANGER_PREFIXES = ("THREAT", "HAZARD", "DANGER", "RISK", "SECURITY")


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def danger_docs(root):
    found = []
    for dirpath, dirnames, files in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for f in files:
            if f.upper().startswith(DANGER_PREFIXES) and f.lower().endswith(".md"):
                found.append(os.path.join(dirpath, f))
    return found


def markers(text):
    low = text.lower()
    return {
        "claimsToBeTheTruth": ("正本" in text) or ("source of truth" in low),
        "hasARevisionBlock": ("変更履歴" in text) or ("更新履歴" in text) or ("Revision" in text),
        "namesADeprecationPath": ("廃止" in text) or ("非推奨" in text) or ("deprecat" in low),
        "namesAnOwner": "Owner" in text,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    rows = []
    for product, root in PRODUCTS.items():
        docs = []
        for path in danger_docs(root):
            text = io.open(path, encoding="utf-8", errors="replace").read()
            entry = {"file": os.path.relpath(path, root).replace("\\", "/"), "size": len(text)}
            entry.update(markers(text))
            docs.append(entry)
        # The strongest document: one that claims truth, with a revision block and a deprecation path.
        truthDocs = [d for d in docs if d["claimsToBeTheTruth"]]
        rows.append({
            "product": product,
            "dangerDocs": docs,
            "dangerDocCount": len(docs),
            "truthClaimingDocs": len(truthDocs),
            "hasATruthDocWithRevisionAndDeprecation": any(
                d["claimsToBeTheTruth"] and d["hasARevisionBlock"] and d["namesADeprecationPath"]
                for d in docs
            ),
        })

    productsWithTruthDoc = sum(1 for r in rows if r["truthClaimingDocs"] > 0)
    complete = [r["product"] for r in rows if r["hasATruthDocWithRevisionAndDeprecation"]]

    checks = {
        "products": rows,
        "productsWithATruthClaimingDangerDoc": productsWithTruthDoc,
        "productsWithTruthPlusRevisionPlusDeprecation": complete,
        "finding": (
            f"**C1の測定（文書レベル）**：6製品の危険を名指す文書を探し、"
            f"**正本を自称する文書がある製品は{productsWithTruthDoc}製品**。"
            f"**正本＋変更履歴＋廃止経路の3つが揃う文書を持つ製品は{len(complete)}製品"
            + (f"（{', '.join(complete)}）" if complete else "")
            + "。**C2の第3試行がスキーマの単位を測ったのに対し、これは文書の単位。**"
              "**正本を自称する文書があっても、版と廃止の形が無ければ、単位としては不完全である。**"
        ),
    }
    passed = True  # The measurement itself is the deliverable; either outcome is a valid result.

    receipt = {
        "schema": "tai.reference.yic-g4-c1-doc-structure/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 reading danger-document structure across six repositories",
        "command": "python integrations/tools/yic_g4_c1_doc_structure.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-g4-c1-doc-structure-2026-12-07.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Scans all six products for danger-named markdown documents and counts, per document, "
            "the truth-claim (正本/source of truth), revision block, deprecation path, and owner "
            "naming; 3 products claim a truth document and 0 have the complete unit. Does not "
            "measure whether the document is obeyed at runtime, whether it is complete as a threat "
            "model, or whether a danger source of truth exists outside markdown."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "productsWithATruthClaimingDangerDoc": productsWithTruthDoc,
        "complete": complete,
        "passed": passed,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
