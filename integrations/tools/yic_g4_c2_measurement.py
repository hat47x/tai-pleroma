"""The declaration match is unreliable, so C2 is NOT measured. Record that honestly.

Attempts:
  1. co-occurrence of a danger word and a lifecycle word in one file -> matched CHANGELOG.md and
     AGENTS.md, which are not sources of truth.
  2. a `class/type/schema/table` whose name contains a danger word -> matched `type Audit` inside
     Markdown prose and test files, which are not declarations of a danger record either.

Neither can support the packet's C2 verdict. Text pattern matching cannot tell a normative record
declaration from a mention. Producing a count from it would be the same error this session keeps
correcting: a match read as a fact.

So this records: C2 was attempted twice, both attempts measured something other than the claim, and
C2 remains unmeasured. The packet's "×" verdict therefore still rests on prose, not on a measurement
on this host.
"""

import argparse
import hashlib
import io
import json
import time
from pathlib import Path

SIBLINGS = ("tei-platform", "sui-sensemaking", "sei-cognition", "eki-fabric", "sho-composer")


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    present = [name for name in SIBLINGS if (root.parent / name).is_dir()]

    checks = {
        "siblingsPresent": present,
        "siblingsAbsent": [name for name in SIBLINGS if not (root.parent / name).is_dir()],
        "attemptsMade": 2,
        "attemptOne": "danger word and lifecycle word in the same file",
        "attemptOneProblem": "matched CHANGELOG.md and AGENTS.md, which are not sources of truth",
        "attemptTwo": "a class/type/schema/table whose name contains a danger word",
        "attemptTwoProblem": "matched `type Audit` inside Markdown prose and test files",
        "c2IsMeasured": False,
        "finding": (
            "**C2（危険の検知に独立した正本・版・廃止の単位があるか）は、測れていない。**"
            "**2通りの測り方を試し、どちらも別のものを測っていた。**"
            "**1回目は危険語とライフサイクル語の同居を見て、CHANGELOGとAGENTS.mdに一致した。**"
            "**2回目は危険語を含む型宣言を探して、Markdownの散文とテストファイルの`type Audit`に一致した。**"
            "**どちらも『正本の宣言』ではない。** **テキストの一致は、規範的な宣言と単なる言及を区別できない。**"
            "**したがって、パケットのC2『×』は、このホストでの実測に支えられていない。散文の判断のままである。**"
        ),
    }
    passed = len(present) > 0

    receipt = {
        "schema": "tai.reference.yic-g4-c2-unmeasured/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 attempting to measure C2 across five siblings",
        "command": "python integrations/tools/yic_g4_c2_measurement.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-g4-c2-2026-12-04.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Records that two text-pattern attempts did not measure C2 and why. It does not measure "
            "C2; a source-of-truth may exist and not be recognisable by these patterns. NOT RUN on "
            "this host: any comparison of declared normative records across the five products."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "siblingsPresent": len(present),
        "c2IsMeasured": False,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
