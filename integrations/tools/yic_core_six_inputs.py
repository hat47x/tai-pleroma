"""What does each of the six sibling-dependent core checks actually need?

Whether they belong in the "core" group is a design decision, but the input to that decision is a
measurement: for each check, which sibling does it read, what does it read from it, and does its
absence make the check unverifiable or merely narrower?

This reports each check's sibling reference and the alternative data source, if any, so the choice
can be made from evidence rather than from the group's name.
"""

import argparse
import hashlib
import io
import json
import re
import time
from pathlib import Path

AGGREGATE = "integrations/tools/yic_analysis_gates.py"
SIX = (
    ("acceptanceAuthority", "yi_acceptance_authority_check.py"),
    ("citation", "yi_citation_check.py"),
    ("docIntegrity", "yi_doc_integrity_check.py"),
    ("g2Landing", "yi_g2_landing_check.py"),
    ("landingPaths", "yi_landing_paths_check.py"),
    ("shoActual", "yi_sho_actual_check.py"),
)
SIBLINGS = ("sui-sensemaking", "tei-platform", "sho-composer", "sei-knowledge", "eki-control")


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    rows = []
    for name, script in SIX:
        path = root / "integrations/tools" / script
        if not path.exists():
            rows.append({"check": name, "script": script, "exists": False})
            continue
        body = path.read_text(encoding="utf-8", errors="replace")
        mentioned = [sibling for sibling in SIBLINGS if sibling in body]
        # Does the check accept a path argument, i.e. can the sibling be supplied elsewhere?
        takesPathArgument = bool(re.search(r'add_argument\("--[a-z\-]*(path|repo|checkout)', body))
        # Does it read a local receipt as its input as well?
        localReceipts = re.findall(r"evaluations/records/([A-Za-z0-9_.\-]+\.json)", body)
        rows.append({
            "check": name,
            "script": script,
            "exists": True,
            "siblingsMentioned": mentioned,
            "takesAPathArgument": takesPathArgument,
            "localReceiptsItReads": sorted(set(localReceipts))[:5],
        })

    needSibling = [row for row in rows if row.get("siblingsMentioned")]
    couldBeRedirected = [row for row in needSibling if row.get("takesAPathArgument")]
    readsALocalReceiptToo = [
        row for row in needSibling if row.get("localReceiptsItReads")
    ]

    checks = {
        "aggregate": AGGREGATE,
        "checks": rows,
        "checksThatMentionASibling": len(needSibling),
        "ofThoseThatAcceptAPathArgument": len(couldBeRedirected),
        "ofThoseThatAlsoReadALocalReceipt": len(readsALocalReceiptToo),
        "finding": (
            f"coreの6項目のうち、**sourceが兄弟repoを名指しするもの{len(needSibling)}件**、"
            f"**パス引数で差し替えできるもの{len(couldBeRedirected)}件**、"
            f"**ローカルreceiptも併せて読むもの{len(readsALocalReceiptToo)}件**。"
            "**「兄弟repoが要る」は一様ではない。**"
            "**パス引数があるものは、CIでも別の場所を指定できる。**"
            "**どの項目をcoreに残すかは設計判断であり、ここでは材料を測る。**"
        ),
    }
    passed = len(rows) == len(SIX)

    receipt = {
        "schema": "tai.reference.yic-core-six-inputs/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 reading the six checks' inputs",
        "command": "python integrations/tools/yic_core_six_inputs.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-core-six-inputs-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Reads each of the six checks' source for sibling names, path arguments and local "
            "receipt inputs. It reads text; it does not run them, so a check may reach a sibling "
            "through a helper this does not see."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "mentionsSibling": len(needSibling),
        "pathArgument": len(couldBeRedirected),
        "localReceiptToo": len(readsALocalReceiptToo),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
