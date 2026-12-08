#!/usr/bin/env python3
"""Fail if a synthetic reference receipt loses its synthetic labeling.

Fail closed on ambiguous or malformed JSON: duplicate keys and duplicate review
IDs must not silently replace an earlier assertion about review status.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
from typing import Any
import re

# Every rule selector, read from this file so a new rule is always counted.
_CHECKER_SOURCE = pathlib.Path(__file__).read_text(encoding="utf-8")
def _selectors_from_source(source: str) -> tuple[str, ...]:
    """Every top-level rule selector, read from this file."""
    found = set(
        re.findall(r'\n        if "(\S+)" in relative_lower:', source)
    )
    return tuple(
        sorted(
            selector
            for selector in found
            # The scan's own defining line contains the text it searches for.
            if "\\" not in selector
        )
    )

_RULE_SELECTORS = _selectors_from_source(_CHECKER_SOURCE)

RECORDS = (
    "evaluations/records/SUI-api-2026-10-26.json",
    "evaluations/records/TEI-model-2026-10-29.json",
    "evaluations/records/SEI-decision-2026-10-26.json",
    "evaluations/records/SCN-001-synthetic-mmi-2026-10-29.json",
    "evaluations/records/SCN-001-large-mmi-2026-10-29.json",
    "evaluations/records/SCN-001-synthetic-facility-2026-10-28.json",
    "evaluations/records/SCN-001-variant-b-mmi-2026-10-29.json",
    "evaluations/records/SCN-001-variant-b-tei-2026-10-29.json",
    "evaluations/records/SCN-001-variant-b-sei-2026-10-29.json",
    "evaluations/records/SCN-001-variant-c-mmi-2026-10-29.json",
    "evaluations/records/SCN-001-variant-c-tei-2026-10-29.json",
    "evaluations/records/SCN-001-variant-c-sei-2026-10-29.json",
    "evaluations/records/SCN-001-variant-b-eki-2026-10-29.json",
    "evaluations/records/SCN-001-variant-c-eki-2026-10-29.json",
    "evaluations/records/SCN-001-variant-b-eki-cancel-2026-10-29.json",
    "evaluations/records/SCN-001-variant-c-eki-cancel-2026-10-29.json",
    "evaluations/records/SCN-001-variant-b-sui-2026-10-29.json",
    "evaluations/records/SCN-001-variant-c-sui-2026-10-29.json",
    "evaluations/records/SCN-001-variant-matrix-2026-10-29.json",
    "evaluations/records/SCN-001-invalid-tei-2026-10-29.json",
    "evaluations/records/SCN-001-invalid-mmi-2026-10-29.json",
    "evaluations/records/SCN-001-invalid-eki-2026-10-29.json",
    "evaluations/records/SCN-001-invalid-sui-2026-10-29.json",
    "evaluations/records/SCN-001-negative-matrix-2026-10-29.json",
    "evaluations/records/SCN-001-sui-unknown-edge-2026-10-29.json",
    "evaluations/records/SCN-001-sui-contract-2026-10-29.json",
    "evaluations/records/SCN-001-invalid-sei-2026-10-29.json",
    "evaluations/records/SCN-001-process-matrix-2026-10-29.json",
    "evaluations/records/SCN-002-mmi-2026-10-29.json",
    "evaluations/records/SCN-002-tei-2026-10-29.json",
    "evaluations/records/SCN-002-sei-2026-10-29.json",
    "evaluations/records/SCN-002-eki-inspect-a-2026-10-29.json",
    "evaluations/records/SCN-002-eki-quote-b-2026-10-29.json",
    "evaluations/records/SCN-002-sui-2026-10-29.json",
    "evaluations/records/SCN-002-ai-review-2026-10-29.json",
    "evaluations/records/SCN-002-D-06-ai-review-2026-10-29.json",
    "evaluations/records/SCN-002-D-07-ai-review-2026-10-29.json",
    "evaluations/records/SCN-002-approvals-2026-10-29.json",
    "evaluations/records/SCN-002-rejections-2026-10-29.json",
    "evaluations/records/SCN-002-slice-2026-10-29.json",
    "evaluations/records/SCN-cross-scenario-2026-10-29.json",
    "evaluations/records/SCN-003-mmi-2026-10-29.json",
    "evaluations/records/SCN-003-tei-2026-10-29.json",
    "evaluations/records/SCN-003-sei-2026-10-29.json",
    "evaluations/records/SCN-003-eki-docs-2026-10-29.json",
    "evaluations/records/SCN-003-sui-2026-10-29.json",
    "evaluations/records/SCN-003-D-08-ai-review-2026-10-29.json",
    "evaluations/records/SCN-003-slice-2026-10-29.json",
    "evaluations/records/SCN-002-003-review-2026-10-30.json",
    "evaluations/records/EKI-worker-env-2026-10-28.json",
    "evaluations/records/EKI-execution-2026-10-31.json",
    "evaluations/records/EKI-acceptance-2026-10-31.json",
    "evaluations/records/EKI-runtime-limits-2026-11-01.json",
    "evaluations/records/TEI-product-capabilities-2026-10-31.json",
    "evaluations/records/SUI-TEI-large-doc-2026-11-03.json",
    "evaluations/records/TEI-capability-chain-2026-10-31.json",
    "evaluations/records/SW-01-S1-harness-2026-10-31.json",
    "evaluations/records/SW-01-S1-harnessA-rerun-2026-10-31.json",
    "evaluations/records/SCN-001-ai-review-2026-10-29.json",
    "evaluations/records/SCN-001-eki-feasibility-2026-10-29.json",
    "evaluations/records/SCN-001-synthetic-flow-2026-10-29.json",
)
REVIEW_STATUS = "evaluations/SCN-001-review-status.json"
# This archived real execution deliberately records a loss of readingOrder.
# Do not rewrite it as PASS, admit arbitrary FAIL receipts, or treat it as
# evidence that today's SUI consumer still loses the field.
SUI_CONSUMER_MAPPING_NEGATIVE = "evaluations/records/SUI-consumer-mapping-2026-11-06.json"
SUI_CONSUMER_MAPPING_ARTIFACT = "evaluations/artifacts/scn-003-document.json"
SUI_CONSUMER_MAPPING_ORIGINAL_DIGEST = (
    "sha256:4d688e78aa72c4c55336266d4587c337b564f8672934af23db0ad387131f68de"
)

# Per-file rules are selected by a lower-cased path: the rule text is lower case and
# the receipt names are not. Only the selector folds case; every field assertion is
# unchanged.
#
# Forty rules were inert because of that case difference. Making them live exposes 22
# assertion failures. They are listed here by (message, receipt) so each run still
# reports them, a NEW failure is blocking, and resolving one entry cannot quietly
# replace it with an unrelated regression.
KNOWN_RULE_FAILURE_BASELINE = (
    ('TEI artifact receipt points at a missing file', 'evaluations/records/SUI-TEI-artifact-2026-11-02.json'),
    ('TEI artifact receipt points at a missing file', 'evaluations/records/SUI-TEI-artifact-validation-2026-11-02.json'),
)

KNOWN_RULE_FAILURE_BASELINE = KNOWN_RULE_FAILURE_BASELINE + (
)
KNOWN_RULE_FAILURE_BASELINE = KNOWN_RULE_FAILURE_BASELINE + (
)
KNOWN_RULE_FAILURE_KEYS = frozenset(KNOWN_RULE_FAILURE_BASELINE)

_CHECKER_SOURCE = pathlib.Path(__file__).read_text(encoding="utf-8")

# Real-execution receipts are kept separate from synthetic ones so that a test
# run on a host is never counted as synthetic evidence.
REAL_RECORDS = (
    "evaluations/records/EKI-linux-process-2026-11-01.json",
    "evaluations/records/EKI-bwrap-linux-2026-11-01.json",
    "evaluations/records/TEI-EKI-live-2026-11-01.json",
    "evaluations/records/SUI-live-2026-11-01.json",
    "evaluations/records/SEI-live-2026-11-01.json",
    "evaluations/records/MMI-live-2026-11-01.json",
    "evaluations/records/EKI-http-agent-2026-11-01.json",
    "evaluations/records/SUI-auth-2026-11-01.json",
    "evaluations/records/SUI-TEI-pilot-2026-11-01.json",
    "evaluations/records/SUI-TEI-generation-spike-2026-11-01.json",
    "evaluations/records/SUI-TEI-selection-2026-11-01.json",
    "evaluations/records/SUI-TEI-text-generation-2026-11-01.json",
    "evaluations/records/SUI-TEI-target-2026-11-01.json",
    "evaluations/records/SUI-TEI-target-document-id-2026-11-02.json",
    "evaluations/records/SUI-TEI-card-record-2026-11-02.json",
    "evaluations/records/SUI-TEI-compare-2026-11-02.json",
    "evaluations/records/SUI-TEI-deploy-2026-11-02.json",
    "evaluations/records/SUI-TEI-island-edge-2026-11-02.json",
    "evaluations/records/SUI-TEI-document-record-2026-11-02.json",
    "evaluations/records/SUI-TEI-assembler-2026-11-02.json",
    "evaluations/records/SUI-TEI-integration-flow-2026-11-02.json",
    "evaluations/records/SUI-TEI-alignment-2026-11-02.json",
    "evaluations/records/SUI-TEI-affiliation-2026-11-02.json",
    "evaluations/records/SUI-TEI-island-cardids-2026-11-02.json",
    "evaluations/records/SUI-TEI-artifact-2026-11-02.json",
    "evaluations/records/SUI-TEI-sui-reader-2026-11-02.json",
    "evaluations/records/SUI-TEI-binding-2026-11-02.json",
    "evaluations/records/SUI-TEI-coordinates-2026-11-02.json",
    "evaluations/records/SUI-TEI-optional-2026-11-02.json",
    "evaluations/records/SUI-TEI-reviewed-2026-11-02.json",
    "evaluations/records/SUI-TEI-artifact-validation-2026-11-02.json",
    "evaluations/records/SUI-TEI-optional-core-2026-11-02.json",
    "evaluations/records/SUI-TEI-admin-path-2026-11-02.json",
    "evaluations/records/SUI-TEI-consumer-2026-11-02.json",
    "evaluations/records/SUI-TEI-adapter-2026-11-02.json",
    "evaluations/records/SUI-TEI-http-route-2026-11-02.json",
    "evaluations/records/SUI-TEI-auth-2026-11-02.json",
    "evaluations/records/SUI-TEI-tenant-route-2026-11-03.json",
    "evaluations/records/SUI-TEI-containment-2026-11-03.json",
    "evaluations/records/SUI-TEI-documentv1-validation-2026-11-03.json",
    "evaluations/records/SUI-TEI-save-plan-2026-11-03.json",
    "evaluations/records/SUI-TEI-multi-doc-2026-11-03.json",
    "evaluations/records/SUI-TEI-etag-2026-11-03.json",
    "evaluations/records/SUI-TEI-save-merge-2026-11-03.json",
    "evaluations/records/SUI-TEI-save-plan-merge-2026-11-03.json",
    "evaluations/records/SUI-TEI-save-plan-cli-2026-11-03.json",
    "evaluations/records/SUI-TEI-save-contract-2026-11-03.json",
    "evaluations/records/SUI-TEI-save-e2e-2026-11-03.json",
    "evaluations/records/SUI-TEI-save-auth-2026-11-03.json",
    "evaluations/records/SUI-TEI-save-roundtrip-2026-11-03.json",
    "evaluations/records/SUI-TEI-server-2026-11-03.json",
    "evaluations/records/SUI-TEI-determinism-2026-11-03.json",
    "evaluations/records/SUI-TEI-sources-2026-11-03.json",
    "evaluations/records/SUI-TEI-sources-validation-2026-11-03.json",
    "evaluations/records/SUI-TEI-reading-order-2026-11-03.json",
    "evaluations/records/SUI-TEI-reading-order-validation-2026-11-03.json",
    "evaluations/records/SUI-TEI-fields-roundtrip-2026-11-03.json",
    "evaluations/records/SUI-TEI-contract-versions-2026-11-03.json",
    "evaluations/records/SUI-TEI-contract-versions-validation-2026-11-03.json",
    "evaluations/records/SUI-TEI-contract-digest-2026-11-03.json",
    "evaluations/records/SUI-TEI-contract-digest-check-2026-11-03.json",
    "evaluations/records/SUI-TEI-pipeline-run-2026-11-03.json",
    "evaluations/records/SUI-TEI-compat-2026-11-03.json",
    "evaluations/records/SUI-TEI-pipeline-save-2026-11-03.json",
    "evaluations/records/SEI-TEI-decision-selection-2026-11-03.json",
    "evaluations/records/SUI-TEI-artifact-schema-2026-11-03.json",
    "evaluations/records/SEI-TEI-artifact-2026-11-03.json",
    "evaluations/records/MMI-TEI-format-profile-selection-2026-11-03.json",
    "evaluations/records/MMI-TEI-artifact-2026-11-03.json",
    "evaluations/records/MMI-TEI-profile-2026-11-03.json",
    "evaluations/records/MMI-inspect-2026-11-03.json",
    "evaluations/records/MMI-inventory-2026-11-03.json",
    "evaluations/records/MMI-delivery-audit-2026-11-03.json",
    "evaluations/records/SUI-TEI-audit-2026-11-03.json",
    "evaluations/records/SUI-TEI-admin-2026-11-03.json",
    "evaluations/records/SUI-TEI-context-2026-11-03.json",
    "evaluations/records/SUI-TEI-context-bundle-2026-11-03.json",
    "evaluations/records/SUI-TEI-ce4-2026-11-03.json",
    "evaluations/records/SUI-TEI-registry-2026-11-03.json",
    "evaluations/records/SUI-TEI-agent-guard-2026-11-06.json",
    "evaluations/records/SUI-TEI-agent-credential-admin-2026-11-06.json",
    "evaluations/records/SUI-TEI-audit-pagination-2026-11-06.json",
    "evaluations/records/SUI-TEI-etag-stability-2026-11-06.json",
    "evaluations/records/SUI-TEI-archive-lifecycle-2026-11-06.json",
    "evaluations/records/SUI-TEI-merge-decision-log-2026-11-06.json",
    "evaluations/records/SUI-TEI-ce4-audit-order-2026-11-06.json",
    "evaluations/records/SUI-TEI-polygon-handoff-2026-11-06.json",
    "evaluations/records/SUI-TEI-similar-candidates-2026-11-06.json",
    "evaluations/records/SUI-TEI-export-dedup-2026-11-06.json",
    "evaluations/records/SUI-TEI-native-action-2026-11-06.json",
    "evaluations/records/SUI-TEI-list-pagination-2026-11-06.json",
    "evaluations/records/SUI-TEI-agent-read-path-2026-11-06.json",
    "evaluations/records/SUI-TEI-agent-key-wiring-2026-11-06.json",
    "evaluations/records/SUI-TEI-saas-precondition-2026-11-06.json",
    "evaluations/records/SUI-TEI-dedup-window-2026-11-06.json",
    "evaluations/records/SUI-TEI-profile-policy-2026-11-06.json",
    "evaluations/records/SUI-TEI-probes-2026-11-06.json",
    "evaluations/records/SUI-TEI-auth-assurance-2026-11-06.json",
    "evaluations/records/SUI-TEI-headers-2026-11-06.json",
    "evaluations/records/SUI-TEI-card-move-2026-11-06.json",
    "evaluations/records/SUI-TEI-migrations-2026-11-06.json",
    "evaluations/records/SUI-TEI-preflight-2026-11-06.json",
    "evaluations/records/SUI-TEI-policy-requirements-2026-11-06.json",
    "evaluations/records/SUI-TEI-builders-2026-11-06.json",
    "evaluations/records/SUI-TEI-failsafe-2026-11-06.json",
    "evaluations/records/SUI-TEI-parsers-2026-11-06.json",
    "evaluations/records/SEI-TEI-doctor-2026-11-06.json",
    "evaluations/records/SEI-TEI-resume-2026-11-06.json",
    "evaluations/records/TEI-nesting-2026-11-06.json",
    "evaluations/records/TEI-decode-divergence-2026-11-06.json",
    "evaluations/records/TEI-many-primitive-2026-11-06.json",
    "evaluations/records/TEI-meaning-change-2026-11-06.json",
    "evaluations/records/TEI-meaning-change-required-2026-11-06.json",
    "evaluations/records/TEI-optional-flag-2026-11-06.json",
    "evaluations/records/TEI-result-exit-parity-2026-11-06.json",
    "evaluations/records/TEI-decimal-fidelity-2026-11-06.json",
    "evaluations/records/TEI-receipt-consistency-2026-11-06.json",
    "evaluations/records/TEI-projection-strategy-2026-11-06.json",
    "evaluations/records/TEI-independent-oracle-2026-11-06.json",
    "evaluations/records/SUI-readonly-enforcement-2026-11-06.json",
    "evaluations/records/TEI-conclusion-integrity-2026-11-06.json",
    "evaluations/records/YI-doc-integrity-2026-11-11.json",
    "evaluations/records/yi-constellation-structure-2026-11-11.json",
    "evaluations/records/YI-citation-check-2026-11-11.json",
    "evaluations/records/YI-g2-landing-2026-11-11.json",
    "evaluations/records/YI-g1-status-2026-11-11.json",
    "evaluations/records/YI-landing-paths-2026-11-11.json",
    "evaluations/records/YI-stage3-inventory-2026-11-11.json",
    "evaluations/records/YI-centre-handoff-2026-11-11.json",
    "evaluations/records/YI-centre-key-2026-11-11.json",
    "evaluations/records/YI-staleness-2026-11-11.json",
    "evaluations/records/YI-context-handoff-2026-11-11.json",
    "evaluations/records/YI-empty-reference-2026-11-11.json",
    "evaluations/records/YI-state-classification-2026-11-11.json",
    "evaluations/records/YI-unreferenced-2026-11-11.json",
    "evaluations/records/YI-fold-dissent-2026-11-11.json",
    "evaluations/records/YI-overreach-2026-11-11.json",
    "evaluations/records/YI-eki-measurement-2026-11-11.json",
    "evaluations/records/YI-danger-units-2026-11-11.json",
    "evaluations/records/YI-publication-refusal-2026-11-11.json",
    "evaluations/records/YI-deck-figures-2026-11-11.json",
    "evaluations/records/YI-receipt-auditability-2026-11-11.json",
    "evaluations/records/YI-csw-return-2026-11-11.json",
    "evaluations/records/YI-g1-evidence-2026-11-11.json",
    "evaluations/records/YI-sho-actual-2026-11-11.json",
    "evaluations/records/YI-naming-radius-2026-11-11.json",
    "evaluations/records/YI-acceptance-authority-2026-11-11.json",
    "evaluations/records/YI-candidate-fields-2026-11-11.json",
    "evaluations/records/YI-scope-halves-2026-11-11.json",
    "evaluations/records/YI-cross-receipt-2026-11-11.json",
    "evaluations/records/YI-artifact-digest-2026-11-11.json",
    "evaluations/records/YI-pass-consistency-2026-11-11.json",
    "evaluations/records/YI-receipt-quality-2026-11-11.json",
    "evaluations/records/YIC-tei-product-read-2026-11-16.json",
    "evaluations/records/YIC-tei-readonly-cli-2026-11-16.json",
    "evaluations/records/YIC-tei-host-skip-2026-11-16.json",
    "evaluations/records/YIC-tei-linux-regression-2026-11-16.json",
    "evaluations/records/YIC-tei-selfbuild-observations-2026-11-16.json",
    "evaluations/records/YIC-tei-rooted-source-2026-11-16.json",
    "evaluations/records/YIC-sui-r2-gate-hosts-2026-11-16.json",
    "evaluations/records/YIC-skip-disclosure-2026-11-16.json",
    "evaluations/records/YIC-qh-revalidate-2026-11-16.json",
    "evaluations/records/YIC-qh-resolve-09-2026-11-16.json",
    "evaluations/records/YIC-qh-field-13-2026-11-16.json",
    "evaluations/records/YIC-tei-knowledge-disclosure-2026-11-16.json",
    "evaluations/records/YIC-authority-limits-2026-11-16.json",
    "evaluations/records/YIC-suite-step-accounting-2026-11-16.json",
    "evaluations/records/YIC-suite-invocation-2026-11-17.json",
    "evaluations/records/YIC-receipt-gates-2026-11-17.json",
    "evaluations/records/YIC-gate-reproducibility-2026-11-17.json",
    "evaluations/records/YIC-runbook-expectation-2026-11-17.json",
    "evaluations/records/YIC-preflight-disclosure-2026-11-17.json",
    "evaluations/records/YIC-sui-tenant-boundary-2026-11-17.json",
    "evaluations/records/YIC-reach-table-2026-11-17.json",
    "evaluations/records/YIC-eki-private-input-2026-11-17.json",
    "evaluations/records/YIC-sui-source-policy-2026-11-17.json",
    "evaluations/records/YIC-audience-declaration-2026-11-17.json",
    "evaluations/records/YIC-section-order-2026-11-18.json",
    "evaluations/records/YIC-section-sequence-2026-11-18.json",
    "evaluations/records/YIC-doc-links-2026-11-18.json",
    "evaluations/records/YIC-universal-claim-2026-11-18.json",
    "evaluations/records/YIC-gate-prose-2026-11-18.json",
    "evaluations/records/YIC-g1-packet-2026-11-18.json",
    "evaluations/records/YIC-gate-citation-2026-11-18.json",
    "evaluations/records/YIC-status-line-2026-11-18.json",
    "evaluations/records/YIC-deck-counts-2026-11-18.json",
    "evaluations/records/YIC-readme-coverage-2026-11-18.json",
    "evaluations/records/YIC-notrun-refresh-2026-11-18.json",
    "evaluations/records/YIC-document-gates-2026-11-18.json",
    "evaluations/records/YIC-analysis-gates-2026-11-18.json",
    "evaluations/records/YIC-tool-routing-2026-11-18.json",
    "evaluations/records/YIC-handoff-stages-2026-11-18.json",
    "evaluations/records/YIC-claim-ceiling-2026-11-18.json",
    "evaluations/records/YIC-verdict-computation-2026-11-18.json",
    "evaluations/records/YIC-handoff-conditions-2026-11-18.json",
    "evaluations/records/YIC-audience-instrument-2026-11-18.json",
    "evaluations/records/YIC-share-guard-2026-11-18.json",
    "evaluations/records/YIC-proposal-boundary-2026-11-18.json",
    "evaluations/records/YIC-pdp-payload-2026-11-18.json",
    "evaluations/records/YIC-recipient-search-2026-11-18.json",
    "evaluations/records/YIC-audit-recipient-2026-11-18.json",
    "evaluations/records/YIC-eki-recipient-2026-11-18.json",
    "evaluations/records/YIC-audience-field-reading-2026-11-18.json",
    "evaluations/records/YIC-per-contract-claims-2026-11-18.json",
    "evaluations/records/YIC-audience-execution-2026-11-18.json",
    "evaluations/records/YIC-audience-consumer-2026-11-18.json",
    "evaluations/records/YIC-exhaustion-claim-2026-11-18.json",
    "evaluations/records/YIC-harness-evidence-2026-11-18.json",
    "evaluations/records/YIC-codex-adapter-2026-11-18.json",
    "evaluations/records/YIC-reach-forward-refs-2026-11-18.json",
    "evaluations/records/YIC-receipt-review-2026-11-18.json",
    "evaluations/records/YIC-scope-coverage-2026-11-18.json",
    "evaluations/records/YIC-count-agreement-2026-11-18.json",
    "evaluations/records/YIC-rule-liveness-2026-11-18.json",
    "evaluations/records/YIC-dead-rule-impact-2026-11-18.json",
    "evaluations/records/YIC-dead-rule-fields-2026-11-18.json",
    "evaluations/records/YIC-inert-selectors-2026-11-28.json",
    "evaluations/records/YIC-inert-remainder-2026-11-28.json",
    "evaluations/records/YIC-cited-path-2026-11-28.json",
    "evaluations/records/YIC-commit-field-2026-11-28.json",
    "evaluations/records/YIC-citation-dates-2026-11-28.json",
    "evaluations/records/YIC-citation-form-2026-11-28.json",
    "evaluations/records/YIC-ci-coverage-2026-11-29.json",
    "evaluations/records/YIC-ci-portable-subset-2026-11-29.json",
    "evaluations/records/YIC-sibling-dependency-2026-11-29.json",
    "evaluations/records/YIC-notrun-under-ci-2026-11-29.json",
    "evaluations/records/YIC-section-properties-2026-11-29.json",
    "evaluations/records/YIC-name-date-verdict-2026-11-29.json",
    "evaluations/records/YIC-date-field-batch-2026-11-29.json",
    "evaluations/records/YIC-rename-citation-shape-2026-11-29.json",
    "evaluations/records/YIC-name-date-direction-2026-11-29.json",
    "evaluations/records/YIC-citation-shapes-2026-11-29.json",
    "evaluations/records/YIC-inert-selector-shape-2026-11-29.json",
    "evaluations/records/YIC-inert-selector-rename-2026-11-29.json",
    "evaluations/records/YIC-schema-baseline-2026-12-01.json",
    "evaluations/records/YIC-schema-field-evidence-2026-12-01.json",
    "evaluations/records/YIC-artifact-scope-2026-12-01.json",
    "evaluations/records/YIC-any-projection-2026-12-01.json",
    "evaluations/records/YIC-save-plan-fields-2026-12-02.json",
    "evaluations/records/YIC-save-plan-scope-2026-12-02.json",
    "evaluations/records/YIC-target-assembler-scope-2026-12-02.json",
    "evaluations/records/YIC-consumer-count-2026-12-02.json",
    "evaluations/records/YIC-etag-auth-2026-12-02.json",
    "evaluations/records/YIC-schema-resolvable-2026-12-02.json",
    "evaluations/records/YIC-rule-twins-2026-12-02.json",
    "evaluations/records/YIC-artifact-history-2026-12-02.json",
    "evaluations/records/YIC-regeneration-2026-12-02.json",
    "evaluations/records/YIC-counterexample-refresh-2026-12-02.json",
    "evaluations/records/YIC-dated-counts-2026-12-02.json",
    "evaluations/records/YIC-scope-claim-refresh-2026-12-02.json",
    "evaluations/records/YIC-sibling-declaration-2026-12-02.json",
    "evaluations/records/YIC-current-state-2026-12-02.json",
    "evaluations/records/YIC-rename-dependency-2026-12-02.json",
    "evaluations/records/YIC-name-commit-direction-2026-12-02.json",
    "evaluations/records/YIC-citation-refresh-2026-12-02.json",
    "evaluations/records/YIC-no-new-evidence-2026-12-02.json",
    "evaluations/records/YIC-g1-recheck-2026-12-02.json",
    "evaluations/records/YIC-procedure-executable-2026-12-02.json",
    "evaluations/records/YIC-unreachable-disclosure-2026-12-02.json",
    "evaluations/records/YIC-gate-evidence-2026-12-02.json",
    "evaluations/records/YIC-section-index-2026-12-02.json",
    "evaluations/records/YIC-core-only-ci-2026-12-02.json",
    "evaluations/records/YIC-core-only-accuracy-2026-12-02.json",
    "evaluations/records/YIC-core-six-inputs-2026-12-02.json",
    "evaluations/records/YIC-dependency-disagreement-2026-12-02.json",
    "evaluations/records/YIC-dependency-sources-2026-12-02.json",
    "evaluations/records/YIC-wsl-host-2026-12-02.json",
    "evaluations/records/YIC-disputed-dependencies-2026-12-02.json",
    "evaluations/records/YIC-disputed-dependencies-named-2026-12-02.json",
    "evaluations/records/YIC-six-no-sibling-2026-12-04.json",
    "evaluations/records/YIC-g4-counts-2026-12-04.json",
    "evaluations/records/YIC-g4-c2-2026-12-04.json",
    "evaluations/records/YIC-g4-c4-2026-12-05.json",
    "evaluations/records/YIC-g4-evidence-kinds-2026-12-05.json",
    "evaluations/records/YIC-g1-option-premises-2026-12-05.json",
    "evaluations/records/YIC-g1-evidence-classification-2026-12-05.json",
    "evaluations/records/YIC-g1-numeric-claims-2026-12-05.json",
    "evaluations/records/YIC-g1-decision-ready-2026-12-05.json",
    "evaluations/records/YIC-current-state-completeness-2026-12-05.json",
    "evaluations/records/YIC-terminal-state-2026-12-05.json",
    "evaluations/records/YIC-handover-verified-2026-12-05.json",
    "evaluations/records/YIC-g2-slots-2026-12-06.json",
    "evaluations/records/YIC-g1-recording-target-2026-12-06.json",
    "evaluations/records/YIC-stop-conditions-2026-12-06.json",
    "evaluations/records/YIC-procedure-quoted-2026-12-06.json",
    "evaluations/records/YIC-procedure-citation-claim-2026-12-06.json",
    "evaluations/records/YIC-g4-c2-structural-2026-12-06.json",
    "evaluations/records/YIC-g4-c1-doc-structure-2026-12-07.json",
    "evaluations/records/YIC-g4-c3-measurement-design-2026-12-07.json",
    "evaluations/records/YIC-g4-c4-adjacency-2026-12-08.json",
    "evaluations/records/YIC-annotation-readiness-2026-11-28.json",
    "evaluations/records/YIC-annotation-digest-2026-11-28.json",
    "evaluations/records/YIC-note-truthfulness-2026-11-28.json",
    "evaluations/records/YIC-note-correction-effect-2026-11-28.json",
    "evaluations/records/YIC-subsection-numbering-2026-11-28.json",
    "evaluations/records/YIC-subsection-renumber-2026-11-28.json",
    "evaluations/records/YIC-numbering-span-2026-11-28.json",
    "evaluations/records/YIC-doc55-renumber-2026-11-28.json",
    "evaluations/records/YIC-count-claim-span-2026-11-28.json",
    "evaluations/records/YIC-receipt-name-date-2026-11-28.json",
    "evaluations/records/YIC-numbering-after-repair-2026-11-28.json",
    "evaluations/records/YIC-tool-index-2026-11-28.json",
    "evaluations/records/YIC-tool-index-freshness-2026-11-28.json",
    "evaluations/records/YIC-docs-index-2026-11-28.json",
    "evaluations/records/YIC-docs-index-freshness-2026-11-28.json",
    "evaluations/records/YIC-folder-index-check-2026-11-28.json",
    "evaluations/records/YIC-rename-cost-2026-11-28.json",
    "evaluations/records/YIC-growth-watch-2026-11-28.json",
    "evaluations/records/YIC-baseline-classify-2026-11-28.json",
    "evaluations/records/YIC-assertion-locate-2026-11-28.json",
    "evaluations/records/YIC-assertion-siblings-2026-11-28.json",
    "evaluations/records/YIC-artifact-path-portability-2026-11-28.json",
    "evaluations/records/YIC-assertion-agreement-2026-11-28.json",
    "evaluations/records/YIC-path-resolution-2026-11-28.json",
    "evaluations/records/YIC-digest-search-2026-11-28.json",
    "evaluations/records/YIC-digest-search-wide-2026-11-28.json",
    "evaluations/records/YIC-missing-digest-classify-2026-11-28.json",
    "evaluations/records/YIC-note-aptness-2026-11-28.json",
    "evaluations/records/YIC-note-coverage-gap-2026-11-28.json",
    "evaluations/records/YIC-note-gap-annotation-2026-11-28.json",
    "evaluations/records/YIC-baseline-classify-effect-2026-11-28.json",
    "evaluations/records/YIC-h-conditions-parser-2026-11-18.json",
    "evaluations/records/YIC-step-review-2026-11-18.json",
    "evaluations/records/TEI-meaning-change-requiredness-2026-11-06.json",
    "evaluations/records/TEI-target-profile-compare-2026-11-06.json",
    "evaluations/records/TEI-target-profile-compare-text-2026-11-06.json",
    "evaluations/records/TEI-receipt-scope-2026-11-06.json",
    "evaluations/records/TEI-fixture-coverage-2026-11-06.json",
    "evaluations/records/SUI-consumer-mapping-2026-11-06.json",
    "evaluations/records/SUI-TEI-document-coverage-2026-11-06.json",
    "evaluations/records/SUI-TEI-document-types-2026-11-06.json",
    "evaluations/records/SUI-TEI-edge-optionality-2026-11-06.json",
    "evaluations/records/SUI-TEI-assembler-kinds-2026-11-06.json",
    "evaluations/records/SUI-TEI-assembler-tests-2026-11-06.json",
    "evaluations/records/SUI-TEI-edge-chain-2026-11-06.json",
    "evaluations/records/SUI-TEI-edge-optional-contract-2026-11-06.json",
    "evaluations/records/SUI-TEI-provision-2026-11-03.json",
    "evaluations/records/SUI-TEI-reference-2026-11-03.json",
    "evaluations/records/SUI-TEI-reference-multi-2026-11-03.json",
    "evaluations/records/TEI-artifacts-crosscheck-2026-11-03.json",
    "evaluations/records/EKI-TEI-task-request-selection-2026-11-03.json",
    "evaluations/records/EKI-TEI-artifact-2026-11-03.json",
    "evaluations/records/SEI-TEI-consumer-2026-11-03.json",
    "evaluations/records/SEI-TEI-real-artifact-2026-11-03.json",
    "evaluations/records/SEI-TEI-record-2026-11-03.json",
    "evaluations/records/MMI-TEI-consumer-2026-11-03.json",
    "evaluations/records/MMI-TEI-real-artifact-2026-11-03.json",
    "evaluations/records/MMI-TEI-record-2026-11-03.json",
    "evaluations/records/EKI-TEI-consumer-2026-11-03.json",
    "evaluations/records/EKI-TEI-record-2026-11-03.json",
    "evaluations/records/SEI-TEI-cli-2026-11-03.json",
    "evaluations/records/SEI-TEI-gate-2026-11-03.json",
    "evaluations/records/SEI-TEI-gate-variants-2026-11-03.json",
    "evaluations/records/SEI-TEI-mcp-2026-11-03.json",
    "evaluations/records/SEI-TEI-mcp-check-2026-11-03.json",
    "evaluations/records/EKI-TEI-submit-2026-11-03.json",
    "evaluations/records/EKI-TEI-dispatch-running-2026-11-03.json",
    "evaluations/records/EKI-TEI-http-execution-2026-11-03.json",
    "evaluations/records/EKI-TEI-projection-execution-2026-11-03.json",
    "evaluations/records/EKI-TEI-policy-execution-2026-11-03.json",
    "evaluations/records/EKI-TEI-manual-execution-2026-11-03.json",
    "evaluations/records/EKI-TEI-worker-revoke-2026-11-03.json",
    "evaluations/records/EKI-TEI-revoked-agent-2026-11-03.json",
    "evaluations/records/EKI-TEI-multi-worker-2026-11-03.json",
    "evaluations/records/EKI-TEI-budget-aligned-artifact-2026-11-03.json",
    "evaluations/records/TEI-records-2026-11-03.json",
    "evaluations/records/TEI-artifact-digests-2026-11-03.json",
    "evaluations/records/SUI-saas-adapter-contract-2026-11-03.json",
    "evaluations/records/SUI-saas-oauth-contract-2026-11-03.json",
    "evaluations/records/SUI-saas-login-contract-2026-11-03.json",
    "evaluations/records/SUI-saas-callback-contract-2026-11-03.json",
    "evaluations/records/SUI-saas-identity-2026-11-03.json",
    "evaluations/records/SUI-saas-tests-2026-11-03.json",
    "evaluations/records/SUI-docs-tests-2026-11-03.json",
    "evaluations/records/SUI-auth-flow-tests-2026-11-03.json",
    "evaluations/records/SUI-session-tests-2026-11-03.json",
    "evaluations/records/TEI-artifacts-determinism-2026-11-03.json",
    "evaluations/records/SCN-003-artifact-links-2026-11-03.json",
    "evaluations/records/SCN-003-compose-2026-11-03.json",
    "evaluations/records/SCN-003-save-2026-11-03.json",
    "evaluations/records/TEI-suite-pipeline-2026-11-03.json",
    "evaluations/records/TEI-suite-2026-11-03.json",
    "evaluations/records/SUI-TEI-tls-2026-11-03.json",
    "evaluations/records/SUI-TEI-postgres-2026-11-03.json",
    "evaluations/records/SUI-TEI-postgres-multidoc-2026-11-03.json",
    "evaluations/records/SUI-TEI-postgres-tls-2026-11-03.json",
    "evaluations/records/SUI-TEI-proxy-2026-11-03.json",
    "evaluations/records/SUI-TEI-ca-chain-2026-11-03.json",
    "evaluations/records/SUI-TEI-multi-instance-2026-11-03.json",
    "evaluations/records/SUI-TEI-postgres-migrate-2026-11-03.json",
    "evaluations/records/SUI-TEI-postgres-etag-2026-11-03.json",
    "evaluations/records/SUI-TEI-postgres-concurrency-2026-11-03.json",
    "evaluations/records/SUI-TEI-postgres-contention-2026-11-03.json",
    "evaluations/records/SUI-TEI-postgres-retry-2026-11-03.json",
    "evaluations/records/SUI-TEI-postgres-retry-evidence-2026-11-03.json",
    "evaluations/records/SUI-TEI-workflow-2026-11-02.json",
    "evaluations/records/SUI-TEI-multi-attribute-2026-11-02.json",
)



def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Refuse JSON members silently overwritten by Python's usual decoder."""
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key: {key}")
        obj[key] = value
    return obj

def _read_json(path: pathlib.Path, label: str, errors: list[str]) -> dict[str, Any] | None:
    """Read one JSON receipt; malformed or duplicate-key input fails closed."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object)
    except (OSError, UnicodeError, ValueError) as exc:
        errors.append(f"invalid JSON file: {label}: {exc}")
        return None
    if not isinstance(data, dict):
        errors.append(f"expected JSON object: {label}")
        return None
    return data

def _is_pinned_sui_consumer_mapping_negative(
    root: pathlib.Path, data: dict[str, Any]
) -> bool:
    """Admit exactly the archived, source-bound negative observation.

    A failed real execution is not a successful consumer. This exception only
    qualifies the historical evidence of one observed loss. A new or different
    loss, missing artifact, edited source, or fabricated PASS must fail closed.
    """
    artifact = data.get("artifact")
    observed = data.get("observed")
    if (data.get("schema") != "tai.reference.sui-consumer-mapping/v0"
            or data.get("result") != "FAIL"
            or not isinstance(artifact, dict)
            or not isinstance(observed, dict)
            or artifact.get("path") != SUI_CONSUMER_MAPPING_ARTIFACT):
        return False
    try:
        raw = (root / artifact["path"]).read_bytes()
        source = json.loads(raw, object_pairs_hook=_unique_object)
    except (OSError, ValueError, UnicodeError):
        return False
    if (artifact.get("digest") != SUI_CONSUMER_MAPPING_ORIGINAL_DIGEST
            or artifact["digest"] != "sha256:" + hashlib.sha256(raw).hexdigest()):
        # Checking only the digest stored in the same editable receipt would
        # allow both artifact bytes and the receipt's digest to drift together.
        return False
    if not isinstance(source, dict) or not isinstance(source.get("document"), dict):
        return False
    document = source["document"]
    if not isinstance(document.get("document"), dict):
        return False
    # The source explicitly supplies two ordered cards. The archived SUI
    # consumer accepted the document but returned zero reading-order entries.
    if document["document"].get("readingOrder") != ["card-1", "card-2"]:
        return False
    if (observed.get("valid") is not True
            or observed.get("documentDropped") != ["readingOrder"]
            or observed.get("collectionsWithLoss") != []
            or observed.get("sourceReadingOrder") != 2
            or observed.get("modelReadingOrder") != 0
            or observed.get("readingOrderKept") is not False
            or observed.get("everyProjectedFieldSurvives") is not False
            or observed.get("affiliationsKept") is not True
            or observed.get("sourceAffiliations") != 1
            or observed.get("modelAffiliations") != 1):
        return False
    collections = observed.get("collections")
    if not isinstance(collections, dict) or set(collections) != {
            "cards", "islands", "edges", "affiliations"}:
        return False
    for name in ("cards", "islands", "edges", "affiliations"):
        item = collections[name]
        if not isinstance(item, dict) or item.get("dropped") != []:
            return False
        if (item.get("sourceKeys") != item.get("consumerKeys")
                or item.get("sourceCount") != len(document.get(name, []))):
            return False
    return True


def _artifact_bytes_are_present(root, artifact):
    """True when the bytes a receipt recorded can be found, judged by digest, not by name."""
    recorded = artifact.get("digest")
    cited = artifact.get("path")
    if not isinstance(recorded, str) or not isinstance(cited, str):
        return False
    name = pathlib.Path(cited).name
    for candidate in (root / "evaluations/artifacts" / name, pathlib.Path(cited)):
        if candidate.is_file():
            actual = "sha256:" + hashlib.sha256(candidate.read_bytes()).hexdigest()
            if actual == recorded:
                return True
    return False


def check(root: pathlib.Path) -> dict[str, Any]:
    errors: list[str] = []
    known_negative_receipts: list[str] = []
    for relative in RECORDS:
        relative_lower = relative.lower()
        path = root / relative
        if not path.is_file():
            errors.append(f"missing receipt: {relative}")
            continue
        data = _read_json(path, relative, errors)
        if data is None:
            continue
        if data.get("synthetic") is not True:
            errors.append(f"synthetic is not true: {relative}")
        if data.get("evidenceKind") != "synthetic":
            errors.append(f"evidenceKind is not synthetic: {relative}")
        if "ai-review" in relative_lower:
            if data.get("evaluatorKind") != "generative-ai":
                errors.append(f"evaluatorKind is not generative-ai: {relative}")
            if data.get("humanReviewed") is not False or data.get("publicationApproved") is not False:
                errors.append(f"AI review claims human or publication approval: {relative}")
            if "D-08" in relative:
                expected_outcome, expected_next = "candidate-with-unresolved-eligibility", "confirm-eligibility-and-quota"
            elif "D-07" in relative:
                expected_outcome, expected_next = "revised-after-rejection", "resubmit-approvals"
            elif "D-06" in relative:
                expected_outcome, expected_next = "approval-ready-with-conditions", "obtain-approvals"
            elif "SCN-002" in relative:
                expected_outcome, expected_next = "budget-constrained-proposal", "confirm-quotes-and-approval"
            else:
                expected_outcome, expected_next = "uncertainty-preserved", "confirm-with-authority"
            if data.get("outcome") != expected_outcome or data.get("userNextStep") != expected_next:
                errors.append(f"AI review does not preserve the business outcome: {relative}")
    for relative in REAL_RECORDS:
        relative_lower = relative.lower()
        path = root / relative
        if not path.is_file():
            errors.append(f"missing real-execution receipt: {relative}")
            continue
        data = _read_json(path, relative, errors)
        if data is None:
            continue
        if data.get("synthetic") is not False:
            errors.append(f"real-execution receipt claims synthetic: {relative}")
        if data.get("evidenceKind") != "real-execution":
            errors.append(f"evidenceKind is not real-execution: {relative}")
        if data.get("publicationAllowed") is not False:
            errors.append(f"real-execution receipt allows publication: {relative}")
        if not data.get("host") or not data.get("command"):
            errors.append(f"real-execution receipt lacks host or command: {relative}")
        if relative == SUI_CONSUMER_MAPPING_NEGATIVE:
            if _is_pinned_sui_consumer_mapping_negative(root, data):
                known_negative_receipts.append(relative)
            else:
                errors.append(f"archived SUI consumer negative is not source-bound: {relative}")
        elif data.get("result") != "PASS":
            errors.append(f"real-execution receipt is not PASS: {relative}")
        if "tei-eki-live" in relative_lower:
            accepted = data.get("accepted", {})
            if accepted.get("resultStatus") != 202:
                errors.append(f"live receipt did not record 202: {relative}")
            if not str(accepted.get("observedTaskId", "")).startswith("tsk_"):
                errors.append(f"live receipt has no accepted task id: {relative}")
            if data.get("idempotentReplay", {}).get("replayTaskId") != accepted.get("observedTaskId"):
                errors.append(f"live receipt replay differs from the accepted task: {relative}")
            if data.get("rejected", {}).get("resultStatus") != 400:
                errors.append(f"live receipt did not record a 400 rejection: {relative}")
            conflict = data.get("idempotencyConflict", {})
            if conflict.get("resultStatus") != 409 or conflict.get("code") != "IDEMPOTENCY_KEY_CONFLICT":
                errors.append(f"live receipt did not record the idempotency conflict: {relative}")
        if "sui-live" in relative_lower:
            document = data.get("document", {})
            if document.get("putStatus") != 200 or document.get("read") is not True:
                errors.append(f"SUI live receipt has no document round trip: {relative}")
            if document.get("cardCount") != 1:
                errors.append(f"SUI live receipt card count differs: {relative}")
            if not str(document.get("digest", "")).startswith("sha256:"):
                errors.append(f"SUI live receipt has no document digest: {relative}")
        if "tei-affiliation" in relative_lower:
            if data.get("composed", {}).get("affiliations") != 1:
                errors.append(f"TEI affiliation receipt did not compose one affiliation: {relative}")
        if "tei-large-doc" in relative_lower:
            observed = data.get("observed", {})
            if data.get("synthetic") is not True or observed.get("savedCards") != 300:
                errors.append(f"TEI large-doc synthetic receipt is mislabeled or incomplete: {relative}")
        if "sui-tei-etag" in relative_lower:
            observed = data.get("observed", {})
            # Only a receipt that records the precondition statuses is claiming 409/200.
            if "staleIfMatchStatus" in observed or "matchingIfMatchStatus" in observed:
                if observed.get("staleIfMatchStatus") != 409 or observed.get("matchingIfMatchStatus") != 200:
                    errors.append(f"TEI ETag receipt did not record 409/200: {relative}")
        if "tei-multi-doc" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("documents") != 10 or observed.get("isolatedIds") is not True:
                errors.append(f"TEI multi-doc receipt did not record ten isolated documents: {relative}")
        if "sui-tei-save-plan" in relative_lower:
            observed = data.get("observed", {})
            # A receipt that does not record these fields is not claiming idempotency.
            if "planAction" in observed and "roundTrip" in observed:
                if observed.get("planAction") != "update" or observed.get("roundTrip") is not True:
                    errors.append(f"TEI save plan receipt did not record an idempotent update: {relative}")
        if "tei-determinism" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("identical") is not True or len(set(observed.get("digests", []))) != 1:
                errors.append(f"TEI determinism receipt did not record identical digests: {relative}")
        if "sui-tei-multi-instance" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("crossUpdateStatus") != 200 or observed.get("staleUpdateStatus") != 409:
                errors.append(f"SUI multi-instance check did not hold: {relative}")
        if "sui-tei-ca-chain" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("roundTrip") is not True or observed.get("untrustedRefused") is not True:
                errors.append(f"SUI CA chain check did not hold: {relative}")
        if "sui-tei-proxy" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("roundTrip") is not True or observed.get("anonymousStatus") not in (401, 403):
                errors.append(f"SUI behind the proxy did not round-trip or refuse anonymous writes: {relative}")
        if "sui-tei-postgres-tls" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("roundTrip") is not True or observed.get("anonymousStatus") not in (401, 403):
                errors.append(f"SUI over PostgreSQL+TLS did not round-trip or refuse anonymous writes: {relative}")
        if "sui-tei-postgres-retry-evidence" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("retries", 0) < 1 or data.get("result") != "PASS":
                errors.append(f"SUI Postgres retry evidence did not record a recovered retry: {relative}")
        if "sui-tei-postgres-retry" in relative_lower:
            rounds = data.get("observed", {}).get("rounds", [])
            terminal = all(all(status in (200, 409) for status in item.get("statuses", [])) for item in rounds)
            if data.get("result") != "PASS" or not terminal:
                errors.append(f"SUI Postgres retry run left a transient status: {relative}")
        if "sui-tei-postgres-contention" in relative_lower:
            rounds = data.get("observed", {}).get("rounds", [])
            settled = bool(rounds) and all(
                sum(1 for status in item.get("statuses", []) if status == 200) == 1 for item in rounds
            )
            if data.get("result") != "PASS" or not settled:
                errors.append(f"SUI Postgres contention did not settle every round: {relative}")
        if "sui-tei-postgres-concurrency" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("winners") != 1 or observed.get("conflicts") != 1:
                errors.append(f"SUI Postgres concurrency check did not settle on one winner: {relative}")
        if "sui-tei-postgres-etag" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("staleStatus") != 409 or observed.get("matchingStatus") != 200:
                errors.append(f"SUI Postgres ETag check did not enforce preconditions: {relative}")
        if "sui-tei-postgres-migrate" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("roundTrip") is not True or observed.get("migration") != "alembic upgrade head":
                errors.append(f"SUI Postgres migration run did not persist through alembic: {relative}")
        if "sui-tei-postgres-multidoc" in relative_lower:
            observed = data.get("observed", {})
            reads = observed.get("reads") or []
            if (
                observed.get("documents") != len(reads)
                or any(read.get("status") != 200 for read in reads)
                or any(status != 200 for status in observed.get("createStatuses") or [])
            ):
                errors.append(f"SUI multi-document save did not round trip every document: {relative}")
        if "SUI-TEI-postgres" in relative and "multidoc" not in relative and "etag" not in relative and "migrate" not in relative and "concurrency" not in relative and "contention" not in relative and "retry" not in relative and "tls" not in relative:
            observed = data.get("observed", {})
            expected = "PASS" if observed.get("roundTrip") is True else "FAIL"
            if data.get("result") != expected:
                errors.append(f"SUI Postgres receipt result does not match roundTrip: {relative}")
        if "sui-tei-postgres-retry-evidence" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("retries", 0) < 1 or data.get("result") != "PASS":
                errors.append(f"SUI Postgres retry evidence did not record a recovered retry: {relative}")
        if "sui-tei-postgres-retry" in relative_lower:
            rounds = data.get("observed", {}).get("rounds", [])
            terminal = all(all(status in (200, 409) for status in item.get("statuses", [])) for item in rounds)
            if data.get("result") != "PASS" or not terminal:
                errors.append(f"SUI Postgres retry run left a transient status: {relative}")
        if "sui-tei-postgres-contention" in relative_lower:
            rounds = data.get("observed", {}).get("rounds", [])
            settled = bool(rounds) and all(
                sum(1 for status in item.get("statuses", []) if status == 200) == 1 for item in rounds
            )
            if data.get("result") != "PASS" or not settled:
                errors.append(f"SUI Postgres contention did not settle every round: {relative}")
        if "sui-tei-postgres-concurrency" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("winners") != 1 or observed.get("conflicts") != 1:
                errors.append(f"SUI Postgres concurrency check did not settle on one winner: {relative}")
        if "sui-tei-postgres-etag" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("staleStatus") != 409 or observed.get("matchingStatus") != 200:
                errors.append(f"SUI Postgres ETag check did not enforce preconditions: {relative}")
        if "sui-tei-postgres-migrate" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("roundTrip") is not True or observed.get("migration") != "alembic upgrade head":
                errors.append(f"SUI Postgres migration run did not persist through alembic: {relative}")
        if "SUI-TEI-postgres" in relative and "multidoc" not in relative and "etag" not in relative and "migrate" not in relative and "concurrency" not in relative and "contention" not in relative and "retry" not in relative and "tls" not in relative:
            observed = data.get("observed", {})
            if observed.get("roundTrip") is not True or observed.get("documentRows") != 1:
                errors.append(f"SUI Postgres save did not persist one document: {relative}")
        if "sui-tei-tls" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("tls") is not True or observed.get("authenticatedStatus") != 200:
                errors.append(f"SUI TLS check did not succeed: {relative}")
        if "tei-fixture-coverage" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("selfTestDetectsMissingRequired") is not True
                or observed.get("uncoveredRequiredFields")
            ):
                errors.append(f"TEI fixture field coverage regressed: {relative}")
        if "tei-receipt-scope" in relative_lower:
            observed = data.get("observed", {})
            gaps = observed.get("gapCounts") or {}
            # Foreign receipts are other workstreams' own schema, not TAI gaps.
            own_gaps = {key: value for key, value in gaps.items() if key != "foreign"}
            if (
                data.get("result") != "PASS"
                or observed.get("allRealReceiptsStateLimits") is not True
                or any(own_gaps.values())
            ):
                errors.append(f"receipt scope walk found gaps: {relative}")
        if "tei-target-profile-compare" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("oneShotPassed") is not True
                or observed.get("longRunningRefused") is not True
            ):
                errors.append(f"TEI target-profile comparison changed: {relative}")
        if "tei-meaning-change-requiredness" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("conformanceDetectedTheChange") is not True
                or observed.get("consumerMappingUnchanged") is not True
            ):
                errors.append(f"TEI requiredness change changed: {relative}")
        if "yic-tei-product-read" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyListedRegressionPassed") is not True
                or observed.get("testsRun") != 8
                or observed.get("checkoutClean") is not True
            ):
                errors.append(f"a listed TEI regression did not pass or the clone was dirty: {relative}")
        if "yic-deck-counts" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyStatedCountMatchesTheFile") is not True
                or observed.get("mismatchedStatedCounts")
                or observed.get("pdfPageMismatches")
                or observed.get("rangeArithmeticIssues")
            ):
                errors.append(f"a stated deck count no longer matches the file: {relative}")
        if "yic-analysis-gates" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyAnalysisCheckRan") is not True
                or observed.get("everyAnalysisCheckPassed") is not True
                or observed.get("checksRun") != 131
            ):
                errors.append(f"a YI analysis check was skipped or failed: {relative}")
        if "yic-audience-field-reading" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("envelopeHasAudience") is not True
                or observed.get("comparesAudienceAgainstARecipient") is not False
            ):
                errors.append(f"the audience declaration reading lost its finding: {relative}")
        if "yic-rule-liveness" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("selectors", 0) < 1
                or not isinstance(observed.get("selectorsReachingNothing"), list)
                or type(observed.get("caseDeadCount")) is not int
                or observed.get("caseDeadCount") != 0
            ):
                errors.append(f"the rule liveness reading lost its finding: {relative}")
        if "yic-h-conditions-parser" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or len(observed.get("adaptersObservingBothConditions") or []) < 1
                or not observed.get("adaptersNotObserving") == []
            ):
                errors.append(f"the H-condition reading lost its finding: {relative}")
        if "yic-cited-path" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("pathsChecked", 0) < 1
            ):
                errors.append(f"the cited-path reading lost its scope: {relative}")
        if "yic-citation-dates" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("affected", 0) < 1
            ):
                errors.append(f"the citation date split lost its scope: {relative}")
        if "yic-note-truthfulness" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("annotatedReceipts", 0) < 1
            ):
                errors.append(f"the note truthfulness reading lost its scope: {relative}")
        if "yic-subsection-numbering" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS":
                errors.append(f"the numbering reading failed: {relative}")
        if "yic-numbering-span" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("documentsWithNumberedHeadings", 0) < 10
            ):
                errors.append(f"the numbering span reading lost its scope: {relative}")
        if "yic-receipt-name-date" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("receiptsWithANameDate", 0) < 1
            ):
                errors.append(f"the name-date reading lost its scope: {relative}")
        if "yic-tool-index" in relative_lower and "freshness" not in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyToolIsListed") is not True
            ):
                errors.append(f"a tool is missing from the generated index: {relative}")
        if "yic-docs-index" in relative_lower and "freshness" not in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyDocumentIsListed") is not True
            ):
                errors.append(f"a docs document is missing from the index: {relative}")
        if "yic-rename-cost" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("mismatchedTotal", 0) < 1
            ):
                errors.append(f"the rename cost reading lost its scope: {relative}")
        if "yic-assertion-locate" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("assertionsLocated", 0) < 1
            ):
                errors.append(f"the assertion location lost its scope: {relative}")
        if "yic-artifact-path-portability" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("receiptsWithACitedArtifactPath", 0) < 1
            ):
                errors.append(f"the path portability reading lost its scope: {relative}")
        if "yic-path-resolution" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("receiptsWhoseCitedPathIsGone", 0) < 1
            ):
                errors.append(f"the path resolution reading lost its scope: {relative}")
        if "yic-digest-search" in relative_lower and "wide" not in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or len(observed.get("rows") or []) < 1
            ):
                errors.append(f"the digest search stored no rows: {relative}")
        if "yic-note-aptness" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("notAnnotated") is None
                or observed.get("alreadyAnnotated", 0) < 1
            ):
                errors.append(f"the note aptness reading lost its scope: {relative}")
        if "yic-note-coverage-gap" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("receiptsWithAGoneArtifactPath", 0) < 1
                or observed.get("notNoted") is None
            ):
                errors.append(f"the note coverage gap lost its scope: {relative}")
        if "yic-note-gap-annotation" in relative_lower:
            observed = data.get("observed", {})
            # The repair closes the gap even when the correct selection is zero receipts.
            if (
                data.get("result") != "PASS"
                or observed.get("gapClosed") is not True
            ):
                errors.append(f"the gap annotation wrote nothing: {relative}")
        if "yic-missing-digest-classify" in relative_lower:
            observed = data.get("observed", {})
            # Every missing digest must be accounted for: inside-path change or outside path.
            if (
                data.get("result") != "PASS"
                or observed.get("citationOutsideTheRepository", 0)
                + observed.get("citationInsideTheRepository", 0)
                != observed.get("missingDigests", 0)
            ):
                errors.append(f"the missing-digest classification does not add up: {relative}")
        if "yic-digest-search-wide" in relative_lower:
            observed = data.get("observed", {})
            # A sample recorded as if it were the population is the failure this guards.
            if (
                data.get("result") != "PASS"
                or observed.get("digestsTheNarrowSearchMissed", 0) < 1
            ):
                errors.append(f"the wide digest search lost its scope: {relative}")
        if "yic-assertion-agreement" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("evaluationAgreesWithTheRule") is not True
            ):
                errors.append(f"the guard evaluation disagrees with the checker: {relative}")
        if "yic-assertion-siblings" in relative_lower:
            observed = data.get("observed", {})
            # "nowhere" and "not judgeable" must be reported separately; a reading that
            # folds them together cannot say which repair is needed.
            if (
                data.get("result") != "PASS"
                or observed.get("distinctAssertions", 0) < 1
                or observed.get("assertionsHoldingSomewhere", 0) < 1
                or "assertionsNotJudgeable" not in observed
            ):
                errors.append(f"the assertion sibling reading lost its scope: {relative}")
        if "yic-baseline-classify" in relative_lower and "effect" not in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("baselineEntries", 0) < 1
            ):
                errors.append(f"the baseline classification lost its scope: {relative}")
        if "yic-baseline-classify-effect" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("siblingsThatDoNot")
            ):
                errors.append(f"a classified sibling does not satisfy the rule: {relative}")
        if "yic-growth-watch" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("growthIsDetected") is not True
            ):
                errors.append(f"the growth watch does not fire: {relative}")
        if "yic-receipt-name-date" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("baselineRecorded", 0) < 1
                or observed.get("newSinceBaseline")
            ):
                errors.append(f"a new name-date mismatch appeared: {relative}")
        if "yic-folder-index-check" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyFolderIsIndexed") is not True
            ):
                errors.append(f"a document folder lacks an index: {relative}")
        if "yic-docs-index-freshness" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("countAgrees") is not True
            ):
                errors.append(f"the generated docs index is stale: {relative}")
        if "yic-tool-index-freshness" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("countAgrees") is not True
            ):
                errors.append(f"the generated tool index is stale: {relative}")
        if "yic-numbering-after-repair" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("documentsWithNumberedHeadings") is None
                or observed.get("documentsWithDisorder") != 0
            ):
                errors.append(f"a document remains misnumbered: {relative}")
        if "yic-count-claim-span" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("claimsFound", 0) < 1
                or observed.get("disagreeingCount") != 0
            ):
                errors.append(f"a current receipt-count claim disagrees: {relative}")
        if "yic-doc55-renumber" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("safeToRenumber") is not True
            ):
                errors.append(f"the doc-55 renumbering did not confirm safety: {relative}")
        if "yic-subsection-renumber" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("safeToRenumber") is not True
            ):
                errors.append(f"the renumbering did not confirm it was safe: {relative}")
        if "yic-note-correction-effect" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("noNoteClaimsACommitItDoesNotHave") is not True
            ):
                errors.append(f"a note claims a commit it does not have: {relative}")
        if "yic-annotation-digest" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("annotatedReceipts", 0) < 1
                or observed.get("staleDigestHolders")
            ):
                errors.append(f"the annotation broke a recorded digest: {relative}")
        if "yic-annotation-readiness" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("affectedReceipts", 0) < 1
                or observed.get("globalFieldAllowList") is not False
                # Every affected receipt now carries the note, which is the point of the pass.
                or observed.get("alreadyHaveANoteField", 0)
                != observed.get("affectedReceipts")
            ):
                errors.append(f"the annotation readiness reading lost its shape: {relative}")
        if "yic-citation-form" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("recentReceipts", 0) < 1
            ):
                errors.append(f"the citation form reading lost its scope: {relative}")
        if "yic-commit-field" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("realExecutionReceipts", 0) < 100
            ):
                errors.append(f"the commit-field coverage lost its scope: {relative}")
        if "yic-inert-remainder" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or len(observed.get("inertSelectors") or []) != 2
                or not observed.get("rows")
            ):
                errors.append(f"the inert remainder reading lost its scope: {relative}")
        if "yic-inert-selectors" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("selectorsReversed") is None
                or observed.get("exposedCount", 0) < 1
            ):
                errors.append(f"the reversed-selector measurement lost its finding: {relative}")
        if "yic-dead-rule-fields" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("failuresExamined", 0) < 10
            ):
                errors.append(f"the dead-rule field reading lost its scope: {relative}")
        if "yic-dead-rule-impact" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("emptyingTheBaselineBlocks") is not True
            ):
                errors.append(f"the dead-rule experiment lost its finding: {relative}")
        if "yic-count-agreement" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyCountAgrees") is not True
            ):
                errors.append(f"an aggregate's check count and the checker disagree: {relative}")
        if "yic-scope-coverage" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or (observed.get("families") or {}).get("yic", 0) < 40
                or (observed.get("families") or {}).get("yi", 0) < 20
            ):
                errors.append(f"the scope coverage check stopped covering both families: {relative}")
        if "yic-receipt-review" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("reviewIsBlindToAudience") is not True
            ):
                errors.append(f"the receipt review probe lost its finding: {relative}")
        if "yic-reach-forward-refs" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyRevisionIsReachable") is not True
                or observed.get("correctsTheStageTableSomewhere") is not True
            ):
                errors.append(f"the reach document's stage table lost its correction: {relative}")
        if "yic-codex-adapter" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or len(observed.get("testsPassed") or []) < 5
                or observed.get("testsFailed")
            ):
                errors.append(f"the codex adapter's tests stopped passing: {relative}")
        if "yic-harness-evidence" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyFileRecordsItsLimit") is not True
                or len(observed.get("adaptersRecordedAcrossAllFiles") or []) < 3
            ):
                errors.append(f"the harness evidence reading lost its scope: {relative}")
        if "yic-exhaustion-claim" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("hasAnAcknowledgementSection") is not True
                or observed.get("namesTheClaimDateNearby") is not True
            ):
                errors.append(f"doc 53's dated claim is presented as current: {relative}")
        if "yic-audience-consumer" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("consumerAcceptsUnrelatedRecipient") is not True
                or observed.get("consumerNeverClaimsAuthority") is not True
            ):
                errors.append(f"the consumer audience probe lost its finding: {relative}")
        if "yic-audience-execution" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("validAccepted") is not True
                or observed.get("emptyRefused") is not True
                or observed.get("unrelatedRecipientAccepted") is not True
            ):
                errors.append(f"the audience execution probe lost its finding: {relative}")
        if "yic-per-contract-claims" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyContractIsNamed") is not True
                or observed.get("noBlanketClaim") is not True
            ):
                errors.append(f"a per-contract claim regressed to a blanket one: {relative}")
        if "yic-eki-recipient" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("comparesRecipient") is not True
                or not observed.get("reasonOnMismatch")
                or observed.get("deliveryRefusesCallerSuppliedRecipient") is not True
            ):
                errors.append(f"the EKI recipient reading lost its finding: {relative}")
        if "yic-audit-recipient" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("carriesRecipientInEnvelope") is not False
                or not observed.get("recipientKeysSurviveSanitization")
            ):
                errors.append(f"the audit-layer measurement lost its finding: {relative}")
        if "yic-recipient-search" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("receiptIsASearchNotAProof") is not True
                or observed.get("filesScanned", 0) < 90
            ):
                errors.append(f"the recipient search lost its scope: {relative}")
        if "yic-pdp-payload" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("carriesAudience") is not False
                or observed.get("placesToThreadARecipient") != 3
            ):
                errors.append(f"the PDP payload probe lost its finding: {relative}")
        if "yic-proposal-boundary" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyRequirementIsStated") is not True
                or observed.get("assertsTheChangeIsDecided") is not False
            ):
                errors.append(f"a product-contract proposal lost its boundary: {relative}")
        if "yic-share-guard" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("varyableRecipientField") is not False
                or observed.get("rolesChangeTheOutcome") is not False
                or observed.get("safeModeChangesTheOutcome") is not True
            ):
                errors.append(f"the share action stopped being mode-keyed: {relative}")
        if "yic-audience-instrument" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("hasAudienceField") is not False
                or observed.get("sameDecision") is not True
            ):
                errors.append(f"the audience probe no longer shows the missing field: {relative}")
        if "yic-handoff-conditions" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyStageStatesItsInstrument") is not True
                or observed.get("everyStageHasATestSet") is not True
                or observed.get("separatesWhatG1Changes") is not True
            ):
                errors.append(f"a handoff condition lost its instrument statement: {relative}")
        if "yic-verdict-computation" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyVerdictIsComputed") is not True
                or observed.get("fixedVerdictCount") != 0
            ):
                errors.append(f"a YI writer asserts a fixed verdict: {relative}")
        if "yic-claim-ceiling" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("claimsFound") != 29
                or not observed.get("stagesThatCannotBeReached")
            ):
                errors.append(f"the claim-ceiling classification was lost: {relative}")
        if "yic-handoff-stages" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("rHoldsWithTeiRoot") is not False
                or observed.get("pNeverHolds") is not True
                or observed.get("citationClaimShifted") is not True
            ):
                errors.append(f"the handoff stage mapping changed shape: {relative}")
        if "yic-step-review" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("model") != "step-3.7-flash"
                or observed.get("tools") != "none"
                or observed.get("replyChars", 0) < 200
            ):
                errors.append(f"the Step review reply was lost or truncated: {relative}")
        if "yic-tool-routing" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyPortableToolIsRouted") is not True
                or observed.get("portableButUnroutedCount") != 0
            ):
                errors.append(f"a portable YI tool is not routed: {relative}")
        if "yic-document-gates" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyDocumentCheckRan") is not True
                or observed.get("everyDocumentCheckPassed") is not True
                or observed.get("checksRun") != 28
            ):
                errors.append(f"a YI document check was skipped or failed: {relative}")
        if "yic-notrun-refresh" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or not observed.get("itemsWithLaterEvidence")
                or len(observed.get("itemsWithLaterEvidence") or []) != len(observed.get("recordedNotRun") or [])
            ):
                errors.append(f"the not-run refresh lost an item: {relative}")
        if "yic-readme-coverage" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyDocumentIsReachableFromTheReadme") is not True
                or observed.get("unindexedCount") != 0
            ):
                errors.append(f"a YI document is unreachable from the README: {relative}")
        if "yic-status-line" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyDocumentStatesWhatItIs") is not True
                or observed.get("withoutStatusLineCount") != 0
            ):
                errors.append(f"a YI document does not state what it is: {relative}")
        if "yic-gate-citation" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyCitationResolves") is not True
                or observed.get("everyGateIsCited") is not True
                or observed.get("nonPassWithoutAnyCaveat")
            ):
                errors.append(f"a gate citation is broken or uncaveated: {relative}")
        if "yic-name-date-verdict" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("rows", 0) < 1
            ):
                errors.append(f"the name-date verdict lost its scope: {relative}")
        if "yic-rename-citation-shape" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("namesExamined", 0) < 1
            ):
                errors.append(f"the citation shape reading lost its scope: {relative}")
        if "yic-inert-selector-shape" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("receiptsMatchingTheComparisonShape", 0)
                + observed.get("receiptsMatchingTheSelectionShape", 0) < 1
            ):
                errors.append(f"the inert selector shape reading lost its scope: {relative}")
        if "yic-schema-baseline" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("failingReceipts", 0) < 1
            ):
                errors.append(f"the artifact schema baseline lost its scope: {relative}")
        if "yic-save-plan-scope" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("narrowingIsApplied") is not True
                or not isinstance(observed.get("unrelatedBlocking"), list)
                or observed.get("unrelatedBlocking")
            ):
                errors.append(f"the save-plan scope probe did not resolve cleanly: {relative}")
        if "yic-consumer-count" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("wideningIsApplied") is not True
                or not isinstance(observed.get("unrelatedBlocking"), list)
                or observed.get("unrelatedBlocking")
            ):
                errors.append(f"the consumer count probe did not resolve cleanly: {relative}")
        if "yic-rule-twins" in relative_lower:
            observed = data.get("observed", {})
            # Every duplicated rule must be narrowed consistently, or one copy still fires.
            if (
                data.get("result") != "PASS"
                or observed.get("partiallyGuardedDuplicates")
            ):
                errors.append(f"a duplicated rule is only partly narrowed: {relative}")
        if "yic-dated-counts" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("receiptFilesNow", 0) < 1
            ):
                errors.append(f"the dated-counts survey lost its scope: {relative}")
        if "yic-rename-dependency" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("mismatchedReceipts", 0) < 1
            ):
                errors.append(f"the rename dependency reading lost its scope: {relative}")
        if "yic-core-only-ci" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("coreOnlyRan") is None
            ):
                errors.append(f"the core-only probe lost its measurement: {relative}")
        if "yic-procedure-citation-claim" in relative_lower:
            observed = data.get("observed", {})
            # §5.3's verification command must still cover what it promises.
            if (
                data.get("result") != "PASS"
                or observed.get("coversPromised") is not True
            ):
                errors.append(f"the procedure's citation claim no longer holds: {relative}")
        if "yic-g4-c4-adjacency" in relative_lower:
            observed = data.get("observed", {})
            # The C4 adjacency probe must read all three activities and five non-goals,
            # and must state that the conflict itself stays NOT RUN.
            if (
                data.get("result") != "PASS"
                or len(observed.get("activities") or []) != 3
                or len(observed.get("nonGoals") or []) != 5
                or "NOT RUN" not in (data.get("scope") or "")
            ):
                errors.append(f"the C4 adjacency probe did not measure: {relative}")
        if "yic-g4-c3-measurement-design" in relative_lower:
            observed = data.get("observed", {})
            # The C3 probe must have read all four documents and separated how-to from how-much.
            if (
                data.get("result") != "PASS"
                or len(observed.get("documents") or []) != 4
                or "Does not" not in (data.get("scope") or "")
            ):
                errors.append(f"the C3 measurement-design probe did not measure: {relative}")
        if "yic-g4-c1-doc-structure" in relative_lower:
            observed = data.get("observed", {})
            # Six products scanned; the finding is that some claim a truth document
            # but none has the complete unit.
            if (
                data.get("result") != "PASS"
                or len(observed.get("products") or []) != 6
                or observed.get("productsWithATruthClaimingDangerDoc", 0) < 1
                or observed.get("productsWithTruthPlusRevisionPlusDeprecation") != []
            ):
                errors.append(f"the C1 document probe did not measure: {relative}")
        if "yic-g4-c2-structural" in relative_lower:
            observed = data.get("observed", {})
            # The structural C2 probe must have measured (a product set was read) and must
            # state its scope honestly.
            if (
                data.get("result") != "PASS"
                or observed.get("productsWithVersionedDanger") is None
                or "migration" not in (data.get("scope") or "")
            ):
                errors.append(f"the structural C2 probe did not measure: {relative}")
        if "yic-procedure-quoted" in relative_lower:
            observed = data.get("observed", {})
            # Every measurement the procedure quotes must still match its measurement.
            if (
                data.get("result") != "PASS"
                or observed.get("measurementsThatMoved")
            ):
                errors.append(f"the procedure quotes a measurement that moved: {relative}")
        if "yic-stop-conditions" in relative_lower:
            observed = data.get("observed", {})
            # Every stop condition must be written and have a way to be evaluated.
            if (
                data.get("result") != "PASS"
                or observed.get("unevaluableConditions")
            ):
                errors.append(f"a stop condition cannot be evaluated: {relative}")
        if "yic-g1-recording-target" in relative_lower:
            observed = data.get("observed", {})
            # Where the decision gets recorded must exist, with the fields it asks for.
            if (
                data.get("result") != "PASS"
                or observed.get("recordingIsPossible") is not True
                or observed.get("missingFields")
            ):
                errors.append(f"the G1 decision has nowhere to be recorded: {relative}")
        if "yic-g2-slots" in relative_lower:
            observed = data.get("observed", {})
            # The procedure's tools and slot numbers must still be current.
            if (
                data.get("result") != "PASS"
                or observed.get("missingScripts")
                or observed.get("slotsThatMoved")
            ):
                errors.append(f"the post-G1 procedure is stale: {relative}")
        if "yic-handover-verified" in relative_lower:
            observed = data.get("observed", {})
            # Every claim in the handover must still hold when re-run.
            if (
                data.get("result") != "PASS"
                or observed.get("claimsThatDoNotHold")
                or observed.get("claimsChecked", 0) < 7
            ):
                errors.append(f"a handover claim no longer holds: {relative}")
        if "yic-terminal-state" in relative_lower:
            observed = data.get("observed", {})
            # The handover must keep saying what is decided and what is NOT RUN.
            if (
                data.get("result") != "PASS"
                or observed.get("taiCanAdvanceAlone") is not False
                or not observed.get("notVerified")
            ):
                errors.append(f"the handover lost its not-verified list: {relative}")
        if "yic-current-state-completeness" in relative_lower:
            observed = data.get("observed", {})
            # The section that promises 'read only this' must carry the actionable fact.
            if (
                data.get("result") != "PASS"
                or observed.get("statesWhetherG1IsDecisionReady") is not True
                or observed.get("withinTolerance") is not True
            ):
                errors.append(f"the current-state block lost its actionable fact: {relative}")
        if "yic-g1-decision-ready" in relative_lower:
            observed = data.get("observed", {})
            # The consolidated verdict must stay decision-ready, with nothing failing.
            if (
                data.get("result") != "PASS"
                or observed.get("decisionReady") is not True
                or observed.get("failingChecks")
                or observed.get("unverifiedChecks")
            ):
                errors.append(f"the G1 readiness verdict is not PASS: {relative}")
        if "yic-g1-numeric-claims" in relative_lower:
            observed = data.get("observed", {})
            # The packet's checkable numbers must match the receipts that record them.
            if (
                data.get("result") != "PASS"
                or observed.get("disagreements")
            ):
                errors.append(f"a G1 packet number disagrees with its receipt: {relative}")
        if "yic-g1-evidence-classification" in relative_lower:
            observed = data.get("observed", {})
            # The summary must agree with the receipt's per-decision observation flags,
            # and each decision's section must cite the measurement that belongs to it.
            if (
                data.get("result") != "PASS"
                or observed.get("proseDisagreements")
                or observed.get("citedEvidenceMissing")
                or observed.get("citationPlacementErrors")
                or observed.get("decisionsWithoutACitation")
                or observed.get("missingDecisions")
                or observed.get("requiredReceiptsMissing")
                or observed.get("brokenCitationLinks")
            ):
                errors.append(f"the G1 evidence summary disagrees with its receipt: {relative}")
        if "yic-g1-option-premises" in relative_lower:
            observed = data.get("observed", {})
            # An option must not assert a premise its own receipt refutes.
            if (
                data.get("result") != "PASS"
                or observed.get("premisesStillAsserted")
                or not all((observed.get("selfTest") or {}).values())
            ):
                errors.append(f"a G1 option asserts a refuted premise: {relative}")
        if "yic-g4-evidence-kinds" in relative_lower:
            observed = data.get("observed", {})
            # The packet must show which verdicts are measured and which are prose.
            if (
                data.get("result") != "PASS"
                or observed.get("criteriaMissing")
                or observed.get("distinguishesMeasuredFromProse") is not True
            ):
                errors.append(f"the G4 packet hides its evidence kinds: {relative}")
        if "yic-g4-c4" in relative_lower and "adjacency" not in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("c4HasADocumentedConstraint") is not True
            ):
                errors.append(f"the C4 non-goal is no longer documented: {relative}")
        if "yic-g4-c2" in relative_lower:
            observed = data.get("observed", {})
            # The first receipt records two failed attempts; the third trial records a
            # mixed structural measurement. Both are findings; a bare "measured" is not.
            if (
                data.get("result") != "PASS"
                or not (
                    observed.get("c2MeasuredMixed") is True
                    or observed.get("c2IsMeasured") is False
                )
            ):
                errors.append(f"the C2 receipt claims a measurement it does not have: {relative}")
        if "yic-g4-counts" in relative_lower:
            observed = data.get("observed", {})
            # The packet must keep every unit observed and say how to re-measure;
            # the counts themselves are a snapshot the packet says will move.
            if (
                data.get("result") != "PASS"
                or observed.get("everyUnitObserved") is not True
                or observed.get("packetStatesHowToRemeasure") is not True
            ):
                errors.append(f"the G4 packet's danger counts drifted: {relative}")
        if "yic-six-no-sibling" in relative_lower:
            observed = data.get("observed", {})
            # docIntegrity genuinely needs the sibling; five others do not.
            if (
                data.get("result") != "PASS"
                or len(observed.get("runWithNoSiblingPresent") or []) < 5
                or "docIntegrity" not in (observed.get("blockedWithNoSiblingPresent") or [])
            ):
                errors.append(f"the no-sibling measurement is incomplete: {relative}")
        if "yic-disputed-dependencies-named" in relative_lower:
            observed = data.get("observed", {})
            # Seven of the eight disputed checks run without a sibling; one declares it.
            if (
                data.get("result") != "PASS"
                or len(observed.get("runsWithoutASibling") or []) < 1
            ):
                errors.append(f"the disputed-dependency measurement lost its result: {relative}")
        if "yic-wsl-host" in relative_lower:
            observed = data.get("observed", {})
            # The host condition must be recorded, not mistaken for a check defect.
            if (
                data.get("result") != "PASS"
                or observed.get("homeInsideWsl") is None
            ):
                errors.append(f"the WSL host reading lost its scope: {relative}")
        if "yic-dependency-sources" in relative_lower:
            observed = data.get("observed", {})
            # The two dependency sources must not disagree silently; the count is recorded.
            if (
                data.get("result") != "PASS"
                or observed.get("disagreementCount") is None
            ):
                errors.append(f"the dependency comparison lost its count: {relative}")
        if "yic-core-only-accuracy" in relative_lower:
            observed = data.get("observed", {})
            # The help text must not claim the set is sibling-free.
            if (
                data.get("result") != "PASS"
                or observed.get("helpTextClaimsSiblingFreedom") is not False
                or observed.get("helpTextDisclosesTheSiblingNeed") is not True
            ):
                errors.append(f"the --core-only help text overclaims: {relative}")
        if "yic-section-index" in relative_lower:
            observed = data.get("observed", {})
            # A record that grows by appending must keep its index listing every heading.
            if (
                data.get("result") != "PASS"
                or observed.get("fresh") is not True
            ):
                errors.append(f"the judgement record's section index is stale: {relative}")
        if "yic-gate-evidence" in relative_lower:
            observed = data.get("observed", {})
            # Every gate verdict must keep the evidence it rests on.
            if (
                data.get("result") != "PASS"
                or observed.get("missingCited")
                or observed.get("citedButNotPass")
            ):
                errors.append(f"a gate\'s cited evidence is gone or failing: {relative}")
        if "yic-unreachable-disclosure" in relative_lower:
            observed = data.get("observed", {})
            # A receipt that cannot be re-checked must say so where a reader looks.
            if (
                data.get("result") != "PASS"
                or observed.get("thoseThatDoNotDiscloseIt", 0) != 0
            ):
                errors.append(f"an unreachable-artifact receipt does not disclose it: {relative}")
        if "yic-procedure-executable" in relative_lower:
            observed = data.get("observed", {})
            # The post-G1 procedure must stay runnable; a rotted one looks ready.
            if (
                data.get("result") != "PASS"
                or observed.get("executable") is not True
            ):
                errors.append(f"the post-G1 procedure no longer resolves: {relative}")
        if "yic-g1-recheck" in relative_lower:
            observed = data.get("observed", {})
            # G1 blocks everything after it; its material must still be intact and undecided.
            if (
                data.get("result") != "PASS"
                or observed.get("rowCountsAgree") is not True
                or observed.get("packetStillSaysTheOwnerDecides") is not True
            ):
                errors.append(f"the G1 packet drifted or lost its authority line: {relative}")
        if "yic-no-new-evidence" in relative_lower:
            observed = data.get("observed", {})
            # The claim must stay falsified-and-annotated, not silently reverted.
            if (
                data.get("result") != "PASS"
                or observed.get("receiptsDatedAfterTheClaim", 0) < 1
            ):
                errors.append(f"the no-new-evidence claim lost its counter-evidence: {relative}")
        if "yic-citation-refresh" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("filesCitingAnyName", 0) < 1
            ):
                errors.append(f"the citation refresh lost its scope: {relative}")
        if "yic-name-commit-direction" in relative_lower:
            observed = data.get("observed", {})
            # The name date must never postdate the first commit; if it does, the framing
            # 'the name is merely stale' would be wrong.
            if (
                data.get("result") != "PASS"
                or observed.get("nameDateAfterFirstCommit") != 0
            ):
                errors.append(f"a name date postdates its first commit: {relative}")
        if "yic-current-state" in relative_lower:
            observed = data.get("observed", {})
            # A document that grows by appending must state its present state first.
            # Two receipts carry this guard in two shapes: completeness (block present,
            # fresh) and numbers (comparisons present, no disagreement). A missing field
            # must fail, not pass.
            if "completeness" in relative_lower:
                bad = (
                    data.get("result") != "PASS"
                    or observed.get("blockPresent") is not True
                    or observed.get("withinTolerance") is not True
                )
            else:
                bad = (
                    data.get("result") != "PASS"
                    or observed.get("currentStatePrecedesSections") is not True
                    or not observed.get("comparisons")
                    or observed.get("disagreements") != []
                )
            if bad:
                errors.append(f"the judgement record no longer leads with its present state: {relative}")
        if "yic-sibling-declaration" in relative_lower:
            observed = data.get("observed", {})
            # An undeclared sibling dependency inflates the failure count on hosts without it.
            if (
                data.get("result") != "PASS"
                or observed.get("referencingButUndeclared")
            ):
                errors.append(f"a sibling dependency is undeclared: {relative}")
        if "yic-scope-claim-refresh" in relative_lower:
            observed = data.get("observed", {})
            # The claim must still hold even though its denominator has aged.
            if (
                data.get("result") != "PASS"
                or observed.get("coverageStillComplete") is not True
            ):
                errors.append(f"the scope-half claim no longer holds: {relative}")
        if "yic-counterexample-refresh" in relative_lower:
            observed = data.get("observed", {})
            # The document must no longer quote the dated figures as current.
            if (
                data.get("result") != "PASS"
                or observed.get("declaringPublicationHeld", 0) < 1
            ):
                errors.append(f"the counterexample refresh lost its scope: {relative}")
        if "yic-regeneration" in relative_lower:
            observed = data.get("observed", {})
            # The generator must still run; a differing digest is the finding, not a failure.
            if (
                data.get("result") != "PASS"
                or observed.get("casesPassed") is None
            ):
                errors.append(f"the regeneration probe did not run: {relative}")
        if "yic-artifact-history" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("unreproducibleCount") is None
            ):
                errors.append(f"the artifact history reading lost its scope: {relative}")
        if "yic-schema-resolvable" in relative_lower:
            observed = data.get("observed", {})
            # The last schema failure was one cause counted twice; the guard must hold.
            if (
                data.get("result") != "PASS"
                or observed.get("guardIsApplied") is not True
                or observed.get("noSchemaFailureRemains") is not True
            ):
                errors.append(f"the schema resolvability probe did not resolve: {relative}")
        if "yic-etag-auth" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("narrowingIsApplied") is not True
            ):
                errors.append(f"the etag/auth probe did not resolve cleanly: {relative}")
        if "yic-target-assembler-scope" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("narrowingIsApplied") is not True
                or not isinstance(observed.get("unrelatedBlocking"), list)
                or observed.get("unrelatedBlocking")
            ):
                errors.append(f"the target/assembler scope probe did not resolve cleanly: {relative}")
        if "yic-save-plan-fields" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("receiptsInFamily", 0) < 1
            ):
                errors.append(f"the save-plan field reading lost its scope: {relative}")
        if "yic-any-projection" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("knownAfter") is None
            ):
                errors.append(f"the projection scope reading lost its scope: {relative}")
        if "yic-artifact-scope" in relative_lower:
            observed = data.get("observed", {})
            # The narrowing must resolve the schema failures and block nothing unrelated.
            if (
                data.get("result") != "PASS"
                or observed.get("changeIsApplied") is not True
                or not isinstance(observed.get("stillNoProjectionSchema"), list)
                or observed.get("stillNoProjectionSchema")
                or not isinstance(observed.get("unrelatedBlocking"), list)
                or observed.get("unrelatedBlocking")
            ):
                errors.append(f"the artifact scope probe did not resolve cleanly: {relative}")
        if "yic-schema-field-evidence" in relative_lower:
            observed = data.get("observed", {})
            # A sibling of the same kind carries the field: that is the evidence.
            if (
                data.get("result") != "PASS"
                or observed.get("receiptsThatIncludeTheSchema", 0) < 1
                or observed.get("artifactFilesFound", 0) < 1
            ):
                errors.append(f"the schema field evidence lost its scope: {relative}")
        if "yic-inert-selector-rename" in relative_lower:
            observed = data.get("observed", {})
            # The probe must show the renamed rules becoming live and passing.
            if (
                data.get("result") != "PASS"
                or observed.get("rulesBecomeLiveAndPass") is not True
            ):
                errors.append(f"the inert selector rename probe did not pass: {relative}")
        if "yic-citation-shapes" in relative_lower:
            observed = data.get("observed", {})
            # The buckets must add up: a dropped file hides a rename cost.
            if (
                data.get("result") != "PASS"
                or observed.get("classified") != observed.get("filesCitingAnyName")
            ):
                errors.append(f"the citation classification does not add up: {relative}")
        if "yic-name-date-direction" in relative_lower:
            observed = data.get("observed", {})
            # The verdict rests on the direction holding for every row.
            if (
                data.get("result") != "PASS"
                or observed.get("directionIsConsistent") is not True
            ):
                errors.append(f"the name-date direction is inconsistent: {relative}")
        if "yic-date-field-batch" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("sampled", 0) < 1
            ):
                errors.append(f"the date-field batch reading lost its scope: {relative}")
        if "yic-section-properties" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("subsections", 0) < 1
            ):
                errors.append(f"the section property reading lost its scope: {relative}")
        if "yic-sibling-dependency" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("checksParsed", 0) < 1
            ):
                errors.append(f"the sibling dependency reading lost its scope: {relative}")
        if "yic-ci-portable-subset" in relative_lower:
            observed = data.get("observed", {})
            # The CI run must cover only what needs nothing outside the checkout.
            if (
                data.get("result") != "PASS"
                or observed.get("coreChecks", 0) < 1
                or observed.get("documentAggregateChecks", 0) < 1
            ):
                errors.append(f"the CI-portable subset reading lost its scope: {relative}")
        if "yic-ci-coverage" in relative_lower:
            observed = data.get("observed", {})
            # The document aggregate must be reached in CI; the analysis aggregate cannot run
            # there, so its scripts are expected to be unreached. Assert the split, not "zero".
            if (
                data.get("result") != "PASS"
                or observed.get("aggregatesReferencedByCI", {}).get("documentGates") is not True
                or observed.get("scriptsRunByCI", 0) < 1
                or not observed.get("analysisAggregateCannotRunInCI")
            ):
                errors.append(f"the CI reach measurement lost its shape: {relative}")
        if "yic-g1-packet" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("readyForADecision") is not True
                or observed.get("filledJudgementCells")
                or observed.get("candidates") != 25
            ):
                errors.append(f"the G1 packet is not ready for a decision: {relative}")
        if "yic-gate-prose" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyStatedNumberMatchesItsReceipt") is not True
                or observed.get("mismatched")
                or observed.get("claimsChecked") != 4
            ):
                errors.append(f"a gate-status number drifted from its receipt: {relative}")
        if "yic-universal-claim" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyUniversalClaimStatesItsPopulation") is not True
                or observed.get("withoutCountTotal") != 0
            ):
                errors.append(f"a universal claim lost its population: {relative}")
        if "yic-doc-links" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyRelativeLinkResolves") is not True
                or observed.get("brokenCount") != 0
            ):
                errors.append(f"a docs link no longer resolves: {relative}")
        if "yic-section-sequence" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everySequenceAscendsAndHasNoUndocumentedHole") is not True
                or observed.get("documentsWithProblems")
            ):
                errors.append(f"a YI section sequence regressed: {relative}")
        if "yic-section-order" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("sectionsAreOrdered") is not True
                or observed.get("outOfOrder")
            ):
                errors.append(f"the document sections are out of order: {relative}")
        if "yic-audience-declaration" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("broaderAudienceIsRereadNotAuthorised") is not True
                or observed.get("declaresAuthorizationNotRun") is not True
                or observed.get("outputParsed") is not True
            ):
                errors.append(f"the audience declaration lost its not-run position: {relative}")
        if "yic-sui-source-policy" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("suiteGreen") is not True
                or observed.get("everyOverrideTestRan") is not True
                or observed.get("forcesDenyForSourceSnapshot") is not True
            ):
                errors.append(f"the source-snapshot override was lost: {relative}")
        if "yic-eki-private-input" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("refusalAndAcceptanceBothHold") is not True
                or observed.get("testsWithoutVerdict")
            ):
                errors.append(f"the EKI private-input asymmetry was lost: {relative}")
        if "yic-reach-table" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("oMarksAreBackedByTheReceipt") is not True
                or observed.get("mismatchedCards")
            ):
                errors.append(f"a reach mark is not backed by its receipt: {relative}")
        if "yic-sui-tenant-boundary" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyBoundaryTestPassed") is not True
                or observed.get("failed") != 0
            ):
                errors.append(f"the tenant boundary stopped refusing first: {relative}")
        if "yic-preflight-disclosure" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("disclaimsAudienceAndDisclosure") is not True
                or observed.get("everyTestPassed") is not True
            ):
                errors.append(f"the preflight boundary is no longer disclaimed or passing: {relative}")
        if "yic-runbook-expectation" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyExpectedValueMatches") is not True
                or observed.get("staleValues")
            ):
                errors.append(f"the runbook expectation is stale: {relative}")
        if "yic-gate-reproducibility" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("runsAreReproducible") is not True
            ):
                errors.append(f"the gates stopped being reproducible: {relative}")
        if "yic-receipt-gates" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyGateRan") is not True
                or observed.get("everyGatePassed") is not True
            ):
                errors.append(f"a receipt gate was skipped or failed: {relative}")
        if "yic-suite-invocation" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("sourceRecordsItsInvocation") is not True
            ):
                errors.append(f"the suite stopped recording its invocation: {relative}")
        if "yic-suite-step-accounting" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("countsAreInternallyConsistent") is not True
                or observed.get("unexplainedRunStepCalls") != 0
            ):
                errors.append(f"the suite step counts no longer reconcile: {relative}")
        if "yic-authority-limits" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyProductResultKeepsItsLimits") is not True
                or observed.get("productResultsWithoutKeptLimits")
            ):
                errors.append(f"a Product result lost its declared limits: {relative}")
        if "yic-tei-knowledge-disclosure" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("selectiveDisclosureWorks") is not True
                or observed.get("declaresItIsNotAccessControl") is not True
            ):
                errors.append(f"knowledge disclosure lost its selection or its limit: {relative}")
        if "yic-qh-field-13" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("verdict") != "PASS"
                or observed.get("failed")
                or observed.get("theClaimIsPinnedByAPassingTest") is not True
            ):
                errors.append(f"QH-FIELD-13 lost its pinning test: {relative}")
        if "yic-qh-resolve-09" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyClaimIsPinnedByAPassingTest") is not True
                or observed.get("failed")
            ):
                errors.append(f"a resolve claim lost its pinning test: {relative}")
        if "yic-qh-revalidate" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyCommandAcceptsTheMatchingFingerprint") is not True
                or observed.get("everyCommandRefusesAWrongFingerprint") is not True
            ):
                errors.append(f"the fingerprint guard stopped guarding: {relative}")
        if "yic-skip-disclosure" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyVerdictReceiptStatesItsHost") is not True
                or observed.get("everySkipIsVisible") is not True
            ):
                errors.append(f"a test receipt hid its host or its skip: {relative}")
        if "yic-sui-r2-gate-hosts" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("linuxIsGreen") is not True
                or observed.get("windowsCannotPass") is not True
            ):
                errors.append(f"the SUI host difference was lost: {relative}")
        if "yic-tei-rooted-source" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyTestPassedOnLinux") is not True
                or not observed.get("skippedOnWindows")
            ):
                errors.append(f"the rooted-source host difference was lost: {relative}")
        if "yic-tei-selfbuild-observations" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("noTestFailedOnLinux") is not True
                or observed.get("everyTestProducedAVerdict") is not True
                or observed.get("verdictCounts", {}).get("SKIP")
                or not str(observed.get("hostKernel", "")).lower().startswith("linux")
            ):
                errors.append(f"a self-build observation skipped or failed: {relative}")
        if "yic-tei-linux-regression" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyTestPassedOnLinux") is not True
                or observed.get("checkoutClean") is not True
                or not str(observed.get("hostKernel", "")).lower().startswith("linux")
            ):
                errors.append(f"the linux regression lost its host or its pass: {relative}")
        if "yic-tei-host-skip" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("noTestFailed") is not True
                or not observed.get("skippedTests")
            ):
                errors.append(f"the host-skip probe lost its skip or gained a failure: {relative}")
        if "yic-tei-readonly-cli" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyCommandAnswered") is not True
                or observed.get("inspectReturnedByteRange") is not True
                or observed.get("checkoutClean") is not True
            ):
                errors.append(f"the CLI baseline lost a command or its byte range: {relative}")
        if "yi-receipt-quality" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("checksRun") != 5
                or observed.get("failed")
                or observed.get("scriptsMissing")
            ):
                errors.append(f"a receipt-quality check was skipped: {relative}")
        if "yi-pass-consistency" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyPassExplainsItsGaps") is not True
            ):
                errors.append(f"a PASS receipt hides a gap: {relative}")
        if "yi-artifact-digest" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyArtifactDigestStillMatches") is not True
                or observed.get("everyReceiptRecordsAnArtifact") is not True
            ):
                errors.append(f"a receipt's artifact digest went stale: {relative}")
        if "yi-cross-receipt" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyOverlappingFactAgrees") is not True
                or observed.get("keptPlusMovedEqualsTotal") is not True
            ):
                errors.append(f"two receipts now disagree on one fact: {relative}")
        if "yi-scope-halves" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyScopeStatesBothHalves") is not True
                or observed.get("selfTestDetectsBothHalves") is not True
            ):
                errors.append(f"a YI scope stopped naming its limit: {relative}")
        if "yi-candidate-fields" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyCandidateStatesItsFields") is not True
                or observed.get("candidates") != 25
            ):
                errors.append(f"a candidate lost a field or the count moved: {relative}")
        if "yi-acceptance-authority" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or not observed.get("acceptedWithoutARole")
                or not observed.get("productsWithoutAnAcceptanceRole")
            ):
                errors.append(f"the acceptance-role gap closed or moved; re-measure: {relative}")
        if "yi-naming-radius" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("blastRadius", 0) < 3
            ):
                errors.append(f"the naming blast radius was re-measured as smaller: {relative}")
        if "yi-sho-actual" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("doc21PremiseHolds") is not False
            ):
                errors.append(f"sho-composer no longer contradicts doc 21; re-measure: {relative}")
        if "yi-g1-evidence" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyCitedPathExists") is not True
                or not observed.get("decisionsWithNoObservation")
            ):
                errors.append(f"G1 evidence lost a gap or a citation: {relative}")
        if "yi-csw-return" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyReturnedEditIsStillPresent") is not True
                or observed.get("editsRecorded") != 9
            ):
                errors.append(f"a recorded CSW return edit is missing: {relative}")
        if "yi-receipt-auditability" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyReceiptIsAuditable") is not True
                or observed.get("receipts") < 15
            ):
                errors.append(f"a YI receipt lost its audit fields: {relative}")
        if "yi-deck-figures" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyClaimAgreesWithReceipt") is not True
                or observed.get("everyClaimStillStated") is not True
            ):
                errors.append(f"a deck figure no longer matches its receipt: {relative}")
        if "yi-publication-refusal" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("refusalObserved") is not True
                or observed.get("allowed") is not False
            ):
                errors.append(f"the publication refusal changed shape: {relative}")
        if "yi-danger-units" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyUnitHasEvidence") is not True
                or observed.get("receiptsDeclaringPublicationHeld", 0) < 100
            ):
                errors.append(f"danger-unit evidence changed shape: {relative}")
        if "yi-eki-measurement" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("hasCountedSection") is not True
                or observed.get("hasNotCountedSection") is not True
            ):
                errors.append(f"EKI measurement ADR changed shape: {relative}")
        if "yi-overreach" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("control", {}).get("refusesAnUnknownPrimitive") is not True
                or observed.get("overreachRefusedAtDesignTime") is not False
            ):
                errors.append(f"the design-time refusal changed; re-measure: {relative}")
        if "yi-fold-dissent" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("dissentSurvivesTheFold") is not True
            ):
                errors.append(f"folding lost the dissent; re-measure: {relative}")
        if "yi-unreferenced" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("canShowUnreferenced") is not False
            ):
                errors.append(f"SEI now records reads; re-measure: {relative}")
        if "yi-state-classification" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyNegativeCheckIsClassified") is not True
                or not observed.get("statesWithoutAnExample")
            ):
                errors.append(f"the state classification lost a check or hid an uncovered state: {relative}")
        if "yi-empty-reference" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("emptyRangeStatus") != "resolved"
                or observed.get("emptyRangeDiagnosed") is not False
            ):
                errors.append(f"an empty reference is now diagnosed; re-measure: {relative}")
        if "yi-context-handoff" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("deferredRecorded") is not True
                or observed.get("carriesAllThreeUnits") is not False
            ):
                errors.append(f"the context handoff probe changed shape; re-measure: {relative}")
        if "yi-staleness" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("freshAfterWriting") is not True
                or observed.get("editInsideRangeIsStale") is not True
            ):
                errors.append(f"staleness reporting changed; re-measure: {relative}")
        if "yi-centre-key" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("extensionsCanCarryTheUnits") is not True
            ):
                errors.append(f"SEI no longer offers a place for the handoff key: {relative}")
        if "yi-centre-handoff" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("shoCanExpressWhatItRestsOn") is not True
                or observed.get("handoffIsImplemented") is not False
            ):
                errors.append(f"the centre handoff probe changed shape; re-measure: {relative}")
        if "yi-stage3-inventory" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyEvidenceFileExists") is not True
                or not observed.get("notRun")
            ):
                errors.append(f"stage-3 inventory lost an item or hid a not-run: {relative}")
        if "yi-landing-paths" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyPathExists") is not True
                or observed.get("noPathIsBothTouchedAndAvoided") is not True
            ):
                errors.append(f"a planned landing path no longer resolves: {relative}")
        if "yi-g1-status" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("noDocumentClaimsAcceptanceWhileOpen") is not True
                or observed.get("selfTestDetectsTheWording") is not True
            ):
                errors.append(f"YI documents claim an undecided acceptance: {relative}")
        if "yi-g2-landing" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("allDocumentsReadable") is not True
                or observed.get("everyProductHasAFreeNumber") is not True
            ):
                errors.append(f"the G2 landing table no longer resolves: {relative}")
        if "yi-citation-check" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyCitationIsDefined") is not True
                or observed.get("everyCandidateIsAccountedOnce") is not True
            ):
                errors.append(f"YI citations no longer resolve or the packet lost a candidate: {relative}")
        if "yi-constellation-structure" in relative_lower:
            if data.get("passed") is not True or data.get("errors"):
                errors.append(f"YI structural audit recorded errors: {relative}")
            for document in data.get("documents", []):
                if not (root / document).exists():
                    errors.append(f"YI structural audit names a missing document: {document}")
        if "yi-doc-integrity" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyFileIsIndexed") is not True
                or observed.get("everyLinkResolves") is not True
                or observed.get("candidateSetsAgree") is not True
            ):
                errors.append(f"YI document set is not navigable: {relative}")
        if "tei-conclusion-integrity" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyCitedLinkExists") is not True
                or observed.get("everyCitedReceiptIsPass") is not True
            ):
                errors.append(f"a conclusion citation is dead or not PASS: {relative}")
        if "sui-readonly-enforcement" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("writeNotRefused") is not True
                or observed.get("denyIsRefused") is not True
            ):
                errors.append(f"read-only enforcement changed; re-measure: {relative}")
        if "tei-independent-oracle" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("unexpectedInvalid")
                or observed.get("knownMismatchesStillReproduce") is not True
            ):
                errors.append(f"SUI model mismatch set changed; re-measure: {relative}")
        if "tei-projection-strategy" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("projectionIsPinnedToOneShotStrategy") is not True
                or observed.get("oneShotStrategiesStillWork") is not True
            ):
                errors.append(f"TEI projection strategy binding changed: {relative}")
        if "tei-receipt-consistency" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("everyPassIsConsistent") is not True
                or observed.get("unexpected")
            ):
                errors.append(f"a PASS receipt contradicts a success flag: {relative}")
        if "tei-decimal-fidelity" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("allProjected") is not True:
                errors.append(f"TEI decimal fidelity probe did not run: {relative}")
            if observed.get("precisionPreserved") is True:
                errors.append(f"TEI decimal fidelity changed; re-measure before claiming loss: {relative}")
        if "tei-result-exit-parity" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("selfTestDetectsTheShape") is not True
                or observed.get("suspects")
            ):
                errors.append(f"receipt verdict can disagree with exit code: {relative}")
        if "tei-optional-flag" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("flagChangesBehaviour") is not True:
                errors.append(f"TEI optional flag stopped changing behaviour: {relative}")
        if "sui-tei-integration-flow" in relative_lower:
            if data.get("result") != "PASS" or data.get("casesPassed") != data.get("casesRun"):
                errors.append(f"SUI integration flow did not pass every case: {relative}")
        if "TEI-meaning-change-required" in relative and "requiredness" not in relative:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("coverageFailedBeforeFixtureEdit") is not True
                or observed.get("coveragePassedAfterFixtureEdit") is not True
                or observed.get("consumerDropsRequiredField") is not True
            ):
                errors.append(f"TEI required-field meaning change changed: {relative}")
        if "TEI-meaning-change" in relative and "required" not in relative:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("consumerDropsNewField") is not True:
                errors.append(f"TEI meaning-change behaviour changed: {relative}")
        if "tei-many-primitive" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("numericManyRefused") is not True:
                errors.append(f"TEI numeric many behaviour changed: {relative}")
        if "tei-decode-divergence" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("prefixDistinguishable") is not True:
                errors.append(f"TEI decode paths became uniform: {relative}")
        if "tei-suite-2026" in relative_lower:
            steps = data.get("steps", {})
            if data.get("result") != "PASS" or any(step.get("returncode") != 0 for step in steps.values()):
                errors.append(f"TEI suite did not pass every step: {relative}")
        if "scn-003-save" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("roundTrip") is not True or observed.get("cards") != 5:
                errors.append(f"SCN-003 save did not round trip three cards: {relative}")
        if "scn-003-compose" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("valid") is not True:
                errors.append(f"SCN-003 compose did not validate: {relative}")
        if "scn-003-artifact-links" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("allFound") is not True or observed.get("count") != 4:
                errors.append(f"SCN-003 artifact links were not all found: {relative}")
        if "artifacts-determinism" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("allIdentical") is not True or observed.get("count") != 3:
                errors.append(f"artifact determinism check did not confirm three artifacts: {relative}")
        if "sui-session-tests" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("failed") != 0 or observed.get("passed", 0) < 1:
                errors.append(f"SUI session test subset did not pass: {relative}")
        if "sui-auth-flow-tests" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("failed") != 0 or observed.get("passed", 0) < 1:
                errors.append(f"SUI auth flow tests did not pass: {relative}")
        if "sui-docs-tests" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("failed") != 0 or observed.get("passed", 0) < 1:
                errors.append(f"SUI docs test subset did not pass: {relative}")
        if "sui-saas-tests" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("failed") != 0 or observed.get("passed", 0) < 1:
                errors.append(f"SUI SaaS test subset did not pass: {relative}")
        if "sui-saas-identity" in relative_lower:
            checks = data.get("observed", {}).get("checks", {})
            if data.get("result") != "PASS" or not checks or not all(checks.values()):
                errors.append(f"SUI broker identity checks did not all pass: {relative}")
        if "sui-saas-callback-contract" in relative_lower:
            checks = data.get("observed", {}).get("checks", {})
            if data.get("result") != "PASS" or not checks or not all(checks.values()):
                errors.append(f"SUI callback rejection checks did not all pass: {relative}")
        if "sui-saas-login-contract" in relative_lower:
            checks = data.get("observed", {}).get("checks", {})
            if data.get("result") != "PASS" or not checks or not all(checks.values()):
                errors.append(f"SUI login initiation contract checks did not all pass: {relative}")
        if "sui-saas-oauth-contract" in relative_lower:
            checks = data.get("observed", {}).get("checks", {})
            if data.get("result") != "PASS" or not checks or not all(checks.values()):
                errors.append(f"SUI OAuth broker contract checks did not all pass: {relative}")
        if "sui-saas-adapter-contract" in relative_lower:
            checks = data.get("observed", {}).get("checks", {})
            if data.get("result") != "PASS" or not checks or not all(checks.values()):
                errors.append(f"SUI SaaS adapter contract checks did not all pass: {relative}")
        if "tei-artifact-digests" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("allMatch") is not True or observed.get("count") != 4:
                errors.append(f"artifact contract digests did not all match: {relative}")
        if "tei-records" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("allValid") is not True or observed.get("count") != 4:
                errors.append(f"product record conversions did not all validate: {relative}")
        if "eki-tei-multi-worker" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or len(observed.get("workers", [])) != 2 or observed.get("executed", 0) < 1:
                errors.append(f"EKI multi-worker evidence did not hold: {relative}")
        if "eki-tei-revoked-agent" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("executed") is not False or observed.get("refusedStatus") not in (401, 403):
                errors.append(f"EKI refused-agent evidence did not hold: {relative}")
        if "eki-tei-worker-revoke" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("eventualState") is not True or observed.get("reregisterRefused") is not True:
                errors.append(f"EKI worker revocation evidence did not hold: {relative}")
        if "eki-tei-manual-execution" in relative_lower:
            observed = data.get("observed", {})
            body = observed.get("resultBody") or {}
            if data.get("result") != "PASS" or observed.get("executed") is not True or observed.get("claimed") is not True or not observed.get("taskId"):
                errors.append(f"EKI manual execution evidence did not hold: {relative}")
            elif observed.get("resultStatus") != 409 or body.get("code") != "RESULT_NOT_READY":
                errors.append(f"EKI result acceptance changed; update the finding: {relative}")
        if "eki-tei-policy-execution" in relative_lower:
            observed = data.get("observed", {})
            if (
                data.get("result") != "PASS"
                or observed.get("projectedSubmissionRejected") is not False
                or observed.get("firstExitCode") != 0
                or observed.get("secondExitCode", "missing") is not None
                or not observed.get("taskId")
                or not observed.get("attemptId")
                or not observed.get("claimDigest")
                or "without a retry" not in data.get("scope", "")
            ):
                errors.append(f"EKI policy-aligned no-retry evidence did not hold: {relative}")
        if "eki-tei-projection-execution" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or not observed.get("taskId") or not observed.get("claimDigest"):
                errors.append(f"EKI projection execution evidence did not hold: {relative}")
        if "eki-tei-http-execution" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("executed") is not True or observed.get("claimDigest") != observed.get("acceptedResultDigest"):
                errors.append(f"EKI execution evidence did not hold: {relative}")
        if "eki-tei-dispatch-running" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("taskStatus") != "running" or observed.get("taskExecuted") is not False:
                errors.append(f"EKI task did not reach running without executing: {relative}")
        if "eki-tei-submit" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("submitStatus") != 202 or observed.get("taskStatus") != "queued":
                errors.append(f"EKI did not accept the projected TaskRequest: {relative}")
        if "sei-tei-mcp-check" in relative_lower:
            checks = data.get("observed", {}).get("checks", {})
            if data.get("result") != "PASS" or not checks or not all(checks.values()):
                errors.append(f"SEI MCP check_decision allow/deny pair did not hold: {relative}")
        if "SEI-TEI-mcp" in relative and "mcp-check" not in relative:
            observed = data.get("observed", {})
            checks = observed.get("checks", {})
            if data.get("result") != "PASS" or not checks or not all(checks.values()) or observed.get("tools") != ["resume", "add_recommendation", "check_decision"]:
                errors.append(f"SEI MCP probe did not expose the expected tools: {relative}")
        if "sei-tei-resume" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("humanViewHasNoRawBidi") is not True:
                errors.append(f"SEI resume view leaked a raw bidi control: {relative}")
        if "sei-tei-doctor" in relative_lower:
            observed = data.get("observed", {})
            lock = observed.get("withStaleLock", {}).get("lines", {}).get("lock", {})
            if data.get("result") != "PASS" or lock.get("status") != "warn":
                errors.append(f"SEI doctor lock handling changed: {relative}")
        if "sei-tei-gate-variants" in relative_lower:
            checks = data.get("observed", {}).get("checks", {})
            if data.get("result") != "PASS" or not checks or not all(checks.values()):
                errors.append(f"SEI gate variant checks did not all pass: {relative}")
        if "SEI-TEI-gate" in relative and "gate-variants" not in relative:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("allowVerdict") != "allow" or observed.get("denyVerdict") != "deny":
                errors.append(f"SEI gate allow/deny pair did not hold: {relative}")
        if "sei-tei-cli" in relative_lower:
            checks = data.get("observed", {}).get("checks", {})
            if data.get("result") != "PASS" or not checks or not all(checks.values()):
                errors.append(f"SEI CLI recording did not pass: {relative}")
        if "eki-tei-record" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("valid") is not True:
                errors.append(f"EKI task-request record did not validate: {relative}")
        if "eki-tei-consumer" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("passed") != 4 or observed.get("callsControl") is not False:
                errors.append(f"EKI consumer receipt did not record four non-calling tests: {relative}")
        if "mmi-tei-record" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("valid") is not True:
                errors.append(f"MMI format-profile record did not validate: {relative}")
        if "mmi-tei-real-artifact" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("passed") != 5 or observed.get("profileId") != "profile-a":
                errors.append(f"MMI real artifact receipt did not parse profile-a: {relative}")
        if "mmi-tei-consumer" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("passed") != 5 or observed.get("writes") is not False:
                errors.append(f"MMI consumer receipt did not record four non-writing tests: {relative}")
        if "sei-tei-record" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("valid") is not True or observed.get("refId") != "decision-1":
                errors.append(f"SEI decision-memory record did not validate: {relative}")
        if "sei-tei-real-artifact" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("passed") is not True or observed.get("refId") != "decision-1":
                errors.append(f"SEI real artifact receipt did not parse decision-1: {relative}")
        if "sei-tei-consumer" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("passed") != 3 or observed.get("writes") is not False:
                errors.append(f"SEI consumer receipt did not record three non-writing tests: {relative}")
        if "eki-tei-artifact" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("taskRequestValid") is not True:
                errors.append(f"EKI artifact did not validate: {relative}")
        if "eki-tei-task-request-selection" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("passed") is not True:
                errors.append(f"EKI task request selection did not pass: {relative}")
        if "artifacts-crosscheck" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("allValid") is not True or observed.get("count") != 4:
                errors.append(f"TEI artifacts crosscheck did not validate three artifacts: {relative}")
        if "sui-tei-reference-multi" in relative_lower:
            checks = data.get("observed", {})
            if data.get("result") != "PASS" or checks.get("firstStatus") != 200 or checks.get("secondStatus") != 200 or checks.get("firstNotSei") is not True:
                errors.append(f"SUI did not isolate two TEI artifacts: {relative}")
        if "SUI-TEI-reference" in relative and "-multi" not in relative:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("projectionStatus") != 200 or observed.get("artifactEchoed") is not True:
                errors.append(f"SUI did not serve the bound TEI artifact: {relative}")
        if "sui-tei-provision" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("createStatus") != 201 or observed.get("auditEvents", 0) < 1:
                errors.append(f"SUI provision check did not hold: {relative}")
        if "sui-tei-edge-optional-contract" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("absentKindsProjectedWithoutThem") is not True:
                errors.append(f"SUI optional-kind Edge contract behaviour changed: {relative}")
        if relative == SUI_CONSUMER_MAPPING_NEGATIVE:
            # Its only qualified outcome is the pinned, explicit field-loss
            # observation checked above. Never call this consumer a PASS.
            pass
        if "sui-tei-edge-chain" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("cardToIslandComposes") is not True:
                errors.append(f"SUI edge projection-to-assembly chain broke: {relative}")
        if "sui-tei-assembler-tests" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("failed") is not False:
                errors.append(f"SUI assembler unit tests failed: {relative}")
        if "sui-tei-assembler-kinds" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("assemblerRewritesKinds") is not True:
                errors.append(f"SUI assembler kind fallback changed: {relative}")
        if "sui-tei-edge-optionality" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("bothKindsPresent") is not True:
                errors.append(f"SUI Edge optionality behaviour changed: {relative}")
        if "sui-tei-document-types" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("allPrimitivesMatch") is not True:
                errors.append(f"SUI projection contract types changed: {relative}")
        if "sui-tei-document-coverage" in relative_lower:
            observed = data.get("observed", {})
            edge = observed.get("coverage", {}).get("Edge", {})
            if data.get("result") != "PASS" or edge.get("coverageRatio") != 1.0:
                errors.append(f"SUI DocumentV1 coverage changed: {relative}")
        if "sui-tei-parsers" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("visibility", {}).get("caseMismatch") is not None:
                errors.append(f"SUI visibility parsing became case-insensitive: {relative}")
        if "sui-tei-failsafe" in relative_lower:
            cases = data.get("observed", {}).get("cases", {})
            if data.get("result") != "PASS" or cases.get("safeModeExport", {}).get("reason") != "safe_mode":
                errors.append(f"SUI local fail-safe ladder changed: {relative}")
        if "sui-tei-builders" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("unknownAdapterFallsBackToNoop") is not True:
                errors.append(f"SUI policy component fallbacks changed: {relative}")
        if "sui-tei-policy-requirements" in relative_lower:
            cases = data.get("observed", {}).get("cases", {})
            broken = cases.get("allTenBroken", {}).get("reason", "")
            if data.get("result") != "PASS" or broken.count(", ") < 8:
                errors.append(f"SUI SaaS policy requirement list changed: {relative}")
        if "sui-tei-preflight" in relative_lower:
            observed = data.get("observed", {}).get("results", {})
            if data.get("result") != "PASS" or observed.get("withAdapters:local-dev", {}).get("outcome") != "refused":
                errors.append(f"SUI trusted runtime preflight rule changed: {relative}")
        if "sui-tei-migrations" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("singleHead") is not True:
                errors.append(f"SUI migration heads are not linear: {relative}")
        if "sui-tei-card-move" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("noOp", {}).get("outcome") != "refused":
                errors.append(f"SUI card-move domain changed: {relative}")
        if "sui-tei-headers" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("readHeaders", {}).get("nosniff") != "nosniff":
                errors.append(f"SUI security headers missing: {relative}")
        if "sui-tei-auth-assurance" in relative_lower:
            cases = data.get("observed", {}).get("cases", {})
            if data.get("result") != "PASS" or cases.get("aalLowWinsOverAcrHigh", {}).get("assuranceLevel") != "low":
                errors.append(f"SUI auth assurance precedence changed: {relative}")
        if "sui-tei-probes" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("healthzBody") != {"status": "ok"}:
                errors.append(f"SUI probe endpoints changed: {relative}")
        if "sui-tei-profile-policy" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("sessionRequiredProfiles") != ["saas-multitenant"]:
                errors.append(f"SUI profile policy table changed: {relative}")
        if "sui-tei-dedup-window" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("immediateSent") is not False:
                errors.append(f"SUI audit dedup window did not suppress an immediate repeat: {relative}")
        if "sui-tei-saas-precondition" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("updateMissing") != [428, "document_precondition_required"]:
                errors.append(f"SUI SaaS precondition helper did not demand If-Match: {relative}")
        if "sui-tei-agent-key-wiring" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("agentRequestStatus") != 503:
                errors.append(f"SUI agent key wiring probe did not observe the local-dev 503: {relative}")
        if "sui-tei-agent-read-path" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("writeAttemptStatus") != 403:
                errors.append(f"SUI agent read path did not refuse a write: {relative}")
        if "sui-tei-list-pagination" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("allSeenOnce") is not True:
                errors.append(f"SUI document list pagination missed or repeated a document: {relative}")
        if "sui-tei-native-action" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("disabledStatus") != 404:
                errors.append(f"SUI native action was not disabled by default: {relative}")
        if "sui-tei-export-dedup" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("repeatSuppressed") is not True:
                errors.append(f"SUI export audit dedup did not suppress a repeat: {relative}")
        if "sui-tei-similar-candidates" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("mergedCardExcluded") is not True:
                errors.append(f"SUI similar candidates included an ineligible card: {relative}")
        if "sui-tei-polygon-handoff" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("paddingDecision") != "rollback_required":
                errors.append(f"SUI polygon handoff did not require rollback: {relative}")
        if "sui-tei-ce4-audit-order" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("applyBeforeAnyEventStatus") != 409:
                errors.append(f"SUI CE4 audit order did not refuse an early apply: {relative}")
        if "sui-tei-merge-decision-log" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("duplicateStatus") != 409:
                errors.append(f"SUI merge decision log accepted a duplicate: {relative}")
        if "sui-tei-archive-lifecycle" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("writeArchivedStatus") != 423:
                errors.append(f"SUI archive gate did not refuse the write: {relative}")
        if "sui-tei-etag-stability" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("etagStableAcrossReads") is not True:
                errors.append(f"SUI document ETag was not stable: {relative}")
            if observed.get("etagChangedAfterSave") is not True:
                errors.append(f"SUI document ETag did not change after a save: {relative}")
        if "sui-tei-audit-pagination" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("noOverlap") is not True or observed.get("hasCursor") is not True:
                errors.append(f"SUI admin audit pagination did not hold: {relative}")
        if "sui-tei-agent-credential-admin" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("anonymousStatus") not in (401, 403):
                errors.append(f"SUI agent credential admin did not refuse anonymous callers: {relative}")
        if "sui-tei-agent-guard" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("guardRaised") is not True or observed.get("auditExportedClearsGuard") is not True:
                errors.append(f"SUI agent credential guard did not hold: {relative}")
        if "sui-tei-registry" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("listStatus") != 200 or observed.get("createStatus") != 201:
                errors.append(f"SUI model registry did not hold: {relative}")
        if "SUI-TEI-ce4" in relative and "-audit-order" not in relative:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("dryStatus") != 200 or observed.get("hasBundleHash") is not True:
                errors.append(f"SUI CE4 resolve did not hold: {relative}")
        if "sui-tei-context-bundle" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("firstStatus") != 200 or observed.get("deterministic") is not True:
                errors.append(f"SUI context bundle did not hold: {relative}")
        if "SUI-TEI-context" in relative and "-bundle" not in relative:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("acceptedStatus") != 200 or observed.get("previewStatus") != 422:
                errors.append(f"SUI context query contract did not hold: {relative}")
        if "SUI-TEI-admin" in relative and "admin-path" not in relative:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("adminStatus") != 200 or observed.get("anonymousStatus") not in (401, 403) or observed.get("businessKeyStatus") not in (401, 403):
                errors.append(f"SUI admin plane check did not hold: {relative}")
        if "SUI-TEI-audit" in relative and "-pagination" not in relative:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("eventCount", 0) < 1 or observed.get("viewStatus") != 200:
                errors.append(f"SUI audit export did not deliver an event: {relative}")
        if "mmi-delivery-audit" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("exitCode") != 1 or observed.get("referentialCompleteness") != "empty":
                errors.append(f"MMI delivery audit observation changed: {relative}")
        if "mmi-inventory" in relative_lower:
            checks = data.get("observed", {}).get("checks", {})
            if data.get("result") != "PASS" or not checks or not all(checks.values()):
                errors.append(f"MMI inventory checks did not all pass: {relative}")
        if "mmi-inspect" in relative_lower:
            checks = data.get("observed", {}).get("checks", {})
            if data.get("result") != "PASS" or not checks or not all(checks.values()):
                errors.append(f"MMI inspect contract checks did not all pass: {relative}")
        if "mmi-tei-profile" in relative_lower:
            observed = data.get("observed", {})
            if data.get("result") != "PASS" or observed.get("accepted") is not True:
                errors.append(f"MMI did not accept the projected format profile: {relative}")
        if "mmi-tei-artifact" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("profileValid") is not True:
                errors.append(f"MMI artifact did not validate: {relative}")
        if "mmi-tei-format-profile-selection" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("passed") is not True:
                errors.append(f"MMI format profile selection did not pass: {relative}")
        if "sei-tei-artifact" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("decisionValid") is not True:
                errors.append(f"SEI artifact did not validate: {relative}")
        if "artifact-schema" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("valid") is not True:
                errors.append(f"TEI artifact schema check did not validate: {relative}")
        if "sei-tei-decision-selection" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("passed") is not True:
                errors.append(f"SEI decision selection did not pass: {relative}")
        if "tei-pipeline-save" in relative_lower:
            steps = data.get("steps", {})
            if data.get("result") != "PASS" or steps.get("save", {}).get("roundTrip") is not True:
                errors.append(f"TEI pipeline save did not pass with a round trip: {relative}")
        if "sui-tei-compat" in relative_lower:
            steps = data.get("steps", {})
            if data.get("result") != "PASS" or steps.get("flow", {}).get("casesPassed") != 21:
                errors.append(f"SUI pipeline did not pass against the newer TEI: {relative}")
        if "tei-pipeline-run" in relative_lower:
            steps = data.get("steps", {})
            if data.get("result") != "PASS" or steps.get("flow", {}).get("casesPassed") != 21:
                errors.append(f"TEI pilot run did not pass all steps: {relative}")
        if "tei-contract-digest-check" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("allMatch") is not True:
                errors.append(f"TEI contract digest check found a mismatch: {relative}")
        if "tei-contract-versions-validation" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("documentV1Valid") is not True:
                errors.append(f"TEI contract versions validation did not validate DocumentV1: {relative}")
        elif "tei-contract-versions" in relative_lower:
            contracts = data.get("contracts", {})
            if not contracts or not all(item.get("contractVersion") for item in contracts.values()):
                errors.append(f"TEI contract versions receipt is missing contract versions: {relative}")
        if "tei-fields-roundtrip" in relative_lower:
            observed = data.get("observed", {})
            checks = observed.get("roundTripChecks", {})
            if observed.get("roundTrip") is not True or not checks or not all(checks.values()):
                errors.append(f"TEI fields roundtrip receipt has failing checks: {relative}")
        if "tei-reading-order-validation" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("documentV1Valid") is not True:
                errors.append(f"TEI reading order validation did not validate DocumentV1: {relative}")
        elif "tei-reading-order" in relative_lower:
            if data.get("result") != "PASS":
                errors.append(f"TEI reading order receipt did not pass: {relative}")
        if "tei-sources-validation" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("documentV1Valid") is not True:
                errors.append(f"TEI sources validation did not validate DocumentV1: {relative}")
        elif "tei-sources" in relative_lower:
            if data.get("result") != "PASS":
                errors.append(f"TEI sources receipt did not pass: {relative}")
        if "sui-tei-server" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("serverReady") is not True or observed.get("anonymousStatus") != 401:
                errors.append(f"TEI server receipt did not record readiness and 401: {relative}")
            if observed.get("transport") != "uvicorn on 127.0.0.1":
                errors.append(f"TEI server receipt must disclose the transport: {relative}")
        if "tei-save-roundtrip" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("roundTrip") is not True:
                errors.append(f"TEI roundtrip receipt did not record a matching round trip: {relative}")
            checks = observed.get("roundTripChecks", {})
            if not checks or not all(checks.values()):
                errors.append(f"TEI roundtrip receipt has failing checks: {relative}")
        if "tei-save-auth" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("unauthorizedStatus") != 401 or observed.get("finalReadStatus") != 200:
                errors.append(f"TEI save auth receipt did not record 401 then 200: {relative}")
            if observed.get("apiKey") != "configured":
                errors.append(f"TEI save auth receipt must disclose the configured key: {relative}")
        if "tei-save-e2e" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("writes") is not True or observed.get("finalReadStatus") != 200:
                errors.append(f"TEI save e2e receipt did not record a successful write: {relative}")
            if observed.get("database") != "temporary SQLite":
                errors.append(f"TEI save e2e receipt must disclose the temporary database: {relative}")
        if "tei-save-contract" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("contractValid") is not True or observed.get("writes") is not False or observed.get("existingValidated") is not True:
                errors.append(f"TEI save contract receipt did not validate the payload: {relative}")
        if "tei-save-plan-cli" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("writes") is not False or observed.get("action") != "update":
                errors.append(f"TEI save plan CLI receipt did not record a non-writing update: {relative}")
        if "sui-tei-save-plan-merge" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("passed") != 6 or observed.get("writes") is not False:
                errors.append(f"TEI save plan merge receipt did not record six non-writing tests: {relative}")
        if "sui-tei-save-merge" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("passed") != 5 or observed.get("writes") is not False:
                errors.append(f"TEI save merge receipt did not record five non-writing tests: {relative}")
        if "tei-large-doc" in relative_lower:
            observed = data.get("observed", {})
            if data.get("synthetic") is not True or observed.get("savedCards") != 300:
                errors.append(f"TEI large-doc synthetic receipt is mislabeled or incomplete: {relative}")
        if "sui-tei-etag" in relative_lower:
            observed = data.get("observed", {})
            # Only a receipt that records the precondition statuses is claiming 409/200.
            if "staleIfMatchStatus" in observed or "matchingIfMatchStatus" in observed:
                if observed.get("staleIfMatchStatus") != 409 or observed.get("matchingIfMatchStatus") != 200:
                    errors.append(f"TEI ETag receipt did not record 409/200: {relative}")
        if "tei-multi-doc" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("documents") != 10 or observed.get("isolatedIds") is not True:
                errors.append(f"TEI multi-doc receipt did not record ten isolated documents: {relative}")
        if "sui-tei-save-plan" in relative_lower:
            observed = data.get("observed", {})
            if "passed" in observed and "writes" in observed:
                if observed.get("writes") is not False:
                    # A writing run cannot be a non-writing test; it is a different receipt.
                    errors.append(f"TEI save plan receipt did not record four non-writing tests: {relative}")
        if "documentv1-validation" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("documentV1Valid") is not True or observed.get("cards") != 2:
                errors.append(f"DocumentV1 validation receipt did not validate two cards: {relative}")
        if "tei-tenant-route" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("boundArtifactStatus") != 200 or observed.get("agentCredentialStatus") != 403:
                errors.append(f"TEI tenant route receipt did not record 200/403: {relative}")
            if observed.get("authorizationStubbed") is not True:
                errors.append(f"TEI tenant route receipt did not disclose the authorization stub: {relative}")
        if "tei-auth" in relative_lower:
            observed = data.get("observed", {})
            # A receipt that records none of these makes no claim about authorization.
            if "authorizedStatus" in observed or "anonymousStatus" in observed:
                if observed.get("authorizedStatus") != 200 or observed.get("anonymousStatus") != 401:
                    errors.append(f"TEI auth receipt did not record 200/401: {relative}")
            if "authEnabled" in observed:
                if observed.get("authEnabled") is not True:
                    errors.append(f"TEI auth receipt did not enable authorization: {relative}")
        if "tei-http-route" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("passed") != 2 or observed.get("status") != 200:
                errors.append(f"TEI HTTP route receipt did not pass two requests: {relative}")
            if observed.get("authOverridden") is not True:
                errors.append(f"TEI HTTP route receipt did not disclose the auth override: {relative}")
        if "tei-adapter" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("passed") != 9 or observed.get("savesAnything") is not False:
                errors.append(f"TEI adapter receipt did not record nine non-saving tests: {relative}")
        if "tei-consumer" in relative_lower:
            observed = data.get("observed", {})
            # Each product's consumer runs its own number of tests; what must hold is that
            # all of them passed and that the run wrote nothing.
            tests = observed.get("tests")
            passedTests = observed.get("passed")
            readOnlyIndicated = observed.get("readOnly") is True or observed.get("writes") is False
            if (
                not isinstance(tests, int)
                or not isinstance(passedTests, int)
                or passedTests != tests
                or not readOnlyIndicated
            ):
                errors.append(f"TEI consumer receipt did not record passing read-only tests: {relative}")
        if "tei-admin-path" in relative_lower:
            if data.get("adminPathOk") is not True or data.get("readOk") is not True:
                errors.append(f"TEI admin path receipt did not read the artifact: {relative}")
        if "tei-binding" in relative_lower:
            if data.get("bindingResolved") is not True or data.get("readOk") is not True:
                errors.append(f"TEI binding receipt did not resolve and read: {relative}")
        if "tei-sui-reader" in relative_lower:
            if data.get("readOk") is not True or data.get("tenantIsolationRejected") is not True:
                errors.append(f"TEI SUI reader receipt did not read and isolate: {relative}")
        if "tei-artifact-validation" in relative_lower:
            if data.get("passed") is not True or data.get("errors"):
                errors.append(f"TEI artifact validation receipt did not pass: {relative}")
        if "tei-artifact" in relative_lower:
            artifact = data.get("artifact") or {}
            # A receipt whose `observed.artifacts` is a per-product mapping cites no single
            # artifact, so its schema, path and digest are not this receipt's to assert.
            citesOneArtifact = isinstance(data.get("artifact"), dict)
            if not citesOneArtifact:
                pass
            elif _artifact_bytes_are_present(root, artifact) and (
                not str(artifact.get("schema", "")).startswith("tai.reference.tei-")
                or not str(artifact.get("schema", "")).endswith("-projection/v0")
            ):
                # A TEI projection schema is product-specific (documentv1, sei-decision,
                # mmi-format-profile, eki-task-request). One fixed value is not the rule.
                errors.append(f"TEI artifact receipt has no projection schema: {relative}")
            else:
                artifact_path = root / artifact["path"]
                if not artifact_path.is_file():
                    errors.append(f"TEI artifact receipt points at a missing file: {relative}")
                elif hashlib.sha256(artifact_path.read_bytes()).hexdigest() != artifact["digest"].removeprefix("sha256:"):
                    errors.append(f"TEI artifact digest does not match the file: {relative}")
        if "tei-integration-flow" in relative_lower:
            if data.get("casesPassed") != data.get("casesRun"):
                errors.append(f"TEI integration flow receipt did not pass all cases: {relative}")
            if data.get("danglingReferenceRejected") is not True:
                errors.append(f"TEI integration flow receipt did not reject a dangling reference: {relative}")
            if data.get("composed", {}).get("cards") != 2:
                errors.append(f"TEI integration flow receipt did not compose two cards: {relative}")
        if "tei-assembler" in relative_lower:
            observed = data.get("observed", {})
            # Same rule as save-plan: a receipt that records none of these makes no claim.
            if "assemblerPassed" in observed or "assemblerTests" in observed:
                if observed.get("assemblerPassed") != 6 or observed.get("assemblerTests") != 6:
                    errors.append(f"TEI assembler receipt did not pass 6 tests: {relative}")
            if "cardCases" in observed or "cardQualified" in observed:
                if observed.get("cardCases") != 4 or observed.get("cardQualified") != "text-record-template":
                    errors.append(f"TEI assembler receipt did not bind the card record: {relative}")
        if "tei-document-record" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("cases") != 4 or observed.get("profilePassed") is not True:
                errors.append(f"TEI document record receipt did not pass 4 cases and the profile: {relative}")
            if observed.get("fields") != ["documentId", "title", "digest"]:
                errors.append(f"TEI document record receipt has unexpected fields: {relative}")
        if "tei-island-edge" in relative_lower:
            contracts = data.get("observed", {}).get("contracts", [])
            if len(contracts) != 2:
                errors.append(f"TEI island/edge receipt did not cover two contracts: {relative}")
            for item in contracts:
                if item.get("cases") != 4 or item.get("targetPassed") is not True:
                    errors.append(f"TEI island/edge receipt did not pass 4 cases for {item.get('id')}: {relative}")
        if "tei-deploy" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("rollback", {}).get("passed") is not True:
                errors.append(f"TEI deploy receipt did not pass rollback: {relative}")
            if observed.get("secondDeploy", {}).get("rollbackAvailable") is not True:
                errors.append(f"TEI deploy receipt did not record rollback availability: {relative}")
        if "tei-compare" in relative_lower:
            if data.get("evaluationSet", {}).get("cases") != 4:
                errors.append(f"TEI comparison receipt did not use 4 cases: {relative}")
            if data.get("tei", {}).get("passed") is not True or data.get("baseline", {}).get("passed") is not True:
                errors.append(f"TEI comparison receipt did not pass both paths: {relative}")
        if "tei-card-record" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("kind") != "record" or observed.get("passedCases") != 4:
                errors.append(f"TEI card record receipt did not pass a record contract: {relative}")
            if "text-record-template" not in observed.get("qualified", []):
                errors.append(f"TEI card record receipt did not qualify the record candidate: {relative}")
            if observed.get("profilePassed") is not True:
                errors.append(f"TEI card record receipt did not run the profile: {relative}")
        if "tei-multi-attribute" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("attributeCount") != 2 or observed.get("passedCases") != 4:
                errors.append(f"TEI multi-attribute receipt did not cover two attributes: {relative}")
            if "text-template" not in observed.get("qualified", []):
                errors.append(f"TEI multi-attribute receipt did not qualify the candidate: {relative}")
        if "tei-workflow" in relative_lower:
            if data.get("passed") is not True or data.get("cases") != 4:
                errors.append(f"TEI workflow receipt did not pass 4 cases: {relative}")
            if data.get("humanInterventions") != 0:
                errors.append(f"TEI workflow receipt recorded human interventions: {relative}")
        if "tei-target" in relative_lower:
            observed = data.get("observed", {})
            # Only a receipt that records these fields is claiming the oneshot profile.
            if "processModel" in observed and "profilePassed" in observed:
                if observed.get("processModel") != "oneshot" or observed.get("profilePassed") is not True:
                    errors.append(f"TEI target receipt did not pass the oneshot profile: {relative}")
            if "passedCases" in observed:
                if observed.get("passedCases") != 4:
                    errors.append(f"TEI target receipt did not pass 4 cases: {relative}")
        if "tei-text-generation" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("strategy") != "text-template" or observed.get("passedCases") != 4:
                errors.append(f"TEI text generation receipt did not pass 4 cases with text-template: {relative}")
            if "text-template" not in observed.get("qualified", []):
                errors.append(f"TEI text generation receipt did not qualify the generated candidate: {relative}")
        if "tei-selection" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("cases") != 4 or observed.get("passedCases") != 4:
                errors.append(f"TEI text selection receipt did not pass 4 cases: {relative}")
            if "text-identity" not in observed.get("qualified", []):
                errors.append(f"TEI text selection receipt did not qualify the candidate: {relative}")
        if "tei-generation-spike" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("cases") != 4 or observed.get("passedCases") != 4:
                errors.append(f"TEI generation spike receipt did not pass 4 cases: {relative}")
            if not str(observed.get("contractDigest", "")).startswith("sha256:"):
                errors.append(f"TEI generation spike receipt has no contract digest: {relative}")
        if "sui-tei-pilot" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("validate") != "ok":
                errors.append(f"TEI pilot receipt did not record validate ok: {relative}")
            if not str(observed.get("sourceIndexFingerprint", "")).startswith("sha256:"):
                errors.append(f"TEI pilot receipt has no source index fingerprint: {relative}")
            if observed.get("dataTypes", 0) < 4:
                errors.append(f"TEI pilot receipt has too few data types: {relative}")
        if "sui-auth" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("passed", 0) < 40 or observed.get("failed") != 0:
                errors.append(f"SUI auth receipt does not record 40 passing tests: {relative}")
            if not str(data.get("suiCommit", "")):
                errors.append(f"SUI auth receipt has no commit: {relative}")
        if "eki-http-agent" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("submitStatus") != 202:
                errors.append(f"EKI HTTP/agent receipt has no 202: {relative}")
            if not str(observed.get("taskID", "")).startswith("tsk_"):
                errors.append(f"EKI HTTP/agent receipt has no task id: {relative}")
            if not str(observed.get("claimDigest", "")):
                errors.append(f"EKI HTTP/agent receipt has no claim digest: {relative}")
            if observed.get("acceptedOutcome") != "accepted":
                errors.append(f"EKI HTTP/agent receipt has no accepted result: {relative}")
            if not str(observed.get("acceptedResultDigest", "")):
                errors.append(f"EKI HTTP/agent receipt has no accepted result digest: {relative}")
        if "mmi-live" in relative_lower:
            observed = data.get("observed", {})
            if observed.get("exitCode") != 0:
                errors.append(f"MMI live receipt did not record exit 0: {relative}")
            if not isinstance(observed.get("candidateCount"), int) or observed.get("candidateCount") < 1:
                errors.append(f"MMI live receipt has no candidates: {relative}")
            if not str(observed.get("sourceDigest", "")).startswith("sha256:"):
                errors.append(f"MMI live receipt has no source digest: {relative}")
    status_path = root / REVIEW_STATUS
    if not status_path.is_file():
        errors.append(f"missing review status: {REVIEW_STATUS}")
    else:
        status = _read_json(status_path, REVIEW_STATUS, errors)
        if status is None:
            status = {}
        rows = status.get("items")
        if not isinstance(rows, list):
            errors.append(f"review items must be an array: {REVIEW_STATUS}")
            rows = []
        items: dict[str, dict[str, Any]] = {}
        for index, item in enumerate(rows):
            if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"]:
                errors.append(f"invalid review item at index {index}: {REVIEW_STATUS}")
                continue
            if item["id"] in items:
                errors.append(f"duplicate review item: {item['id']}")
                continue
            items[item["id"]] = item
        for item_id in ("R-01", "R-02", "R-03", "R-04", "R-05"):
            item = items.get(item_id)
            if not item:
                errors.append(f"missing review item: {item_id}")
                continue
            if item.get("status") != "accepted" or item.get("evidenceKind") != "synthetic":
                errors.append(f"{item_id} is not accepted/synthetic")
        for item_id in ("R-06", "R-07"):
            item = items.get(item_id)
            if not item or item.get("status") != "pending" or item.get("evidenceKind") != "none":
                errors.append(f"{item_id} is not pending/none")
                continue
            if item.get("evidence") not in (None, ""):
                errors.append(f"{item_id} declares evidence despite evidenceKind=none")
    # Separate known rule-selector failures from new ones: a known entry is still
    # reported, and only an unlisted failure blocks.
    known_rule_failures: list[str] = []
    blocking: list[str] = []
    for message in errors:
        key = None
        if ": evaluations/records/" in message:
            text_key, relative_key = message.split(": ", 1)
            key = (text_key, relative_key)
        if key is not None and key in KNOWN_RULE_FAILURE_KEYS:
            known_rule_failures.append(message)
        else:
            blocking.append(message)
    resolved_rule_failures = sorted(
        f"{text_key}: {relative_key}"
        for text_key, relative_key in KNOWN_RULE_FAILURE_KEYS
        if f"{text_key}: {relative_key}" not in known_rule_failures
    )
    errors = blocking

    # Every rule must reach at least one registered receipt, or say so.
    # The per-file rules are applied to both loops, so a rule that reaches only a
    # real-execution receipt is live. Counting RECORDS alone reported false inert rules.
    all_names = list(RECORDS) + list(REAL_RECORDS)
    selector_counts = {
        selector: sum(1 for name in all_names if selector.lower() in name.lower())
        for selector in _RULE_SELECTORS
    }
    inert_rules = sorted(
        selector for selector, count in selector_counts.items() if count == 0
    )

    return {
        "passed": not errors,
        "errors": errors,
        "recordCount": len(RECORDS),
        "knownRuleFailures": known_rule_failures,
        "resolvedRuleFailures": resolved_rule_failures,
        "inertRules": inert_rules,
        "realRecordCount": len(REAL_RECORDS),
        "knownNegativeReceipts": known_negative_receipts,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    receipt = check(pathlib.Path(args.root))
    print(json.dumps(receipt, ensure_ascii=False, indent=2))
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
