"""Check whether each of the procedure's four stop conditions can actually be evaluated.

`52-G1後の手順.md` §7 says when to stop at each stage:
  D5 — the chosen option's role is absent from the chosen product's documents;
  D6 — if SHO becomes a product, its requirements document and Owner do not exist;
  G2 — the product is not ready to receive a candidate (no requirement-ID scheme, no review);
  G5 — the analysis has not been accepted.

A stop condition that cannot be checked cannot be honoured: whoever acts after the decision would
have to guess. This measures whether each condition has a check that can run, and reports the ones
that do not.
"""

import argparse
import hashlib
import io
import json
import re
import time
from pathlib import Path

PROCEDURE = "docs/yi-constellation/analysis/52-G1後の手順.md"
# Each condition and the tools that could evaluate it.
CONDITIONS = (
    ("D5", "選んだ案の役割が、選んだ製品の文書に無い",
     ("yi_acceptance_authority_check.py", "yi_g1_status_check.py")),
    ("D6", "SHOを製品とする場合、要求文書とOwnerが実在しない",
     ("yi_sho_actual_check.py", "yi_g2_landing_check.py")),
    ("G2", "製品が候補を受ける用意（要求ID体系・レビュー）が無い",
     ("yi_g2_landing_check.py",)),
    ("G5", "分析が受理されていない",
     ("yi_g1_status_check.py",)),
)
SIBLINGS = ("sui-sensemaking", "tei-platform", "sei-cognition", "eki-fabric", "sho-composer")


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    procedure = (root / PROCEDURE).read_text(encoding="utf-8")

    # The four conditions must actually be written in the procedure.
    section = ""
    start = procedure.find("## 7.")
    if start >= 0:
        following = procedure.find("## 8.", start)
        section = procedure[start:following] if following > start else procedure[start:]

    rows = []
    for stage, wording, tools in CONDITIONS:
        stated = wording.split("（")[0].split("(")[0].strip() in section
        available = []
        for tool in tools:
            if list((root / "integrations/tools").glob(tool)):
                available.append(tool)
        rows.append({
            "stage": stage,
            "wording": wording,
            "statedInTheProcedure": stated,
            "toolsThatCouldEvaluateIt": available,
            "canBeEvaluated": stated and bool(available),
        })

    # The tools that exist for D6's condition need a product's requirements document.
    productReadiness = {}
    for sibling in SIBLINGS:
        path = root.parent / sibling
        requirements = list(path.rglob("*REQUIREMENTS*.md")) if path.is_dir() else []
        productReadiness[sibling] = len(requirements)

    unevaluable = [row["stage"] for row in rows if not row["canBeEvaluated"]]

    checks = {
        "procedure": PROCEDURE,
        "conditions": rows,
        "unevaluableConditions": unevaluable,
        "productsWithARequirementsDocument": productReadiness,
        "finding": (
            f"手順書§7の停止条件は**{len(CONDITIONS)}件**。"
            f"**手順書に書かれている条件{sum(1 for row in rows if row['statedInTheProcedure'])}件**、"
            f"**機械で判定できる条件{sum(1 for row in rows if row['canBeEvaluated'])}件**、"
            f"**判定できない条件{len(unevaluable)}件**"
            + (f"（{', '.join(unevaluable)}）" if unevaluable else "")
            + "。**停止条件は、判断の後に作業を進めるか止めるかを決める境界である。**"
            "**判定できない境界は、境界ではない。**"
        ),
    }
    passed = not unevaluable

    receipt = {
        "schema": "tai.reference.yic-stop-conditions/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 checking the post-G1 procedure's stop conditions",
        "command": "python integrations/tools/yic_stop_conditions_check.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-stop-conditions-2026-12-06.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Checks that each stop condition is written in the procedure and that a tool exists that "
            "could evaluate it. It does not evaluate the conditions themselves, and a tool existing "
            "does not prove it can decide the condition."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "conditions": len(rows),
        "evaluable": sum(1 for row in rows if row["canBeEvaluated"]),
        "unevaluable": unevaluable,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
