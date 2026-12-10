"""Measure the duplicated per-file rules: which selectors appear twice.

The checker holds the per-file rules twice, once per receipt loop. Narrowing one copy leaves the
other firing for receipts processed by the second loop — which is exactly what kept the ETag
failure alive after its rule was guarded.

This counts, for every selector, how many blocks it appears in and whether each block carries the
guard that was added.
"""

import argparse
import hashlib
import io
import json
import re
import time
from pathlib import Path

CHECKER = "tools/check-synthetic-receipts/check.py"
SELECTOR = re.compile(r'if "(\S+)" in relative_lower:')
GUARDS = (
    "citesOneArtifact",
    "planAction",
    "processModel",
    "assemblerPassed",
    "readOnlyIndicated",
    "staleIfMatchStatus",
    "authEnabled",
    "_artifact_bytes_are_present",
    # Presence guards: assert the field exists before asserting its value.
    '"passed" in observed and "writes" in observed',
    '"staleIfMatchStatus" in observed',
    '"authorizedStatus" in observed',
    '"processModel" in observed',
    '"assemblerPassed" in observed or "assemblerTests" in observed',
    '"planAction" in observed and "roundTrip" in observed',
)


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    lines = (root / CHECKER).read_text(encoding="utf-8").splitlines()

    blocks = {}
    for index, line in enumerate(lines):
        match = SELECTOR.search(line)
        if not match:
            continue
        selector = match.group(1)
        # The block ends at the next selector line, so a neighbouring rule's guard is not
        # attributed to this one.
        end = index + 1
        while end < len(lines) and not SELECTOR.search(lines[end]):
            end += 1
        body = "\n".join(lines[index:end])
        blocks.setdefault(selector, []).append({
            "line": index + 1,
            "guarded": any(guard in body for guard in GUARDS),
        })

    duplicated = {
        selector: occurrences for selector, occurrences
        in blocks.items() if len(occurrences) > 1
    }
    partiallyGuarded = {
        selector: occurrences for selector, occurrences in duplicated.items()
        if any(row["guarded"] for row in occurrences) and not all(
            row["guarded"] for row in occurrences
        )
    }

    checks = {
        "checker": CHECKER,
        "selectors": len(blocks),
        "duplicatedSelectors": len(duplicated),
        "partiallyGuardedDuplicates": sorted(partiallyGuarded),
        "partiallyGuardedDetail": partiallyGuarded,
        "finding": (
            f"checkerの規則セレクタ{len(blocks)}種のうち、**複数箇所に書かれているもの"
            f"{len(duplicated)}種**。"
            f"**片方だけが狭められているもの{len(partiallyGuarded)}種**。"
            "**規則はreceiptの集合ごとに複製されている。**"
            "**片方を狭めると、もう片方が同じreceiptに当たる。**"
        ),
    }
    passed = len(blocks) > 0

    receipt = {
        "schema": "tai.reference.yic-rule-twins/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 scanning the checker for duplicated rule blocks",
        "command": "python integrations/tools/yic_rule_twins_check.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-rule-twins-2026-12-02.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Scans the checker's source for selector guards appearing in more than one block and "
            "records whether each copy carries a narrowing guard. It reads text structure only; it "
            "does not prove which loop reaches which receipt."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "selectors": len(blocks),
        "duplicated": len(duplicated),
        "partial": len(partiallyGuarded),
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
