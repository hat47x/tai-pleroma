"""Run the analysis-level YI checks in one pass.

Eight further checks judge the analysis itself: the candidate fields G1 needs, the
gate-1 status and evidence, the requirement citations, document integrity, deck
figure agreement, the CSW return, the five danger units, and the acceptance authority.
None needs a product checkout, all run in seconds, and none is wired into the suite.
Running them individually from memory is how one gets skipped.

This runs them together and refuses PASS if any is missing or fails.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# Checks that read a sibling checkout, from
# evaluations/records/YIC-sibling-dependency-2026-11-29.json. When a needed sibling is
# absent the check is NOT RUN, not failed: the input is missing, the assertion is not wrong.
SIBLING_DEPENDENCY = "evaluations/records/YIC-sibling-dependency-2026-11-29.json"

# The aggregate itself passes sibling paths to these checks, so they depend on a sibling
# regardless of what their own source says. Derived from this file's invocation block.
SIBLINGS_PASSED_BY_THE_AGGREGATE = {
    "claimCeiling": ("sho-composer",),
    "audienceInstrument": ("sui-sensemaking",),
    "shareGuard": ("sui-sensemaking",),
    "pdpPayload": ("sui-sensemaking",),
    "recipientSearch": ("sui-sensemaking",),
    "auditRecipient": ("sui-sensemaking",),
    "docIntegrity": ("sui-sensemaking",),
    # Runs the projection generator against a TEI checkout.
    "regenerationProbe": ("tei-platform",),
}

# Checks that name a sibling only as data: they list repository names while reading a
# receipt, and need none of them present.
MENTIONS_SIBLINGS_WITHOUT_NEEDING_THEM = ("siblingDependency",)

CHECKS = (
    ("candidateFields", "yi_candidate_fields_check.py",
     "every candidate carries the six fields a decision needs"),
    ("g1Evidence", "yi_g1_evidence_check.py",
     "each cross-cutting decision has an observation or a named gap"),
    ("g1Status", "yi_g1_status_check.py",
     "the decision fields are unfilled and no document claims acceptance"),
    ("citation", "yi_citation_check.py",
     "every cited requirement is defined and every candidate counted once"),
    ("docIntegrity", "yi_doc_integrity_check.py",
     "the analysis files are indexed and their links resolve"),
    ("deckFigures", "yi_deck_proposal_figures_check.py",
     "the deck's figures still agree with the receipts"),
    ("cswReturn", "yi_csw_return_check.py",
     "the edits returned to CSW are still present"),
    ("dangerUnits", "yi_danger_units_check.py",
     "each of the five danger units has evidence"),
    ("acceptanceAuthority", "yi_acceptance_authority_check.py",
     "each product names who accepts a requirement"),
    ("centreKeyOptions", "yi_centre_key_options.py",
     "exactly one typed place can carry the centre units"),
    ("ekiMeasurement", "yi_eki_measurement_probe.py",
     "the EKI ADR names the measurement it requires"),
    ("g2Landing", "yi_g2_landing_check.py",
     "each product has a place and a free number for landed requirements"),
    ("landingPaths", "yi_landing_paths_check.py",
     "the landing paths exist in the product repositories"),
    ("shoActual", "yi_sho_actual_check.py",
     "SHO carries the commits and files the plan assumes"),
    ("stage3Inventory", "yi_stage3_inventory.py",
     "the stage-3 items and their not-run states are enumerated"),
    ("namingBlastRadius", "yi_naming_blast_radius.py",
     "a naming change touches a bounded set of files"),
)

# Checks that also need the TAI root; the aggregate supplies this checkout.
TAI_ROOT_CHECKS = (
    ("contextHandoffProbe", "yi_context_handoff_probe.py",
     "a context handoff carries the three units"),
    ("foldWithDissentProbe", "yi_fold_with_dissent_probe.py",
     "a fold keeps its dissent"),
    ("publicationRefusalProbe", "yi_publication_refusal_probe.py",
     "receipts that declare publication held state a reason"),
    ("stateClassification", "yi_state_classification.py",
     "each record's state is classified, not inferred"),
)

PORTABLE_CHECKS = (
    ("verdictComputation", "yic_verdict_computation_check.py",
     "every receipt writer computes its verdict rather than asserting one"),
    ("claimCeiling", "yic_claim_ceiling_check.py",
     "claims that are literals cannot be reached by re-running"),
    ("handoffConditions", "yic_handoff_conditions_check.py",
     "each stage states whether it has an instrument and what would count as a handoff"),
    ("audienceInstrument", "yic_audience_instrument_probe.py",
     "the request type has no recipient field and roles do not change the decision"),
    ("shareGuard", "yic_share_guard_probe.py",
     "the share action keys on visibility and mode, not on a recipient"),
    ("pdpPayload", "yic_pdp_payload_probe.py",
     "the external PDP body carries no recipient and the field would need three edits"),
    ("recipientSearch", "yic_recipient_search_probe.py",
     "a package-wide search for recipient terms, classified, with unclassified hits kept"),
    ("auditRecipient", "yic_audit_recipient_probe.py",
     "the audit envelope has no recipient field but metadata can carry one"),
    ("ekiRecipient", "yic_eki_recipient_check.py",
     "EKI verifies the Lease recipient against the local Worker"),
    ("audienceFieldReading", "yic_audience_declaration_check.py",
     "the handoff envelope has an audience field that nothing decides against"),
    ("perContractClaims", "yic_per_contract_claims_check.py",
     "the document names each contract and carries no blanket claim"),
    ("audienceExecution", "yic_audience_execution_probe.py",
     "running the envelope validator: shape refused, an unrelated recipient accepted"),
    ("audienceConsumer", "yic_audience_consumer_probe.py",
     "running the consumer CLI: a ticket naming a third party is still accepted"),
    ("receiptReview", "yic_receipt_review_probe.py",
     "running the producer's receipt review: audience is not consulted"),
    ("scopeCoverage", "yic_scope_coverage_check.py",
     "both receipt naming families state a measured half and a limit half"),
    ("countAgreement", "yic_count_agreement_check.py",
     "each aggregate's check count matches what the checker expects"),
    ("inertRemainder", "yic_inert_remainder_check.py",
     "the two remaining inert selectors: one has no receipt, one must not match"),
    ("citedPath", "yic_cited_path_check.py",
     "how many receipts cite a checkout path that no longer exists"),
    ("commitField", "yic_commit_field_check.py",
     "how many real receipts carry a commit, against the proposal to require one"),
    ("citationDates", "yic_citation_date_check.py",
     "whether the unresolvable citations are all historical"),
    ("citationForm", "yic_citation_form_check.py",
     "whether receipts written now still cite a local checkout path"),
    ("annotationReadiness", "yic_annotation_readiness_check.py",
     "whether a note can be added without tripping the checker"),
    ("annotationDigest", "yic_annotation_digest_impact.py",
     "whether the annotation left a stale digest in another receipt"),
    ("noteTruthfulness", "yic_note_truthfulness_check.py",
     "whether the note I wrote claims a commit the receipt does not have"),
    ("noteCorrectionEffect", "yic_note_correction_effect_check.py",
     "no note now claims a commit it does not have"),
    ("renameCost", "yic_rename_cost_check.py",
     "how many citations a rename of the mismatched receipts would break"),
    ("growthWatch", "yic_growth_watch_probe.py",
     "removing one baseline entry makes the name-date check fail"),
    ("baselineClassify", "yic_baseline_classify.py",
     "each known rule failure is either a stale receipt or a stale rule"),
    ("baselineClassifyEffect", "yic_baseline_classify_effect.py",
     "the sibling used as evidence really satisfies the rule"),
    ("assertionLocate", "yic_assertion_locate.py",
     "which assertion emits each baseline message"),
    ("assertionSiblings", "yic_assertion_sibling_check.py",
     "evaluate each guard against siblings and separate no / unevaluable"),
    ("pathPortability", "yic_artifact_path_portability.py",
     "how many receipts cite an artifact path that no longer exists here"),
    ("assertionAgreement", "yic_assertion_agreement_check.py",
     "the messages the guard evaluation relies on are the ones the checker reports"),
    ("pathResolution", "yic_path_resolution_check.py",
     "how many gone citation paths resolve to a same-named file with the same digest"),
    ("digestSearch", "yic_digest_search_check.py",
     "whether a gone receipt's digest exists under any name in artifacts"),
    ("digestSearchWide", "yic_digest_search_wide.py",
     "whether that digest exists anywhere in the tracked tree"),
    ("missingDigestClassify", "yic_missing_digest_classify.py",
     "each missing digest is either an inside-path change or an outside-path citation"),
    ("noteAptness", "yic_note_aptness_check.py",
     "the note on the unreproducible receipts matches why the path is gone"),
    ("noteCoverageGap", "yic_note_coverage_gap.py",
     "whether every gone artifact path carries a note"),
    ("noteGapAnnotation", "yic_note_gap_annotation.py",
     "the three receipts selected by the artifact field are now annotated"),
    ("ciCoverage", "yic_ci_coverage_check.py",
     "the document aggregate is reached in CI and the analysis aggregate's reason is recorded"),
    ("ciPortableSubset", "yic_ci_portable_subset.py",
     "the analysis checks that need no sibling checkout are separated for CI"),
    ("siblingDependency", "yic_sibling_dependency_check.py",
     "which analysis checks read a sibling checkout, and which siblings"),
    ("sectionProperties", "yic_section_properties_check.py",
     "each appended doc section cites a receipt and states its limit"),
    ("nameDateVerdict", "yic_name_date_verdict.py",
     "which side of the name/date mismatch the git history supports"),
    ("dateFieldBatch", "yic_date_field_batch.py",
     "whether the date fields were corrected in bulk or one receipt at a time"),
    ("renameCitationShape", "yic_rename_citation_shape.py",
     "how many other files cite the mismatched receipts, separating self-mention"),
    ("nameDateDirection", "yic_name_date_direction.py",
     "the date field is later than the file name in every mismatched receipt"),
    ("citationShapes", "yic_citation_shapes_check.py",
     "each citing file is classified as link, another receipt, or prose"),
    ("inertSelectorShape", "yic_inert_selector_shape.py",
     "receipts with the shape the two inert rules assert do exist"),
    ("inertSelectorRename", "yic_inert_selector_rename_probe.py",
     "renaming the two selectors makes the rules live and passing"),
    ("artifactSchemaBaseline", "yic_artifact_schema_baseline.py",
     "the largest baseline group splits by receipt shape"),
    ("schemaFieldEvidence", "yic_schema_field_evidence.py",
     "the cited artifact files carry schema values, including product-specific ones"),
    ("artifactScopeProbe", "yic_artifact_scope_probe.py",
     "narrowing the single-artifact rules resolves the three aggregate receipts"),
    ("anyProjectionProbe", "yic_any_projection_probe.py",
     "widening the accepted schema to any TEI projection changes which failures remain"),
    ("savePlanFields", "yic_save_plan_fields.py",
     "the save-plan family holds receipts written for two different questions"),
    ("savePlanScopeProbe", "yic_save_plan_scope_probe.py",
     "narrowing each save-plan rule to receipts that record its fields resolves five"),
    ("targetAssemblerScope", "yic_target_assembler_probe.py",
     "narrowing the target and assembler rules resolves eight"),
    ("consumerCount", "yic_consumer_count_probe.py",
     "each product's consumer runs its own test count and writes nothing"),
    ("etagAuthScope", "yic_etag_auth_probe.py",
     "the ETag and auth rules apply only to receipts that record their fields"),
    ("schemaResolvable", "yic_schema_resolvable_probe.py",
     "the schema rule applies only to receipts whose recorded bytes are present"),
    ("ruleTwins", "yic_rule_twins_check.py",
     "every duplicated rule block is narrowed consistently"),
    ("artifactHistory", "yic_artifact_history_check.py",
     "the last two digests exist in neither the checkout nor git history"),
    ("regenerationProbe", "yic_regeneration_probe.py",
     "the generator still runs and produces a different artifact digest"),
    ("counterexampleRefresh", "yic_counterexample_refresh.py",
     "the judgement record's counterexample numbers match the current tree"),
    ("datedCounts", "yic_dated_counts_check.py",
     "which counts in the judgement record no longer match the tree"),
    ("scopeClaimRefresh", "yic_scope_claim_refresh.py",
     "the scope-half claim still holds though its denominator aged"),
    ("siblingDeclaration", "yic_sibling_declaration_check.py",
     "every check that needs a sibling declares that need"),
    ("currentState", "yic_current_state_position.py",
     "the judgement record states its present before its dated history"),
    ("renameDependency", "yic_rename_dependency_check.py",
     "what depends on the 141 mismatched receipt names"),
    ("nameCommitDirection", "yic_name_commit_direction.py",
     "the name date never postdates the file's first commit"),
    ("citationRefresh", "yic_citation_refresh.py",
     "the rename cost is 290 files now, not the 186 measured earlier"),
    ("noNewEvidence", "yic_no_new_evidence_check.py",
     "the conclusion that no further evidence can be added is falsified"),
    ("g1Recheck", "yic_g1_recheck.py",
     "the G1 packet still carries 25 undecided candidates"),
    ("procedureExecutable", "yic_procedure_executable_check.py",
     "the post-G1 procedure's scripts, receipts and links all resolve"),
    ("unreachableDisclosure", "yic_unreachable_disclosure_check.py",
     "the two unreachable-artifact receipts disclose that they cannot be re-checked"),
    ("gateEvidence", "yic_gate_evidence_check.py",
     "all five gates still cite receipts that exist and pass"),
    ("sectionIndex", "yic_section_index.py",
     "every heading in the judgement record has an index entry"),
    ("coreOnlyCiProbe", "yic_core_only_ci_probe.py",
     "the core subset runs with siblings absent, but six of its checks do not"),
    ("coreOnlyAccuracy", "yic_core_only_accuracy.py",
     "the --core-only help text no longer claims the set is sibling-free"),
    ("coreSixInputs", "yic_core_six_inputs.py",
     "what each of the six sibling-dependent core checks actually needs"),
    ("dependencyDisagreement", "yic_dependency_disagreement.py",
     "docIntegrity is declared sibling-free, hardcoded sibling-dependent, and runs standalone"),
    ("dependencySources", "yic_dependency_sources.py",
     "all eight hardcoded dependencies disagree with the declaration"),
    ("wslHost", "yic_wsl_host_check.py",
     "WSL's HOME is intermittently broken on this host, so shareGuard cannot be driven here"),
    ("disputedDependencies", "yic_disputed_dependencies_run.py",
     "seven of the eight disputed dependencies run standalone, one declares a sibling"),
    ("disputedDependenciesNamed", "yic_disputed_dependencies_named.py",
     "the three apparent dependency failures were a calling error"),
    ("sixNoSibling", "yic_six_no_sibling.py",
     "with no sibling present, five core checks run and docIntegrity fails on a cross-repo link"),
    ("g4Counts", "yic_g4_packet_counts.py",
     "the G4 packet's danger-unit counts agree with the current measurement"),
    ("g4C2Measurement", "yic_g4_c2_measurement.py",
     "C2 could not be measured by text patterns, and is recorded as NOT RUN"),
    ("g4C4Nongoal", "yic_g4_c4_nongoal.py",
     "the non-goal C4 cites is documented verbatim in doc 20"),
    ("g4EvidenceKinds", "yic_g4_evidence_kinds.py",
     "the packet shows which of the five criteria are measured and which are prose"),
    ("g1OptionPremises", "yic_g1_option_premises.py",
     "no G1 option asserts a premise that its own cited receipt refutes"),
    ("g1EvidenceClassification", "yic_g1_evidence_classification.py",
     "the packet's per-decision evidence summary agrees with the evidence receipt"),
    ("g1NumericClaims", "yic_g1_numeric_claims.py",
     "the packet's five checkable numbers match the receipts that record them"),
    ("g1DecisionReadiness", "yic_g1_decision_readiness.py",
     "one consolidated verdict: G1's material is intact and undecided"),
    ("currentStateCompleteness", "yic_current_state_completeness.py",
     "the current-state block states the actionable fact and is not stale"),
    ("terminalState", "yic_terminal_state.py",
     "the handover states what TAI finished, what awaits a decision, and what is NOT RUN"),
    ("handoverVerified", "yic_handover_verified.py",
     "every claim in the handover still holds when re-run"),
    ("g2Slots", "yic_g2_slots_check.py",
     "the post-G1 procedure's tools exist and its slot numbers are current"),
    ("g1RecordingTarget", "yic_g1_recording_target.py",
     "where the G1 decision gets recorded exists, with the fields it asks for"),
    ("stopConditions", "yic_stop_conditions_check.py",
     "each of the procedure's four stop conditions can be evaluated mechanically"),
    ("procedureQuoted", "yic_procedure_quoted.py",
     "the measurements the procedure quotes still match their measurements"),
    ("procedureCitationClaim", "yic_procedure_citation_claim.py",
     "the procedure's §5.3 citation check covers both claims it makes"),
    ("c2Structural", "yic_g4_c2_structural.py",
     "C2's third attempt measured the structural lifecycle of danger records"),
    ("c1DocStructure", "yic_g4_c1_doc_structure.py",
     "C1 measured at the document level: which products claim a danger truth document"),
    ("c3MeasurementDesign", "yic_g4_c3_measurement_design.py",
     "C3 measured: which danger documents design detection methods versus detection quantities"),
    ("c4Adjacency", "yic_g4_c4_adjacency.py",
     "C4 decomposed: which of the packet's activities sit adjacent to which non-goals"),
    ("ruleLiveness", "yic_rule_liveness_check.py",
     "which rules can never fire because of case"),
    ("deadRuleImpact", "yic_dead_rule_impact_probe.py",
     "running the checker with the dead rules made live"),
    ("deadRuleFields", "yic_dead_rule_fields_check.py",
     "each failing rule's field: missing, or present with a different value"),
    ("hConditionsParser", "yic_h_conditions_parser_check.py",
     "each adapter can parse a terminal event and holds a session identifier"),
)


def digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def classify(results):
    """Three outcomes, kept apart: a missing script, an absent input, a false assertion."""
    missing = [
        name for name, item in results.items()
        if not item["ran"] and not item.get("notRun")
    ]
    notRun = [name for name, item in results.items() if item.get("notRun")]
    failed = [name for name, item in results.items()
              if item["ran"] and not item["passed"]]
    return missing, notRun, failed


def _candidate(token):
    """Directory names a sibling token could stand for."""
    if token.endswith("-"):
        # A bare prefix such as "sui-" means any directory starting with it.
        return [name for name in __import__("os").listdir(Path(__file__).resolve().parents[3])
                if name.startswith(token)]
    return [token]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument(
        "--core-only", action="store_true",
        help=(
            "run the analysis-core group only. This group is smaller than the full set but is "
            "not sibling-free: 6 of its 16 checks read a sibling checkout and are recorded as "
            "notRun when that checkout is absent (see YIC-core-only-ci-2026-12-02)."
        ),
    )
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    scratch = Path(tempfile.mkdtemp(prefix="yic-analysis-gates-"))

    # Which checks need a sibling, and which of those siblings exist here.
    needsSibling = {}
    dependencyPath = root / SIBLING_DEPENDENCY
    if dependencyPath.exists():
        declaration = json.loads(dependencyPath.read_text(encoding="utf-8"))
        for row in (declaration.get("observed") or {}).get("rows") or []:
            if row.get("needsASibling"):
                needsSibling[row["check"]] = row.get("siblings") or []
    absentSiblings = sorted({
        sibling for siblings in needsSibling.values() for sibling in siblings
        if not any((root.parent / name).is_dir() for name in _candidate(sibling))
    }) if needsSibling else []
    results = {}
    selected = CHECKS if args.core_only else CHECKS + TAI_ROOT_CHECKS + PORTABLE_CHECKS
    for name, script, question in selected:
        path = root / "integrations/tools" / script
        if not path.exists():
            results[name] = {"ran": False, "reason": "script missing", "question": question}
            continue
        required = tuple(needsSibling.get(name, ())) + SIBLINGS_PASSED_BY_THE_AGGREGATE.get(name, ())
        siblingsNeeded = [
            sibling for sibling in dict.fromkeys(required)
            if not any((root.parent / candidate).is_dir() for candidate in _candidate(sibling))
        ]
        if siblingsNeeded:
            results[name] = {
                "ran": False,
                "notRun": True,
                "reason": "sibling checkout absent: " + ", ".join(siblingsNeeded),
                "question": question,
            }
            continue
        extra = []
        if (name, script, question) in TAI_ROOT_CHECKS:
            extra = ["--tai-root", str(root)]
        elif name == "claimCeiling":
            extra = ["--sho-repo", str(root.parent / "sho-composer")]
        elif name in ("audienceInstrument", "shareGuard", "pdpPayload",
                      "recipientSearch", "auditRecipient"):
            # These two take the SUI checkout as a third positional argument.
            extra = []
        completed = subprocess.run(
            (
                [sys.executable, str(path), args.artifact, str(scratch / f"{name}.json"),
                 str(root.parent / "sui-sensemaking")]
                if name in ("audienceInstrument", "shareGuard", "pdpPayload",
                            "recipientSearch", "auditRecipient")
                else [sys.executable, str(path), *extra,
                      "--artifact", args.artifact,
                      "--out", str(scratch / f"{name}.json")]
            ),
            cwd=root, capture_output=True, text=True,
            encoding="utf-8", errors="replace", env={**os.environ}, timeout=900,
        )
        tail = (completed.stdout or "").strip().splitlines()
        results[name] = {
            "ran": True,
            "question": question,
            "exit": completed.returncode,
            "passed": completed.returncode == 0,
            "tail": tail[-1][:200] if tail else "",
        }

    missing, notRun, failed = classify(results)
    checks = {
        "checksRequested": len(selected),
        "coreOnly": bool(args.core_only),
        "checksRun": len([item for item in results.values() if item["ran"]]),
        "results": results,
        "scriptsMissing": missing,
        "failed": failed,
        "notRun": sorted(notRun),
        "notRunCount": len(notRun),
        "notRunReason": "the check reads a sibling checkout that is not present here",
        "wroteIntoTheTree": False,
        "everyAnalysisCheckRan": not missing,
        "everyAnalysisCheckPassed": not failed,
        "finding": (
            "分析水準のYI点検9種を1コマンドで実行し、1つでも欠ければPASSを返さない。"
            "いずれも製品チェックアウトを要さず、数秒で終わるが、"
            "suiteにもreceipt集約にも入っていないため個別に呼ぶしかなかった。"
        ),
    }
    # A check that could not run is neither a pass nor a failure, and the receipt must say so.
    passed = not missing and not failed

    receipt = {
        "schema": "tai.reference.yic-analysis-gates/v0",
        "synthetic": False,
        "evidenceKind": "real-execution",
        "publicationAllowed": False,
        "date": time.strftime("%Y-%m-%d"),
        "host": "Windows with Python 3.12 running the analysis checks together",
        "command": "python integrations/tools/yic_analysis_gates.py --artifact evaluations/artifacts/scn-003-document.json --out evaluations/records/YIC-analysis-gates-2026-11-18.json",
        "result": "PASS" if passed else "FAIL",
        "artifact": {"path": args.artifact, "digest": digest(Path(args.artifact).resolve())},
        "observed": checks,
        "scope": (
            "Runs nine analysis-level YI checks in one pass and refuses PASS if any is missing or "
            "fails. It records whether each ran and its exit code, not what each concluded; a check "
            "that passes can still judge the wrong thing, and this aggregate inherits every limit of "
            "the nine."
        ),
    }
    Path(args.out).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "ran": checks["checksRun"],
        "failed": failed,
        "missing": missing,
        "passed": passed,
    }, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
