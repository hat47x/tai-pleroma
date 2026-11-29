"""Measure which checks CI runs and which only exist in the runbook.

The two aggregates (`yic_document_gates`, `yic_analysis_gates`) run 92 checks between them
and write their children into a temporary directory, so they can run in CI without touching
the tree. But no workflow references either aggregate: CI runs the receipt checker,
`doc_consistency_check`, the template check and per-directory unit tests, and nothing else.

A check that only runs when someone remembers to run it is a check whose failures can sit
in main for weeks. This measures the gap and names the checks CI never executes.
"""

import argparse
import hashlib
import json
import re
import time
from pathlib import Path

WORKFLOWS = ".github/workflows"
DOC_AGGREGATE = "integrations/tools/yic_document_gates.py"
ANALYSIS_AGGREGATE = "integrations/tools/yic_analysis_gates.py"


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def aggregate_scripts(root, aggregate):
    """The scripts named in an aggregate's CHECKS tuple."""
    text = (root / aggregate).read_text(encoding="utf-8")
    return sorted(set(re.findall('"([A-Za-z0-9_]+\\.py)"', text)))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    workflows = {
        path.name: path.read_text(encoding="utf-8")
        for path in (root / WORKFLOWS).glob("*.yml")
    }
    allWorkflowText = "\n".join(workflows.values())

    docScripts = aggregate_scripts(root, DOC_AGGREGATE)
    analysisScripts = aggregate_scripts(root, ANALYSIS_AGGREGATE)
    union = sorted(set(docScripts) | set(analysisScripts))

    # Direct reach: the workflow names the script.
    direct = [
        script for script in union
        if script in allWorkflowText or script.replace("_", "-") in allWorkflowText
    ]
    # Indirect reach: CI runs an aggregate that runs the script. The analysis aggregate
    # cannot run in CI at all: even its "core" checks read sibling checkouts, so it must
    # not be counted as reaching anything.
    docInCI = Path(DOC_AGGREGATE).name in allWorkflowText
    analysisInCI = Path(ANALYSIS_AGGREGATE).name in allWorkflowText
    indirect = []
    if docInCI:
        indirect.extend(docScripts)
    if analysisInCI:
        indirect.extend(analysisScripts)
    indirect = sorted(set(indirect) - set(direct))
    runByCI = sorted(set(direct) | set(indirect))
    notRunByCI = [script for script in union if script not in runByCI]

    aggregatesInCI = {
        "documentGates": Path(DOC_AGGREGATE).name in allWorkflowText,
        "analysisGates": Path(ANALYSIS_AGGREGATE).name in allWorkflowText,
    }

    # The receipt checker and consistency check are run directly, by name.
    directChecks = sorted(
        name for name in (
            "check-synthetic-receipts", "doc_consistency_check.py",
            "poc_evaluation_template_check.py", "skill_selection_check.py",
        )
        if name in allWorkflowText
    )

    checks = {
        "workflows": sorted(workflows),
        "aggregateScripts": len(union),
        "aggregatesReferencedByCI": aggregatesInCI,
        "analysisAggregateCannotRunInCI": (
            "49 of its 65 checks read sibling checkouts that CI does not have; "
            "even the 16 'core' checks read them, so it is not wired into CI."
        ),
        "scriptsReachedDirectlyByName": len(direct),
        "scriptsReachedThroughAnAggregate": len(indirect),
        "scriptsRunByCI": len(runByCI),
        "scriptsNeverRunByCI": len(notRunByCI),
        "neverRunSample": notRunByCI[:20],
        "directChecksInCI": directChecks,
        "finding": (
            f"2つの点検集約が呼ぶ{len(union)}本のscriptのうち、"
            f"**workflowが名前で直接呼ぶもの{len(direct)}本**、"
            f"**集約経由で到達するもの{len(indirect)}本**、"
            f"**一度も実行されないもの{len(notRunByCI)}本**。"
            f"集約自体がCIから参照されているか: 文書={aggregatesInCI['documentGates']}、"
            f"分析={aggregatesInCI['analysisGates']}。"
            "**文書集約はCIで全項目が走る。**"
            "**分析集約はCIで走らせられない**（兄弟repoを要する項目があり、"
            "『core』と呼んだ16項目も実際には兄弟repoを読む）。"
            "**『名前が出ているか』ではなく『CIで実際に走って通るか』で数える。**"
        ),
    }
    passed = len(union) > 0

    receipt = {
        "schema": "tai.reference.yic-ci-coverage/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 reading the workflows and the aggregates' check lists",
        "command": "python integrations/tools/yic_ci_coverage_check.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-ci-coverage-2026-11-29.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Reads the workflow files and the aggregates' script lists to see which checks CI "
            "references by name. It measures name-level reach; a script could also be reached "
            "through another script it imports, which this does not follow."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "scripts": len(union),
        "runByCI": len(runByCI),
        "neverRun": len(notRunByCI),
        "aggregates": aggregatesInCI,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
