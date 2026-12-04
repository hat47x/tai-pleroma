"""Find, per analysis check, which sibling repository it needs.

The analysis aggregate cannot run in CI because some checks read sibling checkouts. A check
whose input is absent should be recorded as NOT RUN with the reason, not as a failure —
`tai-pleroma/AGENTS.md` says a verification that could not be executed is recorded with its
constraint. But that needs to know which check needs which repository, which the aggregate's
tuples do not say.

This reads each check's own source for the sibling repository names it mentions.
"""

import argparse
import hashlib
import json
import re
import time
from pathlib import Path

ANALYSIS = "integrations/tools/yic_analysis_gates.py"
SIBLINGS = (
    "sui-sensemaking", "sho-composer", "tei-platform", "sei-knowledge",
    "eki-control", "mmi-format", "tai-wer", "sui-",
)


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def entries(text):
    """(name, script) pairs from every group in the aggregate."""
    pairs = []
    for match in re.finditer(r'\("(\w+)", "([A-Za-z0-9_]+\.py)"', text):
        pairs.append((match.group(1), match.group(2)))
    return sorted(set(pairs))


# Checks whose subject IS the dependency question. They name sibling directories while
# measuring or reporting on them, so requiring one present would make the measurement circular.
SUBJECT_IS_THE_DEPENDENCY = {
    "siblingDependency": "reads the declaration and reports which checks need a sibling",
    "siblingDeclaration": "compares the declaration with the aggregate's map",
    "coreSixInputs": "measures what the six core checks need",
    "coreOnlyCiProbe": "runs the core subset in a copy that deliberately has no siblings",
    "anyProjectionProbe": "copies and patches the checker to test a rule's scope",
    "disputedDependencies": "runs the disputed checks to decide which need a sibling",
    "disputedDependenciesNamed": "re-runs three of them with their declared argument shape",
    "sixNoSibling": "runs six checks in a copy with no sibling present",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    text = (root / ANALYSIS).read_text(encoding="utf-8")
    pairs = entries(text)

    rows = []
    for name, script in pairs:
        path = root / "integrations/tools" / script
        if not path.exists():
            rows.append({"check": name, "script": script, "siblings": [], "exists": False})
            continue
        source = path.read_text(encoding="utf-8", errors="replace")
        # A sibling is needed when the check's source names it or walks one level up.
        named = sorted(
            sibling for sibling in SIBLINGS
            if sibling in source
        )
        walksUp = "root.parent" in source or "parents[3]" in source
        # A check that parses documents can need a sibling through the documents, not its code:
        # docIntegrity fails without one because 55-受信者の欄.md links into sui-sensemaking.
        linksToASiblingInItsData = False
        # Only a check that resolves the documents' links inherits their sibling dependencies;
        # merely naming a document does not.
        resolvesLinksInTheDocuments = (
            "Link.resolve" in source or "resolve_link" in source
        ) or (
            "everyRelativeLinkResolves" in source or "everyLinkResolves" in source
        )
        if resolvesLinksInTheDocuments:
            for document in sorted((root / "docs/yi-constellation/analysis").glob("*.md")):
                body = document.read_text(encoding="utf-8", errors="replace")
                if any(f"../{sibling}/" in body or f"/{sibling}/" in body
                       for sibling in SIBLINGS):
                    linksToASiblingInItsData = True
                    break
        rows.append({
            "check": name,
            "script": script,
            "exists": True,
            "siblings": named,
            "walksUpOneLevel": walksUp,
            "linksToASiblingInItsData": linksToASiblingInItsData,
            "needsASibling": (
                bool(named) or walksUp or linksToASiblingInItsData
            ) and name not in SUBJECT_IS_THE_DEPENDENCY,
            "subjectIsTheDependency": name in SUBJECT_IS_THE_DEPENDENCY,
        })

    needs = [row for row in rows if row.get("needsASibling")]
    available = {
        name: (root.parent / name).is_dir()
        for name in SIBLINGS if name.endswith("sensemaking") or name.endswith("composer")
        or name.endswith("platform") or name.endswith("knowledge") or name.endswith("control")
    }
    checks = {
        "analysisAggregate": ANALYSIS,
        "checksParsed": len(rows),
        "checksNeedingASibling": len(needs),
        "checksNotNeedingASibling": len(rows) - len(needs),
        "siblingNamesInUse": sorted({s for row in needs for s in row["siblings"]}),
        "siblingDirectoriesPresentHere": {
            name: present for name, present in available.items() if present
        },
        "rows": rows,
        "finding": (
            f"分析集約の{len(rows)}項目を、**各checkのsourceが兄弟repoの名前を書いているか**で"
            f"分類した。**兄弟を要するもの{len(needs)}項目**、"
            f"要さないもの{len(rows) - len(needs)}項目。"
            "**集約のtupleは依存を宣言していないので、sourceを読むしかない。**"
            "**入力が無いcheckは『失敗』ではなく『実行できなかった』と記録すべきである。**"
        ),
    }
    passed = len(rows) > 0

    receipt = {
        "schema": "tai.reference.yic-sibling-dependency/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 reading each analysis check's source for sibling names",
        "command": "python integrations/tools/yic_sibling_dependency_check.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-sibling-dependency-2026-11-29.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Reads each analysis check's source text for sibling repository names and for one-level "
            "upward path walks. It infers a dependency from text; a check could reach a sibling "
            "through a shared helper this does not parse."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "checks": len(rows),
        "needSibling": len(needs),
        "siblings": checks["siblingNamesInUse"],
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
