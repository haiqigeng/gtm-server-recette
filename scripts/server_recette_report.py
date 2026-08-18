from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Iterable
from contextlib import suppress
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from server_recette_contract import CERTIFICATION_SCOPE, validate

SHEET_ORDER = (
    "Summary",
    "Defects",
    "Requirements",
    "Cases",
    "Request Stream",
    "Event Data",
    "Layer Verdicts",
    "Tag Evidence",
    "Outgoing HTTP",
    "Consent & Transform",
    "Console & Privacy",
    "Blockers",
    "Evidence Catalogue",
    "Run Context",
)

MAX_CELL_LENGTH = 32767
CHUNK_LENGTH = 32000

HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
HEADER_FONT = Font(color="FFFFFF", bold=True)
STATUS_FILLS = {
    "PASS": PatternFill("solid", fgColor="C6EFCE"),
    "FAIL": PatternFill("solid", fgColor="FFC7CE"),
    "BLOCKED": PatternFill("solid", fgColor="F4B183"),
    "REVIEW": PatternFill("solid", fgColor="FFF2CC"),
    "NOT_TESTED": PatternFill("solid", fgColor="D9E1F2"),
    "NOT_APPLICABLE": PatternFill("solid", fgColor="E7E6E6"),
}


class ReportError(ValueError):
    """Raised when a report cannot meet its workbook contract."""


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _literal(value: Any) -> str | int | float | bool:
    if value is None:
        return ""
    if isinstance(value, bool | int | float):
        return value
    value = _json(value) if isinstance(value, (dict, list, tuple)) else str(value)
    if value.startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def _parts(value: Any) -> list[str | int | float | bool]:
    normalized = _literal(value)
    if not isinstance(normalized, str) or len(normalized) <= MAX_CELL_LENGTH:
        return [normalized]
    raw_parts = [
        normalized[index : index + CHUNK_LENGTH]
        for index in range(0, len(normalized), CHUNK_LENGTH)
    ]
    total = len(raw_parts)
    return [f"[part {index + 1}/{total}] {part}" for index, part in enumerate(raw_parts)]


def _write_table(
    worksheet,
    headers: tuple[str, ...],
    rows: Iterable[tuple[Any, ...]],
    *,
    widths: dict[str, float] | None = None,
) -> None:
    worksheet.append(headers)
    for cell in worksheet[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(vertical="top", wrap_text=True)

    physical_rows = 0
    for logical_row in rows:
        if len(logical_row) != len(headers):
            raise ReportError(f"{worksheet.title}: row/header width mismatch")
        split_cells = [_parts(value) for value in logical_row]
        part_count = max(len(parts) for parts in split_cells)
        for part_index in range(part_count):
            rendered = []
            for parts in split_cells:
                if len(parts) == 1:
                    rendered.append(parts[0])
                else:
                    rendered.append(parts[part_index] if part_index < len(parts) else "")
            worksheet.append(rendered)
            physical_rows += 1

    worksheet.freeze_panes = "A2"
    last_column = get_column_letter(len(headers))
    worksheet.auto_filter.ref = f"A1:{last_column}{max(1, physical_rows + 1)}"
    worksheet.sheet_view.showGridLines = False
    for row in worksheet.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    status_columns = [index + 1 for index, header in enumerate(headers) if header == "Status"]
    for column in status_columns:
        for row_number in range(2, worksheet.max_row + 1):
            cell = worksheet.cell(row_number, column)
            if cell.value in STATUS_FILLS:
                cell.fill = STATUS_FILLS[cell.value]
                cell.font = Font(bold=True)
    for index, header in enumerate(headers, start=1):
        requested = (widths or {}).get(header)
        worksheet.column_dimensions[get_column_letter(index)].width = requested or min(
            50, max(12, len(header) + 2)
        )


def _iter_context(data: dict[str, Any]):
    for event in data.get("events", []):
        for case in event.get("cases", []):
            for attempt in case.get("attempts", []):
                yield event, case, attempt


def _safe_comparison(comparison: dict[str, Any]) -> tuple[Any, Any]:
    if comparison.get("redacted") is True:
        marker = f"[{comparison.get('redaction_category', 'REDACTED')}]"
        return marker, comparison.get("comparison_basis", marker)
    expected = {
        "state": comparison.get("expected_state"),
        "value": comparison.get("expected_value"),
        "type": comparison.get("expected_type"),
    }
    actual = {
        "state": comparison.get("actual_state"),
        "value": comparison.get("actual_value"),
        "type": comparison.get("actual_type"),
    }
    return expected, actual


def _summary_rows(data: dict[str, Any]):
    for event in data.get("events", []):
        cases = event.get("cases", [])
        executed = sum(1 for case in cases if case.get("status") not in {"PENDING", "NOT_TESTED"})
        retests: list[str] = []
        for case in cases:
            if case.get("status") not in {"PASS", "NOT_TESTED"}:
                final_id = case.get("final_attempt_id")
                final = next(
                    (
                        item
                        for item in case.get("attempts", [])
                        if item.get("attempt_id") == final_id
                    ),
                    None,
                )
                if final and final.get("retest"):
                    retests.append(f"{case.get('case_id')}: {final['retest']}")
        yield (
            event.get("plan_order"),
            event.get("event_name"),
            "server segment",
            event.get("status"),
            f"{executed}/{len(cases)}",
            event.get("primary_outcome"),
            event.get("anomaly_flags", []),
            event.get("reason"),
            retests,
            event.get("feedback_emitted_at"),
        )


def _defect_rows(data: dict[str, Any]):
    non_pass = {"FAIL", "BLOCKED", "REVIEW", "NOT_TESTED"}
    for event, case, attempt in _iter_context(data):
        for row in attempt.get("layer_results", []):
            if row.get("status") in non_pass:
                comparisons = row.get("comparisons", [])
                expected, actual = ("", "")
                if comparisons:
                    expected, actual = _safe_comparison(comparisons[0])
                yield (
                    event.get("plan_order"),
                    event.get("event_name"),
                    case.get("case_id"),
                    attempt.get("attempt_id"),
                    "",
                    row.get("layer"),
                    row.get("status"),
                    expected,
                    actual,
                    row.get("reason"),
                    row.get("evidence_ids", []),
                    row.get("blocker_id"),
                    row.get("retest") or attempt.get("retest"),
                )
        for row in attempt.get("tag_results", []):
            if row.get("status") in non_pass:
                comparisons = row.get("comparisons", [])
                expected, actual = ("", "")
                if comparisons:
                    expected, actual = _safe_comparison(comparisons[0])
                yield (
                    event.get("plan_order"),
                    event.get("event_name"),
                    case.get("case_id"),
                    attempt.get("attempt_id"),
                    row.get("tag_name"),
                    row.get("layer"),
                    row.get("status"),
                    expected,
                    actual,
                    row.get("reason"),
                    row.get("evidence_ids", []),
                    row.get("blocker_id"),
                    row.get("retest") or attempt.get("retest"),
                )
        for occurrence in attempt.get("occurrences", []):
            if occurrence.get("status") in non_pass:
                yield (
                    event.get("plan_order"),
                    event.get("event_name"),
                    case.get("case_id"),
                    attempt.get("attempt_id"),
                    "",
                    f"occurrence:{occurrence.get('classification')}",
                    occurrence.get("status"),
                    "accepted occurrence rule",
                    occurrence.get("event_name"),
                    occurrence.get("reason"),
                    occurrence.get("evidence_ids", []),
                    "",
                    attempt.get("retest"),
                )


def _requirement_rows(data: dict[str, Any]):
    weight = {
        "FAIL": 50,
        "BLOCKED": 40,
        "REVIEW": 30,
        "PENDING": 20,
        "PASS": 10,
        "NOT_TESTED": 5,
        "NOT_APPLICABLE": 0,
    }
    for event in data.get("events", []):
        for requirement in event.get("requirements", []):
            requirement_id = requirement.get("requirement_id")
            result_rows = []
            for case in event.get("cases", []):
                final_id = case.get("final_attempt_id")
                final = next(
                    (
                        item
                        for item in case.get("attempts", [])
                        if item.get("attempt_id") == final_id
                    ),
                    None,
                )
                if not final:
                    continue
                result_rows.extend(
                    row
                    for row in [*final.get("layer_results", []), *final.get("tag_results", [])]
                    if requirement_id in row.get("requirement_ids", [])
                )
            raw_statuses = [row.get("status", "PENDING") for row in result_rows]
            statuses = [status for status in raw_statuses if status != "NOT_APPLICABLE"]
            if statuses:
                status = max(statuses, key=lambda item: weight.get(item, 100))
            elif raw_statuses:
                status = "NOT_APPLICABLE"
            else:
                status = "PENDING"
            expected = {
                "state": requirement.get("expected_state"),
                "value": requirement.get("expected_value"),
                "type": requirement.get("expected_type"),
            }
            yield (
                event.get("plan_order"),
                event.get("event_name"),
                requirement_id,
                requirement.get("source"),
                requirement.get("source_path"),
                requirement.get("target_layer"),
                requirement.get("target_scope", "case"),
                requirement.get("target_tag_id"),
                requirement.get("expected_path"),
                expected,
                status,
                [row.get("reason") for row in result_rows],
                [evidence_id for row in result_rows for evidence_id in row.get("evidence_ids", [])],
            )


def _case_rows(data: dict[str, Any]):
    for event, case, attempt in _iter_context(data):
        window = attempt.get("request_window", {})
        yield (
            event.get("plan_order"),
            event.get("event_name"),
            case.get("case_id"),
            attempt.get("attempt_id"),
            attempt.get("retry_of_attempt_id"),
            case.get("stimulus", {}).get("description"),
            case.get("stimulus", {}).get("source_proof"),
            case.get("material_variant", {}),
            attempt.get("execution_status"),
            attempt.get("completion_signal"),
            window.get("connection_epoch"),
            window.get("before_request_index"),
            window.get("after_request_index"),
            window.get("observed_request_count"),
            window.get("settled"),
            window.get("settlement_reason"),
            case.get("inventory_revision"),
            attempt.get("status"),
            attempt.get("reason"),
            attempt.get("retest"),
        )


def _request_rows(data: dict[str, Any]):
    for event, case, attempt in _iter_context(data):
        for request in attempt.get("requests", []):
            yield (
                event.get("plan_order"),
                event.get("event_name"),
                case.get("case_id"),
                attempt.get("attempt_id"),
                "incoming_request",
                request.get("request_id"),
                "",
                request.get("connection_epoch"),
                request.get("request_index"),
                "",
                request.get("method"),
                request.get("path"),
                request.get("claim_state"),
                request.get("claimed_client_id"),
                "",
                "",
                request.get("evidence_ids", []),
            )
        for occurrence in attempt.get("occurrences", []):
            yield (
                event.get("plan_order"),
                event.get("event_name"),
                case.get("case_id"),
                attempt.get("attempt_id"),
                "generated_event",
                occurrence.get("request_id"),
                occurrence.get("occurrence_id"),
                attempt.get("request_window", {}).get("connection_epoch"),
                "",
                occurrence.get("child_event_index"),
                "",
                "",
                "",
                "",
                occurrence.get("event_name"),
                f"{occurrence.get('classification')} / {occurrence.get('status')}",
                occurrence.get("evidence_ids", []),
            )


def _comparison_rows(data: dict[str, Any]):
    for event, case, attempt in _iter_context(data):
        combined = [("case", "", row) for row in attempt.get("layer_results", [])]
        combined.extend(
            ("tag", row.get("tag_name", ""), row) for row in attempt.get("tag_results", [])
        )
        for level, tag_name, row in combined:
            if row.get("layer") not in {
                "generated_event",
                "event_data",
                "transformation_when_applicable",
            }:
                continue
            for comparison in row.get("comparisons", []):
                expected, actual = _safe_comparison(comparison)
                yield (
                    event.get("plan_order"),
                    event.get("event_name"),
                    case.get("case_id"),
                    attempt.get("attempt_id"),
                    level,
                    tag_name,
                    row.get("layer"),
                    comparison.get("field_path"),
                    comparison.get("expected_anchor"),
                    expected,
                    actual,
                    comparison.get("status"),
                    comparison.get("evidence_ids", []),
                )


def _layer_rows(data: dict[str, Any]):
    for event, case, attempt in _iter_context(data):
        for row in attempt.get("layer_results", []):
            yield (
                event.get("plan_order"),
                event.get("event_name"),
                case.get("case_id"),
                attempt.get("attempt_id"),
                "case",
                "",
                row.get("layer"),
                row.get("applicability"),
                row.get("predicate"),
                row.get("predicate_result"),
                row.get("status"),
                row.get("reason"),
                row.get("evidence_ids", []),
                row.get("blocker_id"),
                row.get("retest"),
            )
        for row in attempt.get("tag_results", []):
            yield (
                event.get("plan_order"),
                event.get("event_name"),
                case.get("case_id"),
                attempt.get("attempt_id"),
                "tag",
                row.get("tag_name"),
                row.get("layer"),
                row.get("applicability"),
                row.get("predicate"),
                row.get("predicate_result"),
                row.get("status"),
                row.get("reason"),
                row.get("evidence_ids", []),
                row.get("blocker_id"),
                row.get("retest"),
            )


def _tag_rows(data: dict[str, Any]):
    for event in data.get("events", []):
        for case in event.get("cases", []):
            for tag in case.get("tag_inventory", []):
                yield (
                    event.get("plan_order"),
                    event.get("event_name"),
                    case.get("case_id"),
                    tag.get("tag_id"),
                    tag.get("tag_name"),
                    tag.get("category"),
                    tag.get("template_type"),
                    tag.get("vendor_family"),
                    tag.get("delivery"),
                    tag.get("destination_id"),
                    tag.get("scope_status"),
                    tag.get("scope_reason"),
                    tag.get("evidence_ids", []),
                )


def _evidence_rows(data: dict[str, Any], kinds: set[str] | None = None):
    for item in data.get("evidence", []):
        if kinds is not None and item.get("kind") not in kinds:
            continue
        yield (
            item.get("evidence_id"),
            item.get("kind"),
            item.get("source"),
            item.get("capture_mode"),
            item.get("captured_at"),
            item.get("server_container_id"),
            item.get("connection_epoch"),
            item.get("attempt_id"),
            item.get("request_id"),
            item.get("occurrence_id"),
            item.get("tag_id"),
            item.get("preview_surface"),
            item.get("description"),
            item.get("details", {}),
        )


def build_report(data: dict[str, Any], output_path: str | Path, *, strict: bool = True) -> Path:
    if strict:
        errors = validate(data, final=True)
        if errors:
            raise ReportError("Strict validation failed:\n- " + "\n- ".join(errors))
    if data.get("run", {}).get("certification_scope") != CERTIFICATION_SCOPE:
        raise ReportError("Report certification scope is not server-container Preview only")

    workbook = Workbook()
    workbook.remove(workbook.active)
    for title in SHEET_ORDER:
        workbook.create_sheet(title)
    workbook.properties.title = data.get("run", {}).get("title", "GTM Server Recette")
    workbook.properties.subject = "GTM Server Preview-only acceptance results"

    _write_table(
        workbook["Summary"],
        (
            "Plan Order",
            "Event",
            "Certification",
            "Status",
            "Cases",
            "Primary Outcome",
            "Anomalies",
            "Reason",
            "Retest",
            "Feedback At",
        ),
        _summary_rows(data),
        widths={"Event": 24, "Primary Outcome": 36, "Reason": 50, "Retest": 60},
    )
    _write_table(
        workbook["Defects"],
        (
            "Plan Order",
            "Event",
            "Case ID",
            "Attempt ID",
            "Tag",
            "Layer",
            "Status",
            "Expected",
            "Observed",
            "Reason",
            "Evidence IDs",
            "Blocker ID",
            "Retest",
        ),
        _defect_rows(data),
        widths={"Reason": 50, "Retest": 60, "Expected": 40, "Observed": 40},
    )
    _write_table(
        workbook["Requirements"],
        (
            "Plan Order",
            "Event",
            "Requirement ID",
            "Source",
            "Source Path",
            "Target Layer",
            "Target Scope",
            "Target Tag ID",
            "Expected Path",
            "Expected",
            "Status",
            "Reasons",
            "Evidence IDs",
        ),
        _requirement_rows(data),
        widths={"Source Path": 35, "Expected": 50, "Reasons": 60, "Evidence IDs": 50},
    )
    _write_table(
        workbook["Cases"],
        (
            "Plan Order",
            "Event",
            "Case ID",
            "Attempt ID",
            "Retry Of",
            "Stimulus",
            "Source Proof",
            "Variant",
            "Execution",
            "Completion Signal",
            "Epoch",
            "Before Cursor",
            "After Cursor",
            "Request Count",
            "Settled",
            "Settlement Reason",
            "Inventory Revision",
            "Status",
            "Reason",
            "Retest",
        ),
        _case_rows(data),
        widths={"Stimulus": 45, "Completion Signal": 40, "Reason": 45, "Retest": 60},
    )
    _write_table(
        workbook["Request Stream"],
        (
            "Plan Order",
            "Planned Event",
            "Case ID",
            "Attempt ID",
            "Row Type",
            "Request ID",
            "Occurrence ID",
            "Epoch",
            "Request Index",
            "Child Index",
            "Method",
            "Path",
            "Claim State",
            "Claimed Client",
            "Generated Event",
            "Classification / Status",
            "Evidence IDs",
        ),
        _request_rows(data),
        widths={"Path": 45, "Classification / Status": 30},
    )
    _write_table(
        workbook["Event Data"],
        (
            "Plan Order",
            "Event",
            "Case ID",
            "Attempt ID",
            "Level",
            "Tag",
            "Layer",
            "Field Path",
            "Expected Anchor",
            "Expected",
            "Observed",
            "Status",
            "Evidence IDs",
        ),
        _comparison_rows(data),
        widths={"Expected Anchor": 50, "Expected": 45, "Observed": 45},
    )
    _write_table(
        workbook["Layer Verdicts"],
        (
            "Plan Order",
            "Event",
            "Case ID",
            "Attempt ID",
            "Level",
            "Tag",
            "Layer",
            "Applicability",
            "Predicate",
            "Predicate Result",
            "Status",
            "Reason",
            "Evidence IDs",
            "Blocker ID",
            "Retest",
        ),
        _layer_rows(data),
        widths={"Predicate": 50, "Reason": 50, "Retest": 55},
    )
    _write_table(
        workbook["Tag Evidence"],
        (
            "Plan Order",
            "Event",
            "Case ID",
            "Tag ID",
            "Tag Name",
            "Category",
            "Template",
            "Vendor",
            "Delivery",
            "Destination",
            "Scope",
            "Scope Reason",
            "Evidence IDs",
        ),
        _tag_rows(data),
        widths={"Tag Name": 35, "Scope Reason": 45},
    )
    evidence_headers = (
        "Evidence ID",
        "Kind",
        "Source",
        "Capture Mode",
        "Captured At",
        "Container",
        "Epoch",
        "Attempt ID",
        "Request ID",
        "Occurrence ID",
        "Tag ID",
        "Preview Surface",
        "Description",
        "Safe Details",
    )
    _write_table(
        workbook["Outgoing HTTP"],
        evidence_headers,
        _evidence_rows(data, {"outgoing_http_request", "outgoing_http_response"}),
        widths={"Description": 55, "Safe Details": 60},
    )
    consent_transform = []
    for row in _layer_rows(data):
        if row[6] in {"consent_when_applicable", "transformation_when_applicable"}:
            consent_transform.append(row)
    _write_table(
        workbook["Consent & Transform"],
        (
            "Plan Order",
            "Event",
            "Case ID",
            "Attempt ID",
            "Level",
            "Tag",
            "Layer",
            "Applicability",
            "Predicate",
            "Predicate Result",
            "Status",
            "Reason",
            "Evidence IDs",
            "Blocker ID",
            "Retest",
        ),
        consent_transform,
        widths={"Predicate": 50, "Reason": 55},
    )
    console_privacy = []
    for row in _layer_rows(data):
        if row[6] in {"console_error", "sensitive_data_scan"}:
            console_privacy.append(row)
    _write_table(
        workbook["Console & Privacy"],
        (
            "Plan Order",
            "Event",
            "Case ID",
            "Attempt ID",
            "Level",
            "Tag",
            "Layer",
            "Applicability",
            "Predicate",
            "Predicate Result",
            "Status",
            "Reason",
            "Evidence IDs",
            "Blocker ID",
            "Retest",
        ),
        console_privacy,
        widths={"Reason": 55},
    )
    _write_table(
        workbook["Blockers"],
        ("Blocker ID", "Event ID", "Case ID", "Attempt ID", "Reason", "Owner", "Retest"),
        (
            (
                item.get("blocker_id"),
                item.get("event_id"),
                item.get("case_id"),
                item.get("attempt_id"),
                item.get("reason"),
                item.get("owner"),
                item.get("retest"),
            )
            for item in data.get("blockers", [])
        ),
        widths={"Reason": 55, "Retest": 55},
    )
    _write_table(
        workbook["Evidence Catalogue"],
        evidence_headers,
        _evidence_rows(data),
        widths={"Description": 55, "Safe Details": 60},
    )
    run = data.get("run", {})
    _write_table(
        workbook["Run Context"],
        ("Field", "Value"),
        ((key, value) for key, value in run.items()),
        widths={"Field": 34, "Value": 80},
    )

    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".xlsx", dir=target.parent
    )
    os.close(descriptor)
    try:
        workbook.save(temporary_name)
        verify_report(temporary_name)
        os.replace(temporary_name, target)
    except Exception:
        with suppress(FileNotFoundError):
            os.unlink(temporary_name)
        raise
    return target


def verify_report(path: str | Path) -> None:
    workbook = load_workbook(path, data_only=False)
    if tuple(workbook.sheetnames) != SHEET_ORDER:
        raise ReportError("Workbook sheet order is invalid")
    for worksheet in workbook.worksheets:
        if worksheet.freeze_panes != "A2":
            raise ReportError(f"{worksheet.title}: header is not frozen")
        if not worksheet.auto_filter.ref:
            raise ReportError(f"{worksheet.title}: filter is missing")
        for row in worksheet.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and len(cell.value) > MAX_CELL_LENGTH:
                    raise ReportError(f"{worksheet.title}!{cell.coordinate}: oversized cell")
                if cell.data_type == "f":
                    raise ReportError(f"{worksheet.title}!{cell.coordinate}: formula is forbidden")
    summary = workbook["Summary"]
    certifications = [summary.cell(row, 3).value for row in range(2, summary.max_row + 1)]
    if any(value not in {None, "server segment"} for value in certifications):
        raise ReportError("Summary contains a non-server certification claim")
