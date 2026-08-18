from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

from server_recette_contract import (  # noqa: E402
    CANONICAL_LAYERS,
    TAG_LAYERS,
    add_retry,
    close_event,
    derive_attempt_status,
    derive_case_status,
    derive_event_status,
    mark_finished,
    scaffold,
    scaffold_tag_results,
    validate,
)
from server_recette_report import SHEET_ORDER, build_report  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"
CAPTURED_AT = "2026-08-18T10:01:00+00:00"


def _load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _evidence(
    evidence_id: str,
    kind: str,
    *,
    attempt_id: str,
    request_id: str | None = None,
    occurrence_id: str | None = None,
    tag_id: str | None = None,
    source: str = "GTM Server Preview",
):
    return {
        "evidence_id": evidence_id,
        "kind": kind,
        "source": source,
        "capture_mode": "deterministic" if source == "Deterministic Validator" else "direct",
        "captured_at": CAPTURED_AT,
        "server_container_id": "GTM-SERVER1",
        "connection_epoch": 1,
        "attempt_id": attempt_id,
        "request_id": request_id,
        "occurrence_id": occurrence_id,
        "tag_id": tag_id,
        "preview_surface": "Deterministic scan"
        if source == "Deterministic Validator"
        else "Summary",
        "description": f"Sanitized evidence for {kind}",
        "details": {},
    }


def _comparison(requirement: dict, actual_value, evidence_id: str):
    return {
        "field_path": requirement["expected_path"],
        "expected_anchor": {
            "source": requirement["source"],
            "requirement_id": requirement["requirement_id"],
            "source_path": requirement["source_path"],
            "target_path": requirement["expected_path"],
            "transform": "identity",
        },
        "expected_state": requirement["expected_state"],
        "expected_value": requirement["expected_value"],
        "expected_type": requirement["expected_type"],
        "actual_state": "value",
        "actual_value": actual_value,
        "actual_type": requirement["expected_type"],
        "status": "PASS",
        "evidence_ids": [evidence_id],
    }


def make_pass_run():
    data = scaffold(_load("server_preview_spec.json"))
    for event in data["events"]:
        for case in event["cases"]:
            tag_id = f"TAG-{event['event_id']}-GA4"
            inventory_evidence = f"EVD-{case['case_id']}-INVENTORY"
            case["tag_inventory"] = [
                {
                    "tag_id": tag_id,
                    "tag_name": f"GA4 - {event['event_name']}",
                    "container_id": "GTM-SERVER1",
                    "category": "analytics",
                    "template_type": "Google Analytics: GA4",
                    "vendor_family": "ga4",
                    "delivery": "outgoing_http",
                    "destination_id": "G-TEST123",
                    "scope_status": "IN_SCOPE",
                    "scope_reason": "Default analytics scope",
                    "evidence_ids": [inventory_evidence],
                }
            ]
            case["tag_inventory_complete"] = True
            data["evidence"].append(
                _evidence(
                    inventory_evidence,
                    "tag_inventory",
                    attempt_id=case["attempts"][0]["attempt_id"],
                    tag_id=tag_id,
                )
            )
    data = scaffold_tag_results(data)

    for event_number, event in enumerate(data["events"], start=1):
        requirement = event["requirements"][0]
        for case in event["cases"]:
            attempt = case["attempts"][0]
            attempt_id = attempt["attempt_id"]
            request_id = f"REQ-{event_number:03d}"
            occurrence_id = f"OCC-{event_number:03d}"
            request_evidence = f"EVD-{request_id}"
            occurrence_evidence = f"EVD-{occurrence_id}"
            before = event_number * 10
            attempt["execution_status"] = "EXECUTED"
            attempt["completion_signal"] = "Source action completed"
            attempt["request_window"] = {
                "connection_epoch": 1,
                "before_request_index": before,
                "after_request_index": before + 1,
                "preview_healthy": True,
                "settled": True,
                "settlement_reason": "Expected request and outgoing calls settled",
                "observed_request_count": 1,
            }
            attempt["requests"] = [
                {
                    "request_id": request_id,
                    "connection_epoch": 1,
                    "request_index": before + 1,
                    "method": "POST",
                    "path": "/g/collect",
                    "claim_state": "claimed",
                    "claimed_client_id": "CLIENT-GA4",
                    "child_occurrence_ids": [occurrence_id],
                    "evidence_ids": [request_evidence],
                }
            ]
            attempt["occurrences"] = [
                {
                    "occurrence_id": occurrence_id,
                    "request_id": request_id,
                    "child_event_index": 1,
                    "event_name": event["event_name"],
                    "classification": "expected",
                    "status": "PASS",
                    "reason": "Expected generated event occurred once",
                    "evidence_ids": [occurrence_evidence],
                }
            ]
            data["evidence"].append(
                _evidence(
                    request_evidence,
                    "incoming_http_request",
                    attempt_id=attempt_id,
                    request_id=request_id,
                )
            )
            data["evidence"].append(
                _evidence(
                    occurrence_evidence,
                    "generated_event",
                    attempt_id=attempt_id,
                    request_id=request_id,
                    occurrence_id=occurrence_id,
                )
            )

            for row in attempt["layer_results"]:
                evidence_id = f"EVD-{attempt_id}-{row['layer']}"
                source = (
                    "Deterministic Validator"
                    if row["layer"] == "sensitive_data_scan"
                    else "GTM Server Preview"
                )
                data["evidence"].append(
                    _evidence(
                        evidence_id,
                        row["layer"],
                        attempt_id=attempt_id,
                        request_id=request_id,
                        occurrence_id=occurrence_id,
                        source=source,
                    )
                )
                row["evidence_ids"] = [evidence_id]
                if row["applicability"] == "CONDITIONAL":
                    if row["layer"] in {
                        "outgoing_http_request_when_applicable",
                        "outgoing_http_response_when_applicable",
                    }:
                        row["predicate_result"] = True
                        row["status"] = "PASS"
                        row["reason"] = "Expected outbound request and response observed"
                    else:
                        row["predicate_result"] = False
                        row["status"] = "NOT_APPLICABLE"
                        row["reason"] = "Predicate false for this case"
                else:
                    row["status"] = "PASS"
                    row["reason"] = "Exact server Preview layer verified"
                if row["layer"] == requirement["target_layer"]:
                    actual = requirement["expected_value"]
                    row["comparisons"] = [_comparison(requirement, actual, evidence_id)]

            for row in attempt["tag_results"]:
                evidence_id = f"EVD-{attempt_id}-{row['tag_id']}-{row['layer']}"
                data["evidence"].append(
                    _evidence(
                        evidence_id,
                        row["layer"],
                        attempt_id=attempt_id,
                        request_id=request_id,
                        occurrence_id=occurrence_id,
                        tag_id=row["tag_id"],
                    )
                )
                row["evidence_ids"] = [evidence_id]
                if row["applicability"] == "CONDITIONAL":
                    if row["layer"] in {
                        "outgoing_http_request_when_applicable",
                        "outgoing_http_response_when_applicable",
                    }:
                        row["predicate_result"] = True
                        row["status"] = "PASS"
                        row["reason"] = "Tag-bound outbound evidence matched"
                    else:
                        row["predicate_result"] = False
                        row["status"] = "NOT_APPLICABLE"
                        row["reason"] = "Predicate false for this tag"
                else:
                    row["status"] = "PASS"
                    row["reason"] = "Exact tag-bound layer verified"
            attempt["reason"] = "All server layers passed"
            attempt["retest"] = ""

    for event in list(data["events"]):
        data, _ = close_event(data, event["event_id"])
    return mark_finished(data)


class ContractTests(unittest.TestCase):
    def test_valid_server_run_closes_and_validates(self):
        data = make_pass_run()
        self.assertEqual([], validate(data, final=True))
        self.assertEqual("FINISHED", data["run"]["status"])
        self.assertEqual(["PASS", "PASS"], [event["status"] for event in data["events"]])

    def test_missing_canonical_layer_is_rejected(self):
        data = make_pass_run()
        data["events"][0]["cases"][0]["attempts"][0]["layer_results"].pop()
        errors = validate(data, final=True)
        self.assertTrue(any("canonical layer matrix" in error for error in errors))

    def test_missing_tag_row_is_rejected(self):
        data = make_pass_run()
        data["events"][0]["cases"][0]["attempts"][0]["tag_results"].pop()
        errors = validate(data, final=True)
        self.assertTrue(any("per-tag matrix" in error for error in errors))

    def test_absent_request_cannot_be_mislabelled_as_server_fail(self):
        data = make_pass_run()
        event = data["events"][0]
        case = event["cases"][0]
        case["stimulus"]["source_proof"] = "source_action_completed"
        attempt = case["attempts"][0]
        attempt["requests"] = []
        attempt["occurrences"] = []
        window = attempt["request_window"]
        window["after_request_index"] = window["before_request_index"]
        window["observed_request_count"] = 0
        incoming = next(
            row for row in attempt["layer_results"] if row["layer"] == "incoming_http_request"
        )
        incoming["status"] = "FAIL"
        attempt["status"] = derive_attempt_status(attempt)
        case["status"] = derive_case_status(case)
        event["status"] = derive_event_status(event)
        errors = validate(data, final=True)
        self.assertTrue(
            any("absent request requires incoming_http_request=BLOCKED" in e for e in errors)
        )

    def test_bundled_request_preserves_two_child_events(self):
        data = make_pass_run()
        capture = _load("bundled_preview_capture.json")
        event = data["events"][0]
        case = event["cases"][0]
        attempt = case["attempts"][0]
        old_request_id = attempt["requests"][0]["request_id"]
        old_occurrence_id = attempt["occurrences"][0]["occurrence_id"]
        attempt["requests"] = [capture["request"]]
        attempt["occurrences"] = capture["occurrences"]
        attempt["request_window"]["before_request_index"] = 20
        attempt["request_window"]["after_request_index"] = 21
        for item in data["evidence"]:
            if item.get("request_id") == old_request_id:
                item["request_id"] = "REQ-BUNDLE-001"
            if item.get("occurrence_id") == old_occurrence_id:
                item["occurrence_id"] = "OCC-BUNDLE-PAGE"
        data["evidence"].extend(
            [
                _evidence(
                    "EVD-BUNDLE-REQUEST",
                    "incoming_http_request",
                    attempt_id=attempt["attempt_id"],
                    request_id="REQ-BUNDLE-001",
                ),
                _evidence(
                    "EVD-BUNDLE-PAGE",
                    "generated_event",
                    attempt_id=attempt["attempt_id"],
                    request_id="REQ-BUNDLE-001",
                    occurrence_id="OCC-BUNDLE-PAGE",
                ),
                _evidence(
                    "EVD-BUNDLE-SCROLL",
                    "generated_event",
                    attempt_id=attempt["attempt_id"],
                    request_id="REQ-BUNDLE-001",
                    occurrence_id="OCC-BUNDLE-SCROLL",
                ),
            ]
        )
        errors = validate(data, final=True)
        self.assertEqual([], errors)
        self.assertEqual(2, len(attempt["occurrences"]))

    def test_unclaimed_request_cannot_keep_runtime_layers_passed(self):
        data = make_pass_run()
        event = data["events"][0]
        attempt = event["cases"][0]["attempts"][0]
        attempt["requests"][0]["claim_state"] = "unclaimed"
        attempt["requests"][0]["claimed_client_id"] = None
        errors = validate(data, final=True)
        self.assertTrue(any("wholly unclaimed request window" in error for error in errors))
        self.assertTrue(
            any("unclaimed requests cannot own generated event" in error for error in errors)
        )

    def test_outgoing_response_cannot_pass_before_request(self):
        data = make_pass_run()
        event = data["events"][0]
        case = event["cases"][0]
        attempt = case["attempts"][0]
        outgoing = next(
            row
            for row in attempt["layer_results"]
            if row["layer"] == "outgoing_http_request_when_applicable"
        )
        outgoing["status"] = "FAIL"
        outgoing["reason"] = "Expected request missing"
        attempt["status"] = derive_attempt_status(attempt)
        case["status"] = derive_case_status(case)
        event["status"] = derive_event_status(event)
        errors = validate(data, final=True)
        self.assertTrue(
            any("response cannot PASS before outgoing request" in error for error in errors)
        )

    def test_false_conditional_predicate_requires_not_applicable(self):
        data = make_pass_run()
        consent = next(
            row
            for row in data["events"][0]["cases"][0]["attempts"][0]["layer_results"]
            if row["layer"] == "consent_when_applicable"
        )
        consent["predicate_result"] = False
        consent["status"] = "PASS"
        errors = validate(data, final=True)
        self.assertTrue(any("false predicate requires NOT_APPLICABLE" in error for error in errors))

    def test_consent_branch_can_be_certified_when_predicate_is_true(self):
        data = make_pass_run()
        attempt = data["events"][0]["cases"][0]["attempts"][0]
        for row in [*attempt["layer_results"], *attempt["tag_results"]]:
            if row["layer"] == "consent_when_applicable":
                row["predicate_result"] = True
                row["status"] = "PASS"
                row["reason"] = "Consent values and consent-aware tag behaviour matched"
        attempt["status"] = derive_attempt_status(attempt)
        case = data["events"][0]["cases"][0]
        case["status"] = derive_case_status(case)
        data["events"][0]["status"] = derive_event_status(data["events"][0])
        self.assertEqual([], validate(data, final=True))

    def test_cross_tag_evidence_is_rejected(self):
        data = make_pass_run()
        row = data["events"][0]["cases"][0]["attempts"][0]["tag_results"][0]
        evidence_id = row["evidence_ids"][0]
        evidence = next(item for item in data["evidence"] if item["evidence_id"] == evidence_id)
        evidence["tag_id"] = "TAG-OTHER"
        errors = validate(data, final=True)
        self.assertTrue(any("cross-tag evidence" in error for error in errors))

    def test_retry_keeps_prior_attempt_and_creates_fresh_matrix(self):
        working = scaffold(_load("server_preview_spec.json"))
        case = working["events"][0]["cases"][0]
        case["tag_inventory"] = [
            {
                "tag_id": "TAG-GA4",
                "tag_name": "GA4 - page_view",
                "container_id": "GTM-SERVER1",
                "scope_status": "IN_SCOPE",
                "delivery": "outgoing_http",
            }
        ]
        for event in working["events"]:
            for candidate in event["cases"]:
                candidate["tag_inventory_complete"] = True
        working = scaffold_tag_results(working)
        retained = working["events"][0]["cases"][0]["attempts"][0]
        retained["execution_status"] = "BLOCKED"
        for row in retained["layer_results"]:
            row["status"] = "BLOCKED"
        for row in retained["tag_results"]:
            row["status"] = "BLOCKED"
        retained["status"] = "BLOCKED"
        original_id = retained["attempt_id"]
        updated = add_retry(working, case["case_id"], "CASE-PAGE-HOME-A2", original_id)
        updated_case = updated["events"][0]["cases"][0]
        self.assertEqual(2, len(updated_case["attempts"]))
        self.assertEqual(original_id, updated_case["attempts"][1]["retry_of_attempt_id"])
        self.assertEqual(len(TAG_LAYERS), len(updated_case["attempts"][1]["tag_results"]))

    def test_requirement_must_remain_linked_to_a_layer(self):
        data = make_pass_run()
        event = data["events"][0]
        for case in event["cases"]:
            for attempt in case["attempts"]:
                for row in attempt["layer_results"]:
                    row["requirement_ids"] = []
                for row in attempt["tag_results"]:
                    row["requirement_ids"] = []
        errors = validate(data, final=True)
        self.assertTrue(any("requirements are not linked to layers" in error for error in errors))

    def test_duplicate_occurrence_rolls_up_to_fail(self):
        data = make_pass_run()
        event = data["events"][0]
        case = event["cases"][0]
        attempt = case["attempts"][0]
        duplicate = copy.deepcopy(attempt["occurrences"][0])
        duplicate["occurrence_id"] = "OCC-DUPLICATE"
        duplicate["child_event_index"] = 2
        duplicate["classification"] = "duplicate"
        duplicate["status"] = "FAIL"
        duplicate["reason"] = "Unexpected second generated event"
        duplicate["evidence_ids"] = ["EVD-OCC-DUPLICATE"]
        attempt["occurrences"].append(duplicate)
        attempt["requests"][0]["child_occurrence_ids"].append("OCC-DUPLICATE")
        data["evidence"].append(
            _evidence(
                "EVD-OCC-DUPLICATE",
                "generated_event",
                attempt_id=attempt["attempt_id"],
                request_id=attempt["requests"][0]["request_id"],
                occurrence_id="OCC-DUPLICATE",
            )
        )
        attempt["status"] = derive_attempt_status(attempt)
        case["status"] = derive_case_status(case)
        event["status"] = derive_event_status(event)
        event["anomaly_flags"] = ["duplicate"]
        event["primary_outcome"] = "CASE-PAGE-HOME / occurrence duplicate"
        event["reason"] = "Duplicate generated event"
        self.assertEqual("FAIL", event["status"])
        self.assertEqual([], validate(data, final=True))

    def test_raw_personal_value_is_rejected(self):
        data = make_pass_run()
        data["evidence"][0]["description"] = "Observed person@example.test"
        errors = validate(data, final=True)
        self.assertTrue(any("raw email-like value" in error for error in errors))

    def test_scope_cannot_claim_end_to_end(self):
        data = make_pass_run()
        data["run"]["certification_scope"] = "end_to_end"
        errors = validate(data, final=True)
        self.assertTrue(any("server_container_preview_only" in error for error in errors))

    def test_layer_and_tag_contracts_are_stable(self):
        self.assertEqual(21, len(CANONICAL_LAYERS))
        self.assertEqual(11, len(TAG_LAYERS))
        self.assertEqual(len(CANONICAL_LAYERS), len(set(CANONICAL_LAYERS)))
        self.assertEqual(len(TAG_LAYERS), len(set(TAG_LAYERS)))


class WorkbookTests(unittest.TestCase):
    def test_strict_workbook_reloads_with_all_sheets_and_no_formulas(self):
        data = make_pass_run()
        data["events"][0]["reason"] = "=unsafe-looking literal"
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "server-recette.xlsx"
            build_report(data, output, strict=True)
            workbook = load_workbook(output, data_only=False)
            self.assertEqual(list(SHEET_ORDER), workbook.sheetnames)
            self.assertEqual("'=unsafe-looking literal", workbook["Summary"]["H2"].value)
            self.assertFalse(
                any(
                    cell.data_type == "f"
                    for worksheet in workbook.worksheets
                    for row in worksheet.iter_rows()
                    for cell in row
                )
            )

    def test_oversized_structured_text_is_split_without_truncation(self):
        data = make_pass_run()
        data["events"][0]["reason"] = "x" * 70000
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "long-server-recette.xlsx"
            build_report(data, output, strict=True)
            workbook = load_workbook(output, data_only=False)
            summary = workbook["Summary"]
            parts = [summary.cell(row, 8).value for row in range(2, summary.max_row + 1)]
            self.assertTrue(parts[0].startswith("[part 1/3]"))
            self.assertTrue(parts[2].startswith("[part 3/3]"))
            self.assertTrue(all(len(value) <= 32767 for value in parts if isinstance(value, str)))


class CliTests(unittest.TestCase):
    def test_init_validate_and_pending_close_guard(self):
        cli = SCRIPT_DIR / "server_recette.py"
        with tempfile.TemporaryDirectory() as directory:
            working = Path(directory) / "working.json"
            initialized = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(cli),
                    "init",
                    str(FIXTURES / "server_preview_spec.json"),
                    str(working),
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(0, initialized.returncode, initialized.stderr)
            checked = subprocess.run(
                [sys.executable, "-B", str(cli), "validate", str(working)],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(0, checked.returncode, checked.stderr)
            closed = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(cli),
                    "close-event",
                    str(working),
                    "--event-id",
                    "EV-001",
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(0, closed.returncode)
            self.assertIn("Cannot close event", closed.stderr)


if __name__ == "__main__":
    unittest.main()
