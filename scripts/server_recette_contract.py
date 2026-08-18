from __future__ import annotations

import copy
import json
import os
import re
import tempfile
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SKILL_NAME = "gtm-server-recette"
SKILL_VERSION = "1.0.0"
SCHEMA_VERSION = 1
CERTIFICATION_SCOPE = "server_container_preview_only"

CANONICAL_LAYERS = (
    "request_boundary",
    "incoming_http_request",
    "client_claim",
    "generated_event",
    "event_data",
    "concerned_tag_inventory",
    "server_variable",
    "tag_configuration",
    "tag_firing",
    "tag_parameter",
    "outgoing_http_request_when_applicable",
    "outgoing_http_response_when_applicable",
    "console_error",
    "sensitive_data_scan",
    "transformation_when_applicable",
    "consent_when_applicable",
    "trigger_logic_when_applicable",
    "tag_sequence_when_applicable",
    "business_rules_when_declared",
    "regression_when_baseline_provided",
    "conditional_scenarios_when_applicable",
)

CONDITIONAL_LAYER_PREDICATES = {
    "outgoing_http_request_when_applicable": (
        "At least one in-scope tag is expected or observed to send an HTTP request"
    ),
    "outgoing_http_response_when_applicable": (
        "At least one outbound HTTP request is expected or observed"
    ),
    "transformation_when_applicable": (
        "A transformation is declared, configured, or observed for a concerned tag"
    ),
    "consent_when_applicable": (
        "Consent-bearing input or consent-dependent server behaviour applies"
    ),
    "trigger_logic_when_applicable": (
        "A conditional, unexpected, failed, or expected non-firing decision applies"
    ),
    "tag_sequence_when_applicable": (
        "A setup, teardown, or other tag sequencing dependency applies"
    ),
    "business_rules_when_declared": "An accepted business rule is declared",
    "regression_when_baseline_provided": "A prior accepted baseline is supplied",
    "conditional_scenarios_when_applicable": (
        "A material conditional, responsive, experiment, or personalized branch applies"
    ),
}

TAG_LAYERS = (
    "transformation_when_applicable",
    "server_variable",
    "tag_configuration",
    "tag_firing",
    "tag_parameter",
    "outgoing_http_request_when_applicable",
    "outgoing_http_response_when_applicable",
    "consent_when_applicable",
    "trigger_logic_when_applicable",
    "tag_sequence_when_applicable",
    "console_error",
)

TAG_CONDITIONAL_PREDICATES = {
    layer: CONDITIONAL_LAYER_PREDICATES[layer]
    for layer in TAG_LAYERS
    if layer in CONDITIONAL_LAYER_PREDICATES
}

TAG_SCOPES = {"analytics_only", "all_relevant_server_tags", "explicit_tag_set"}
SOURCE_PROOFS = {
    "unverified_upstream",
    "source_action_completed",
    "server_endpoint_dispatch",
    "observed_in_server_preview",
}
OCCURRENCE_CLASSES = {
    "expected",
    "companion",
    "duplicate",
    "premature",
    "delayed",
    "wrong_order",
    "wrong_context",
    "unplanned_relevant",
}
ANOMALY_CLASSES = OCCURRENCE_CLASSES - {"expected", "companion"}
ROW_STATUSES = {
    "PENDING",
    "PASS",
    "FAIL",
    "BLOCKED",
    "REVIEW",
    "NOT_TESTED",
    "NOT_APPLICABLE",
}
AGGREGATE_STATUSES = ROW_STATUSES - {"NOT_APPLICABLE"}
EXECUTION_STATUSES = {"PENDING", "EXECUTED", "BLOCKED", "NOT_TESTED"}
EVIDENCE_SOURCES = {
    "GTM Server Preview",
    "GTM read-only",
    "Deterministic Validator",
    "Source system",
    "Browser",
    "Analyst supplied",
}
CAPTURE_MODES = {"direct", "deterministic", "analyst_supplied"}
ANCHOR_SOURCES = {
    "tracking_plan",
    "explicit_acceptance_rule",
    "server_routing_specification",
    "vendor_parameter_specification",
    "deterministic_mapping",
}
VALUE_STATES = {
    "absent",
    "undefined",
    "null",
    "empty_string",
    "empty_array",
    "empty_object",
    "value",
}
JSON_TYPES = {"string", "number", "integer", "boolean", "array", "object", "null"}

_STATUS_WEIGHT = {
    "FAIL": 50,
    "BLOCKED": 40,
    "REVIEW": 30,
    "PENDING": 20,
    "PASS": 10,
    "NOT_TESTED": 5,
    "NOT_APPLICABLE": 0,
}

_FORBIDDEN_VALUE_KEYS = {
    "authorization",
    "cookie",
    "cookies",
    "set-cookie",
    "set_cookie",
    "password",
    "passwd",
    "secret",
    "access_token",
    "refresh_token",
    "preview_token",
    "debug_token",
    "x-gtm-server-preview",
    "user_agent",
    "ip_override",
    "client_ip",
    "ip_address",
    "user_id",
    "client_id",
}
_EMAIL_RE = re.compile(r"(?<![\w.+-])[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}(?![\w.-])", re.I)
_PHONE_RE = re.compile(r"(?<!\w)\+[1-9](?:[\s().-]*\d){7,15}(?!\w)")


class ContractError(ValueError):
    """Raised when a deterministic contract operation cannot proceed."""


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def load_json(path: str | Path) -> dict[str, Any]:
    with Path(path).open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ContractError("The JSON root must be an object")
    return value


def write_json_atomic(path: str | Path, value: dict[str, Any]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".tmp", dir=target.parent
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_name, target)
    except Exception:
        with suppress(FileNotFoundError):
            os.unlink(temporary_name)
        raise


def _row(layer: str, *, tag: bool = False) -> dict[str, Any]:
    predicates = TAG_CONDITIONAL_PREDICATES if tag else CONDITIONAL_LAYER_PREDICATES
    predicate = predicates.get(layer)
    return {
        "layer": layer,
        "applicability": "CONDITIONAL" if predicate else "MANDATORY",
        "predicate": predicate,
        "predicate_result": None,
        "status": "PENDING",
        "reason": "",
        "comparisons": [],
        "requirement_ids": [],
        "evidence_ids": [],
        "blocker_id": None,
        "retest": "",
    }


def new_attempt(attempt_id: str, retry_of_attempt_id: str | None = None) -> dict[str, Any]:
    return {
        "attempt_id": attempt_id,
        "retry_of_attempt_id": retry_of_attempt_id,
        "execution_status": "PENDING",
        "completion_signal": "",
        "request_window": {
            "connection_epoch": 1,
            "before_request_index": 0,
            "after_request_index": 0,
            "preview_healthy": False,
            "settled": False,
            "settlement_reason": "",
            "observed_request_count": 0,
        },
        "requests": [],
        "occurrences": [],
        "layer_results": [_row(layer) for layer in CANONICAL_LAYERS],
        "tag_results": [],
        "anomalies": [],
        "blocker_id": None,
        "retest": "",
        "status": "PENDING",
        "reason": "",
    }


def scaffold(specification: dict[str, Any]) -> dict[str, Any]:
    run_source = specification.get("run")
    events_source = specification.get("events")
    if not isinstance(run_source, dict):
        raise ContractError("specification.run must be an object")
    if not isinstance(events_source, list) or not events_source:
        raise ContractError("specification.events must be a non-empty array")

    required_run = (
        "run_id",
        "title",
        "environment",
        "server_container_id",
        "workspace",
        "server_container_url",
        "acceptance_source",
        "acceptance_scope",
    )
    missing = [name for name in required_run if not run_source.get(name)]
    if missing:
        raise ContractError(f"Missing run fields: {', '.join(missing)}")

    tag_scope = run_source.get("tag_scope", "analytics_only")
    if tag_scope not in TAG_SCOPES:
        raise ContractError(f"Unsupported tag_scope: {tag_scope}")

    plans = [event.get("plan_order") for event in events_source if isinstance(event, dict)]
    if plans != list(range(1, len(events_source) + 1)):
        raise ContractError("Events must be supplied once in contiguous plan_order starting at 1")

    events: list[dict[str, Any]] = []
    event_ids: set[str] = set()
    case_ids: set[str] = set()
    attempt_ids: set[str] = set()
    requirement_ids: set[str] = set()
    for source_event in events_source:
        if not isinstance(source_event, dict):
            raise ContractError("Every event specification must be an object")
        event_id = source_event.get("event_id")
        event_name = source_event.get("event_name")
        if not event_id or not event_name:
            raise ContractError("Every event requires event_id and event_name")
        if event_id in event_ids:
            raise ContractError(f"Duplicate event_id: {event_id}")
        event_ids.add(event_id)
        requirements = source_event.get("requirements")
        if not isinstance(requirements, list) or not requirements:
            raise ContractError(f"Event {event_id} requires at least one atomic requirement")
        for requirement in requirements:
            if not isinstance(requirement, dict) or not requirement.get("requirement_id"):
                raise ContractError(f"Event {event_id} has a requirement without requirement_id")
            requirement_id = requirement["requirement_id"]
            if requirement_id in requirement_ids:
                raise ContractError(f"Duplicate requirement_id: {requirement_id}")
            requirement_ids.add(requirement_id)
            if requirement.get("source") not in ANCHOR_SOURCES:
                raise ContractError(f"Requirement {requirement_id} has unsupported source")
            if requirement.get("target_layer") not in CANONICAL_LAYERS:
                raise ContractError(f"Requirement {requirement_id} has unsupported target_layer")
            if not requirement.get("source_path"):
                raise ContractError(f"Requirement {requirement_id} requires source_path")
        source_cases = source_event.get("cases")
        if not isinstance(source_cases, list) or not source_cases:
            raise ContractError(f"Event {event_id} requires at least one case")

        cases: list[dict[str, Any]] = []
        for source_case in source_cases:
            if not isinstance(source_case, dict):
                raise ContractError(f"Event {event_id} has a non-object case")
            case_id = source_case.get("case_id")
            stimulus = source_case.get("stimulus")
            if not case_id or not isinstance(stimulus, dict) or not stimulus.get("description"):
                raise ContractError(
                    f"Event {event_id} case requires case_id and stimulus.description"
                )
            if case_id in case_ids:
                raise ContractError(f"Duplicate case_id: {case_id}")
            case_ids.add(case_id)
            source_proof = stimulus.get("source_proof", "unverified_upstream")
            if source_proof not in SOURCE_PROOFS:
                raise ContractError(f"Unsupported source_proof for {case_id}: {source_proof}")
            attempt_id = source_case.get("attempt_id", f"{case_id}-A1")
            if attempt_id in attempt_ids:
                raise ContractError(f"Duplicate attempt_id: {attempt_id}")
            attempt_ids.add(attempt_id)
            stimulus_copy = copy.deepcopy(stimulus)
            stimulus_copy["source_proof"] = source_proof
            cases.append(
                {
                    "case_id": case_id,
                    "stimulus": stimulus_copy,
                    "material_variant": copy.deepcopy(source_case.get("material_variant", {})),
                    "tag_inventory": [],
                    "tag_inventory_complete": False,
                    "inventory_revision": 1,
                    "attempts": [new_attempt(attempt_id)],
                    "final_attempt_id": attempt_id,
                    "status": "PENDING",
                    "reason": "",
                }
            )

        for case in cases:
            for attempt in case["attempts"]:
                for row in attempt["layer_results"]:
                    row["requirement_ids"] = [
                        requirement["requirement_id"]
                        for requirement in requirements
                        if requirement.get("target_layer") == row["layer"]
                    ]

        events.append(
            {
                "event_id": event_id,
                "plan_order": source_event["plan_order"],
                "event_name": event_name,
                "source_coordinates": copy.deepcopy(source_event.get("source_coordinates", {})),
                "requirements": copy.deepcopy(requirements),
                "cases": cases,
                "status": "PENDING",
                "reason": "",
                "primary_outcome": "pending",
                "anomaly_flags": [],
                "feedback_emitted_at": None,
            }
        )

    run = copy.deepcopy(run_source)
    run.update(
        {
            "skill": SKILL_NAME,
            "skill_version": SKILL_VERSION,
            "certification_scope": CERTIFICATION_SCOPE,
            "tag_scope": tag_scope,
            "status": "PENDING",
            "started_at": run.get("started_at", utc_now()),
            "completed_at": None,
            "event_order": [event["event_id"] for event in events],
        }
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "run": run,
        "events": events,
        "evidence": [],
        "blockers": [],
        "privacy_findings": [],
    }


def find_event(data: dict[str, Any], event_id: str) -> dict[str, Any]:
    for event in data.get("events", []):
        if event.get("event_id") == event_id:
            return event
    raise ContractError(f"Unknown event_id: {event_id}")


def find_case(data: dict[str, Any], case_id: str) -> dict[str, Any]:
    for event in data.get("events", []):
        for case in event.get("cases", []):
            if case.get("case_id") == case_id:
                return case
    raise ContractError(f"Unknown case_id: {case_id}")


def add_retry(
    data: dict[str, Any], case_id: str, attempt_id: str, retry_of_attempt_id: str
) -> dict[str, Any]:
    updated = copy.deepcopy(data)
    case = find_case(updated, case_id)
    existing_ids = {
        attempt.get("attempt_id")
        for event in updated.get("events", [])
        for candidate in event.get("cases", [])
        for attempt in candidate.get("attempts", [])
    }
    if attempt_id in existing_ids:
        raise ContractError(f"Duplicate attempt_id: {attempt_id}")
    prior = next(
        (
            item
            for item in case.get("attempts", [])
            if item.get("attempt_id") == retry_of_attempt_id
        ),
        None,
    )
    if prior is None:
        raise ContractError(f"retry_of_attempt_id is not in case {case_id}")
    if prior.get("execution_status") != "BLOCKED" or derive_attempt_status(prior) != "BLOCKED":
        raise ContractError("A retry requires a fully retained BLOCKED prior attempt")
    case["attempts"].append(new_attempt(attempt_id, retry_of_attempt_id))
    case["final_attempt_id"] = attempt_id
    case["status"] = "PENDING"
    case["reason"] = ""
    for event in updated.get("events", []):
        if case in event.get("cases", []):
            event["status"] = "PENDING"
            event["feedback_emitted_at"] = None
            event["primary_outcome"] = "pending"
            event["anomaly_flags"] = []
            break
    return scaffold_tag_results(updated)


def scaffold_tag_results(data: dict[str, Any]) -> dict[str, Any]:
    updated = copy.deepcopy(data)
    for event in updated.get("events", []):
        for case in event.get("cases", []):
            if case.get("tag_inventory_complete") is not True:
                raise ContractError(
                    f"Case {case.get('case_id')} tag inventory must be complete before scaffolding"
                )
            inventory = case.get("tag_inventory", [])
            inventory_ids = [tag.get("tag_id") for tag in inventory if isinstance(tag, dict)]
            if None in inventory_ids or len(inventory_ids) != len(set(inventory_ids)):
                raise ContractError(
                    f"Case {case.get('case_id')} has missing or duplicate tag identities"
                )
            in_scope = {
                tag.get("tag_id"): tag for tag in inventory if tag.get("scope_status") == "IN_SCOPE"
            }
            for attempt in case.get("attempts", []):
                existing = {
                    (row.get("tag_id"), row.get("layer")): row
                    for row in attempt.get("tag_results", [])
                }
                unexpected = set(existing) - {
                    (tag_id, layer) for tag_id in in_scope for layer in TAG_LAYERS
                }
                if unexpected:
                    raise ContractError(
                        f"Attempt {attempt.get('attempt_id')} has tag rows outside frozen inventory: "
                        f"{sorted(unexpected)}"
                    )
                rows: list[dict[str, Any]] = []
                for tag_id, tag in in_scope.items():
                    for layer in TAG_LAYERS:
                        row = copy.deepcopy(existing.get((tag_id, layer), _row(layer, tag=True)))
                        row.update(
                            {
                                "tag_id": tag_id,
                                "tag_name": tag.get("tag_name", ""),
                                "container_id": tag.get(
                                    "container_id",
                                    updated.get("run", {}).get("server_container_id"),
                                ),
                            }
                        )
                        row["requirement_ids"] = [
                            requirement["requirement_id"]
                            for requirement in event.get("requirements", [])
                            if requirement.get("target_layer") == layer
                            and requirement.get("target_scope") == "tag"
                            and requirement.get("target_tag_id") in {None, "", tag_id}
                        ]
                        if layer in {
                            "outgoing_http_request_when_applicable",
                            "outgoing_http_response_when_applicable",
                        }:
                            delivery = tag.get("delivery", "unknown")
                            if delivery == "outgoing_http":
                                row["predicate_result"] = True
                            elif delivery == "local_only":
                                row["predicate_result"] = False
                        rows.append(row)
                attempt["tag_results"] = rows

                layer_map = {row["layer"]: row for row in attempt.get("layer_results", [])}
                outgoing = [tag.get("delivery", "unknown") for tag in in_scope.values()]
                if outgoing:
                    if "outgoing_http" in outgoing:
                        layer_map["outgoing_http_request_when_applicable"]["predicate_result"] = (
                            True
                        )
                        layer_map["outgoing_http_response_when_applicable"]["predicate_result"] = (
                            True
                        )
                    elif all(value == "local_only" for value in outgoing):
                        layer_map["outgoing_http_request_when_applicable"]["predicate_result"] = (
                            False
                        )
                        layer_map["outgoing_http_response_when_applicable"]["predicate_result"] = (
                            False
                        )
    return updated


def _worst_status(statuses: list[str]) -> str:
    usable = [status for status in statuses if status != "NOT_APPLICABLE"]
    if not usable:
        return "PASS"
    if all(status == "NOT_TESTED" for status in usable):
        return "NOT_TESTED"
    return max(usable, key=lambda status: _STATUS_WEIGHT.get(status, 100))


def derive_attempt_status(attempt: dict[str, Any]) -> str:
    if attempt.get("execution_status") == "NOT_TESTED":
        return "NOT_TESTED"
    statuses = [row.get("status", "PENDING") for row in attempt.get("layer_results", [])]
    statuses.extend(row.get("status", "PENDING") for row in attempt.get("tag_results", []))
    statuses.extend(item.get("status", "PENDING") for item in attempt.get("anomalies", []))
    statuses.extend(item.get("status", "PENDING") for item in attempt.get("occurrences", []))
    if attempt.get("execution_status") == "BLOCKED":
        statuses.append("BLOCKED")
    return _worst_status(statuses)


def derive_case_status(case: dict[str, Any]) -> str:
    attempts = case.get("attempts", [])
    final_id = case.get("final_attempt_id")
    final = next((attempt for attempt in attempts if attempt.get("attempt_id") == final_id), None)
    if final is None:
        return "PENDING"
    statuses = [derive_attempt_status(final)]
    for attempt in attempts:
        statuses.extend(item.get("status", "PENDING") for item in attempt.get("anomalies", []))
        statuses.extend(
            item.get("status", "PENDING")
            for item in attempt.get("occurrences", [])
            if item.get("classification") in ANOMALY_CLASSES
        )
    return _worst_status(statuses)


def derive_event_status(event: dict[str, Any]) -> str:
    return _worst_status([derive_case_status(case) for case in event.get("cases", [])])


def _iter_leaf_values(value: Any, path: str = "$"):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from _iter_leaf_values(child, f"{path}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from _iter_leaf_values(child, f"{path}[{index}]")
    else:
        yield path, value


def privacy_issues(data: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    for path, value in _iter_leaf_values(data):
        key = path.rsplit(".", 1)[-1].lower()
        if (
            key in _FORBIDDEN_VALUE_KEYS
            and value not in (None, "", "[REDACTED]")
            and not (isinstance(value, str) and value.startswith(("[REDACTED:", "[HASHED:")))
        ):
            issues.append(f"{path}: forbidden raw sensitive field")
        if isinstance(value, str) and "[REDACTED:" not in value:
            if _EMAIL_RE.search(value):
                issues.append(f"{path}: raw email-like value")
            if _PHONE_RE.search(value):
                issues.append(f"{path}: raw phone-like value")
    return sorted(set(issues))


def _is_timezone_aware(value: Any) -> bool:
    if not isinstance(value, str) or not value:
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed.tzinfo is not None


def _validate_comparison(
    comparison: Any,
    path: str,
    evidence_ids: set[str],
    requirement_ids: set[str],
    final: bool,
) -> list[str]:
    errors: list[str] = []
    if not isinstance(comparison, dict):
        return [f"{path}: comparison must be an object"]
    if not comparison.get("field_path"):
        errors.append(f"{path}: field_path is required")
    anchor = comparison.get("expected_anchor")
    if not isinstance(anchor, dict):
        errors.append(f"{path}: expected_anchor is required")
    else:
        if anchor.get("source") not in ANCHOR_SOURCES:
            errors.append(f"{path}: unsupported expected_anchor.source")
        for key in ("requirement_id", "source_path", "target_path", "transform"):
            if not anchor.get(key):
                errors.append(f"{path}: expected_anchor.{key} is required")
        if anchor.get("requirement_id") not in requirement_ids:
            errors.append(f"{path}: expected_anchor.requirement_id is outside this event")
    for side in ("expected", "actual"):
        state = comparison.get(f"{side}_state")
        if state not in VALUE_STATES:
            errors.append(f"{path}: unsupported {side}_state")
        if state == "value" and comparison.get(f"{side}_type") not in JSON_TYPES:
            errors.append(f"{path}: {side}_type is required for value state")
    status = comparison.get("status")
    if status not in ROW_STATUSES - {"NOT_APPLICABLE", "NOT_TESTED"}:
        errors.append(f"{path}: unsupported comparison status")
    if final and status == "PENDING":
        errors.append(f"{path}: comparison remains PENDING")
    redacted = comparison.get("redacted") is True
    if redacted:
        if not comparison.get("redaction_category") or not comparison.get("comparison_basis"):
            errors.append(f"{path}: redacted comparison requires category and comparison_basis")
        if "expected_value" in comparison or "actual_value" in comparison:
            errors.append(f"{path}: redacted comparison must omit raw values")
    comparison_evidence = comparison.get("evidence_ids", [])
    if not isinstance(comparison_evidence, list):
        errors.append(f"{path}: evidence_ids must be an array")
    else:
        for evidence_id in comparison_evidence:
            if evidence_id not in evidence_ids:
                errors.append(f"{path}: unknown evidence_id {evidence_id}")
        if final and status in {"PASS", "FAIL", "REVIEW"} and not comparison_evidence:
            errors.append(f"{path}: comparison verdict requires evidence")
    return errors


def _validate_row(
    row: Any,
    expected_layer: str,
    path: str,
    evidence_ids: set[str],
    blockers: set[str],
    requirement_ids: set[str],
    final: bool,
    case_not_tested: bool,
) -> list[str]:
    errors: list[str] = []
    if not isinstance(row, dict):
        return [f"{path}: layer row must be an object"]
    if row.get("layer") != expected_layer:
        errors.append(f"{path}: expected layer {expected_layer!r}")
    applicability = row.get("applicability")
    if applicability not in {"MANDATORY", "CONDITIONAL"}:
        errors.append(f"{path}: invalid applicability")
    status = row.get("status")
    if status not in ROW_STATUSES:
        errors.append(f"{path}: invalid status {status!r}")
    if final and status == "PENDING":
        errors.append(f"{path}: status remains PENDING")
    predicate = row.get("predicate")
    predicate_result = row.get("predicate_result")
    if applicability == "MANDATORY":
        if predicate not in (None, "") or predicate_result is not None:
            errors.append(f"{path}: mandatory row cannot carry a predicate")
        if status == "NOT_APPLICABLE":
            errors.append(f"{path}: mandatory row cannot be NOT_APPLICABLE")
    elif not case_not_tested:
        if not predicate:
            errors.append(f"{path}: conditional row requires a predicate")
        if final and not isinstance(predicate_result, bool):
            errors.append(f"{path}: conditional predicate_result must be resolved")
        if predicate_result is False and status != "NOT_APPLICABLE":
            errors.append(f"{path}: false predicate requires NOT_APPLICABLE")
        if predicate_result is True and status == "NOT_APPLICABLE":
            errors.append(f"{path}: true predicate cannot be NOT_APPLICABLE")
    if final and status not in {"PENDING", "NOT_TESTED"} and not row.get("reason"):
        errors.append(f"{path}: closed row requires a reason")
    row_evidence = row.get("evidence_ids", [])
    if not isinstance(row_evidence, list):
        errors.append(f"{path}: evidence_ids must be an array")
    else:
        for evidence_id in row_evidence:
            if evidence_id not in evidence_ids:
                errors.append(f"{path}: unknown evidence_id {evidence_id}")
        if final and status in {"PASS", "FAIL", "REVIEW", "NOT_APPLICABLE"} and not row_evidence:
            errors.append(f"{path}: {status} requires evidence")
    blocker_id = row.get("blocker_id")
    if blocker_id and blocker_id not in blockers:
        errors.append(f"{path}: unknown blocker_id {blocker_id}")
    if final and status == "BLOCKED" and not blocker_id and not row_evidence:
        errors.append(f"{path}: BLOCKED requires blocker or evidence")
    comparisons = row.get("comparisons", [])
    row_requirements = row.get("requirement_ids", [])
    if not isinstance(row_requirements, list):
        errors.append(f"{path}: requirement_ids must be an array")
    else:
        unknown_requirements = set(row_requirements) - requirement_ids
        if unknown_requirements:
            errors.append(f"{path}: unknown requirement_ids {sorted(unknown_requirements)}")
    if not isinstance(comparisons, list):
        errors.append(f"{path}: comparisons must be an array")
    else:
        for index, comparison in enumerate(comparisons):
            errors.extend(
                _validate_comparison(
                    comparison,
                    f"{path}.comparisons[{index}]",
                    evidence_ids,
                    requirement_ids,
                    final,
                )
            )
    return errors


def validate(data: dict[str, Any], *, final: bool = False) -> list[str]:
    errors: list[str] = []
    if data.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"$.schema_version must equal {SCHEMA_VERSION}")
    run = data.get("run")
    events = data.get("events")
    evidence = data.get("evidence")
    blockers_data = data.get("blockers")
    if not isinstance(run, dict):
        return errors + ["$.run must be an object"]
    if run.get("skill") != SKILL_NAME or run.get("skill_version") != SKILL_VERSION:
        errors.append("$.run skill identity/version mismatch")
    if run.get("certification_scope") != CERTIFICATION_SCOPE:
        errors.append("$.run.certification_scope must remain server_container_preview_only")
    if run.get("tag_scope") not in TAG_SCOPES:
        errors.append("$.run.tag_scope is invalid")
    if not isinstance(events, list) or not events:
        return errors + ["$.events must be a non-empty array"]
    if not isinstance(evidence, list):
        evidence = []
        errors.append("$.evidence must be an array")
    if not isinstance(blockers_data, list):
        blockers_data = []
        errors.append("$.blockers must be an array")

    evidence_map: dict[str, dict[str, Any]] = {}
    for index, item in enumerate(evidence):
        path = f"$.evidence[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{path}: evidence must be an object")
            continue
        evidence_id = item.get("evidence_id")
        if not evidence_id:
            errors.append(f"{path}: evidence_id is required")
        elif evidence_id in evidence_map:
            errors.append(f"{path}: duplicate evidence_id {evidence_id}")
        else:
            evidence_map[evidence_id] = item
        if item.get("source") not in EVIDENCE_SOURCES:
            errors.append(f"{path}: unsupported evidence source")
        if item.get("capture_mode") not in CAPTURE_MODES:
            errors.append(f"{path}: unsupported capture_mode")
        if not _is_timezone_aware(item.get("captured_at")):
            errors.append(f"{path}: captured_at must include a timezone")
        if not item.get("server_container_id"):
            errors.append(f"{path}: server_container_id is required")
        if not item.get("description"):
            errors.append(f"{path}: redacted description is required")

    blockers: set[str] = set()
    for index, item in enumerate(blockers_data):
        path = f"$.blockers[{index}]"
        if not isinstance(item, dict) or not item.get("blocker_id"):
            errors.append(f"{path}: blocker_id is required")
            continue
        blocker_id = item["blocker_id"]
        if blocker_id in blockers:
            errors.append(f"{path}: duplicate blocker_id {blocker_id}")
        blockers.add(blocker_id)
        if not item.get("reason"):
            errors.append(f"{path}: blocker reason is required")

    event_ids: set[str] = set()
    case_ids: set[str] = set()
    attempt_ids: set[str] = set()
    request_ids: set[str] = set()
    occurrence_ids: set[str] = set()
    requirement_ids_seen: set[str] = set()
    expected_order: list[str] = []
    all_referenced_evidence: set[str] = set()

    for event_index, event in enumerate(events):
        path = f"$.events[{event_index}]"
        if not isinstance(event, dict):
            errors.append(f"{path}: event must be an object")
            continue
        event_id = event.get("event_id")
        if not event_id or event_id in event_ids:
            errors.append(f"{path}: event_id missing or duplicate")
        else:
            event_ids.add(event_id)
            expected_order.append(event_id)
        if event.get("plan_order") != event_index + 1:
            errors.append(f"{path}: plan_order must equal {event_index + 1}")
        requirements = event.get("requirements")
        event_requirement_ids: set[str] = set()
        if not isinstance(requirements, list) or not requirements:
            errors.append(f"{path}: requirements must be a non-empty array")
            requirements = []
        for requirement_index, requirement in enumerate(requirements):
            requirement_path = f"{path}.requirements[{requirement_index}]"
            if not isinstance(requirement, dict) or not requirement.get("requirement_id"):
                errors.append(f"{requirement_path}: requirement_id is required")
                continue
            requirement_id = requirement["requirement_id"]
            if requirement_id in requirement_ids_seen:
                errors.append(f"{requirement_path}: duplicate requirement_id {requirement_id}")
            requirement_ids_seen.add(requirement_id)
            event_requirement_ids.add(requirement_id)
            if requirement.get("source") not in ANCHOR_SOURCES:
                errors.append(f"{requirement_path}: unsupported source")
            if requirement.get("target_layer") not in CANONICAL_LAYERS:
                errors.append(f"{requirement_path}: unsupported target_layer")
            if not requirement.get("source_path"):
                errors.append(f"{requirement_path}: source_path is required")
        used_event_requirement_ids: set[str] = set()
        event_status = event.get("status")
        if event_status not in AGGREGATE_STATUSES:
            errors.append(f"{path}: invalid aggregate status")
        if final and event_status == "PENDING":
            errors.append(f"{path}: event remains PENDING")
        cases = event.get("cases")
        if not isinstance(cases, list) or not cases:
            errors.append(f"{path}: cases must be a non-empty array")
            continue

        for case_index, case in enumerate(cases):
            case_path = f"{path}.cases[{case_index}]"
            if not isinstance(case, dict):
                errors.append(f"{case_path}: case must be an object")
                continue
            case_id = case.get("case_id")
            if not case_id or case_id in case_ids:
                errors.append(f"{case_path}: case_id missing or duplicate")
            else:
                case_ids.add(case_id)
            stimulus = case.get("stimulus")
            if not isinstance(stimulus, dict) or stimulus.get("source_proof") not in SOURCE_PROOFS:
                errors.append(f"{case_path}: stimulus.source_proof is invalid")
            inventory = case.get("tag_inventory")
            if not isinstance(inventory, list):
                inventory = []
                errors.append(f"{case_path}: tag_inventory must be an array")
            if final and case.get("tag_inventory_complete") is not True:
                errors.append(f"{case_path}: tag inventory is not complete")
            inventory_ids: set[str] = set()
            in_scope_order: list[str] = []
            for tag_index, tag in enumerate(inventory):
                tag_path = f"{case_path}.tag_inventory[{tag_index}]"
                if not isinstance(tag, dict) or not tag.get("tag_id"):
                    errors.append(f"{tag_path}: tag_id is required")
                    continue
                tag_id = tag["tag_id"]
                if tag_id in inventory_ids:
                    errors.append(f"{tag_path}: duplicate tag_id {tag_id}")
                inventory_ids.add(tag_id)
                if tag.get("scope_status") not in {"IN_SCOPE", "OUT_OF_SCOPE"}:
                    errors.append(f"{tag_path}: scope_status is invalid")
                if tag.get("scope_status") == "IN_SCOPE":
                    in_scope_order.append(tag_id)
                elif not tag.get("scope_reason"):
                    errors.append(f"{tag_path}: excluded tag requires scope_reason")

            attempts = case.get("attempts")
            if not isinstance(attempts, list) or not attempts:
                errors.append(f"{case_path}: attempts must be a non-empty array")
                continue
            local_attempt_ids = {
                item.get("attempt_id") for item in attempts if isinstance(item, dict)
            }
            if case.get("final_attempt_id") not in local_attempt_ids:
                errors.append(f"{case_path}: final_attempt_id is not an attempt in this case")

            for attempt_index, attempt in enumerate(attempts):
                attempt_path = f"{case_path}.attempts[{attempt_index}]"
                if not isinstance(attempt, dict):
                    errors.append(f"{attempt_path}: attempt must be an object")
                    continue
                attempt_id = attempt.get("attempt_id")
                if not attempt_id or attempt_id in attempt_ids:
                    errors.append(f"{attempt_path}: attempt_id missing or duplicate")
                else:
                    attempt_ids.add(attempt_id)
                retry_of = attempt.get("retry_of_attempt_id")
                if retry_of is not None and retry_of not in local_attempt_ids:
                    errors.append(f"{attempt_path}: retry_of_attempt_id is invalid")
                execution_status = attempt.get("execution_status")
                if execution_status not in EXECUTION_STATUSES:
                    errors.append(f"{attempt_path}: invalid execution_status")
                if final and execution_status == "PENDING":
                    errors.append(f"{attempt_path}: execution remains PENDING")
                case_not_tested = execution_status == "NOT_TESTED"

                window = attempt.get("request_window")
                if not isinstance(window, dict):
                    errors.append(f"{attempt_path}: request_window must be an object")
                    window = {}
                before = window.get("before_request_index")
                after = window.get("after_request_index")
                epoch = window.get("connection_epoch")
                if not isinstance(epoch, int) or epoch < 1:
                    errors.append(f"{attempt_path}: connection_epoch must be a positive integer")
                if not isinstance(before, int) or not isinstance(after, int) or after < before:
                    errors.append(f"{attempt_path}: invalid request cursor boundary")
                requests = attempt.get("requests")
                occurrences = attempt.get("occurrences")
                if not isinstance(requests, list):
                    requests = []
                    errors.append(f"{attempt_path}: requests must be an array")
                if not isinstance(occurrences, list):
                    occurrences = []
                    errors.append(f"{attempt_path}: occurrences must be an array")
                if window.get("observed_request_count") != len(requests):
                    errors.append(f"{attempt_path}: observed_request_count does not match requests")
                if final and execution_status == "EXECUTED":
                    if (
                        window.get("preview_healthy") is not True
                        or window.get("settled") is not True
                    ):
                        errors.append(
                            f"{attempt_path}: executed attempt requires healthy settled Preview"
                        )
                    if not window.get("settlement_reason"):
                        errors.append(f"{attempt_path}: settlement_reason is required")

                local_request_ids: set[str] = set()
                request_child_map: dict[str, set[str]] = {}
                for request_index, request in enumerate(requests):
                    request_path = f"{attempt_path}.requests[{request_index}]"
                    if not isinstance(request, dict) or not request.get("request_id"):
                        errors.append(f"{request_path}: request_id is required")
                        continue
                    request_id = request["request_id"]
                    if request_id in request_ids:
                        errors.append(f"{request_path}: duplicate request_id {request_id}")
                    request_ids.add(request_id)
                    local_request_ids.add(request_id)
                    request_number = request.get("request_index")
                    if (
                        request.get("connection_epoch") != epoch
                        or not isinstance(request_number, int)
                        or not isinstance(before, int)
                        or not isinstance(after, int)
                        or request_number <= before
                        or request_number > after
                    ):
                        errors.append(f"{request_path}: request identity is outside its boundary")
                    if request.get("claim_state") not in {"claimed", "unclaimed"}:
                        errors.append(f"{request_path}: claim_state is invalid")
                    if request.get("claim_state") == "claimed" and not request.get(
                        "claimed_client_id"
                    ):
                        errors.append(f"{request_path}: claimed request requires claimed_client_id")
                    children = request.get("child_occurrence_ids", [])
                    if not isinstance(children, list) or len(children) != len(set(children)):
                        errors.append(f"{request_path}: child_occurrence_ids must be unique")
                        children = []
                    request_child_map[request_id] = set(children)
                    exact_request_evidence = False
                    for evidence_id in request.get("evidence_ids", []):
                        all_referenced_evidence.add(evidence_id)
                        evidence_item = evidence_map.get(evidence_id)
                        if evidence_item and evidence_item.get("request_id") == request_id:
                            exact_request_evidence = True
                        elif evidence_item and evidence_item.get("request_id") not in {
                            None,
                            request_id,
                        }:
                            errors.append(f"{request_path}: cross-request evidence {evidence_id}")
                    if final and not exact_request_evidence:
                        errors.append(
                            f"{request_path}: request requires exact request-bound evidence"
                        )

                local_occurrence_ids: set[str] = set()
                for occurrence_index, occurrence in enumerate(occurrences):
                    occurrence_path = f"{attempt_path}.occurrences[{occurrence_index}]"
                    if not isinstance(occurrence, dict) or not occurrence.get("occurrence_id"):
                        errors.append(f"{occurrence_path}: occurrence_id is required")
                        continue
                    occurrence_id = occurrence["occurrence_id"]
                    if occurrence_id in occurrence_ids:
                        errors.append(f"{occurrence_path}: duplicate occurrence_id {occurrence_id}")
                    occurrence_ids.add(occurrence_id)
                    local_occurrence_ids.add(occurrence_id)
                    request_id = occurrence.get("request_id")
                    if request_id not in local_request_ids:
                        errors.append(f"{occurrence_path}: parent request_id is invalid")
                    elif occurrence_id not in request_child_map.get(request_id, set()):
                        errors.append(f"{occurrence_path}: parent request omits this child")
                    if occurrence.get("classification") not in OCCURRENCE_CLASSES:
                        errors.append(f"{occurrence_path}: invalid classification")
                    if occurrence.get("status") not in ROW_STATUSES - {"NOT_APPLICABLE"}:
                        errors.append(f"{occurrence_path}: invalid occurrence status")
                    if final and occurrence.get("status") == "PENDING":
                        errors.append(f"{occurrence_path}: occurrence remains PENDING")
                    if not occurrence.get("event_name"):
                        errors.append(f"{occurrence_path}: event_name is required")
                    exact_occurrence_evidence = False
                    for evidence_id in occurrence.get("evidence_ids", []):
                        all_referenced_evidence.add(evidence_id)
                        evidence_item = evidence_map.get(evidence_id)
                        if evidence_item and evidence_item.get("occurrence_id") == occurrence_id:
                            exact_occurrence_evidence = True
                        elif evidence_item and evidence_item.get("occurrence_id") not in {
                            None,
                            occurrence_id,
                        }:
                            errors.append(
                                f"{occurrence_path}: cross-occurrence evidence {evidence_id}"
                            )
                    if final and not exact_occurrence_evidence:
                        errors.append(
                            f"{occurrence_path}: generated event requires exact occurrence-bound evidence"
                        )
                for request_id, children in request_child_map.items():
                    if not children.issubset(local_occurrence_ids):
                        errors.append(
                            f"{attempt_path}: request {request_id} references unknown children"
                        )

                rows = attempt.get("layer_results")
                if not isinstance(rows, list) or [
                    row.get("layer") for row in rows if isinstance(row, dict)
                ] != list(CANONICAL_LAYERS):
                    errors.append(
                        f"{attempt_path}: canonical layer matrix is incomplete or reordered"
                    )
                    rows = rows if isinstance(rows, list) else []
                for layer_index, expected_layer in enumerate(CANONICAL_LAYERS):
                    if layer_index >= len(rows):
                        break
                    row = rows[layer_index]
                    errors.extend(
                        _validate_row(
                            row,
                            expected_layer,
                            f"{attempt_path}.layer_results[{layer_index}]",
                            set(evidence_map),
                            blockers,
                            event_requirement_ids,
                            final,
                            case_not_tested,
                        )
                    )
                    if isinstance(row, dict):
                        used_event_requirement_ids.update(row.get("requirement_ids", []))
                        all_referenced_evidence.update(row.get("evidence_ids", []))
                        for comparison in row.get("comparisons", []):
                            if isinstance(comparison, dict):
                                all_referenced_evidence.update(comparison.get("evidence_ids", []))

                tag_rows = attempt.get("tag_results")
                in_scope_ids = set(in_scope_order)
                expected_tag_pairs = [
                    (tag_id, layer) for tag_id in in_scope_order for layer in TAG_LAYERS
                ]
                actual_tag_pairs = (
                    [(row.get("tag_id"), row.get("layer")) for row in tag_rows]
                    if isinstance(tag_rows, list)
                    else []
                )
                if set(actual_tag_pairs) != set(expected_tag_pairs) or len(actual_tag_pairs) != len(
                    expected_tag_pairs
                ):
                    errors.append(
                        f"{attempt_path}: per-tag matrix does not match frozen in-scope tags"
                    )
                if isinstance(tag_rows, list):
                    tag_order = {tag_id: index for index, tag_id in enumerate(in_scope_order)}
                    sorted_rows = sorted(
                        tag_rows,
                        key=lambda row: (
                            tag_order.get(row.get("tag_id"), 9999),
                            TAG_LAYERS.index(row.get("layer"))
                            if row.get("layer") in TAG_LAYERS
                            else 9999,
                        ),
                    )
                    if tag_rows != sorted_rows:
                        errors.append(f"{attempt_path}: per-tag matrix order is unstable")
                    for tag_index, row in enumerate(tag_rows):
                        tag_path = f"{attempt_path}.tag_results[{tag_index}]"
                        tag_id = row.get("tag_id") if isinstance(row, dict) else None
                        expected_layer = row.get("layer") if isinstance(row, dict) else ""
                        errors.extend(
                            _validate_row(
                                row,
                                expected_layer,
                                tag_path,
                                set(evidence_map),
                                blockers,
                                event_requirement_ids,
                                final,
                                case_not_tested,
                            )
                        )
                        if tag_id not in in_scope_ids:
                            errors.append(f"{tag_path}: tag_id is not in scope")
                        if isinstance(row, dict):
                            used_event_requirement_ids.update(row.get("requirement_ids", []))
                            exact_tag_evidence = False
                            for evidence_id in row.get("evidence_ids", []):
                                all_referenced_evidence.add(evidence_id)
                                evidence_item = evidence_map.get(evidence_id)
                                if evidence_item and evidence_item.get("tag_id") not in {
                                    None,
                                    tag_id,
                                }:
                                    errors.append(f"{tag_path}: cross-tag evidence {evidence_id}")
                                if evidence_item and evidence_item.get("tag_id") == tag_id:
                                    exact_tag_evidence = True
                            if (
                                final
                                and row.get("status")
                                in {"PASS", "FAIL", "REVIEW", "NOT_APPLICABLE"}
                                and not exact_tag_evidence
                            ):
                                errors.append(
                                    f"{tag_path}: tag verdict requires exact tag-bound evidence"
                                )
                            for comparison in row.get("comparisons", []):
                                if isinstance(comparison, dict):
                                    all_referenced_evidence.update(
                                        comparison.get("evidence_ids", [])
                                    )

                layer_status = {
                    row.get("layer"): row.get("status") for row in rows if isinstance(row, dict)
                }
                safe_tag_rows = tag_rows if isinstance(tag_rows, list) else []
                tag_status = {
                    (row.get("tag_id"), row.get("layer")): row.get("status")
                    for row in safe_tag_rows
                    if isinstance(row, dict)
                }
                if final and not case_not_tested:
                    source_proof = (
                        stimulus.get("source_proof") if isinstance(stimulus, dict) else None
                    )
                    boundary_proved = (
                        window.get("preview_healthy") is True and window.get("settled") is True
                    )
                    expected_occurrence = any(
                        occurrence.get("event_name") == event.get("event_name")
                        and occurrence.get("classification") == "expected"
                        for occurrence in occurrences
                        if isinstance(occurrence, dict)
                    )
                    runtime_case_layers = {
                        "client_claim",
                        "generated_event",
                        "event_data",
                        "server_variable",
                        "tag_firing",
                        "tag_parameter",
                        "outgoing_http_request_when_applicable",
                        "outgoing_http_response_when_applicable",
                        "transformation_when_applicable",
                        "consent_when_applicable",
                        "trigger_logic_when_applicable",
                        "tag_sequence_when_applicable",
                    }
                    runtime_tag_layers = set(TAG_LAYERS) - {"tag_configuration", "console_error"}
                    if not requests:
                        expected_missing_status = (
                            "FAIL"
                            if source_proof == "server_endpoint_dispatch" and boundary_proved
                            else "BLOCKED"
                        )
                        if layer_status.get("incoming_http_request") != expected_missing_status:
                            errors.append(
                                f"{attempt_path}: absent request requires incoming_http_request="
                                f"{expected_missing_status} for this source boundary"
                            )
                        if source_proof == "observed_in_server_preview":
                            errors.append(
                                f"{attempt_path}: source_proof observed_in_server_preview contradicts an empty request window"
                            )
                        for layer in runtime_case_layers:
                            if layer_status.get(layer) == "PASS":
                                errors.append(
                                    f"{attempt_path}: {layer} cannot PASS without an incoming request"
                                )
                        for (tag_id, layer), status in tag_status.items():
                            if layer in runtime_tag_layers and status == "PASS":
                                errors.append(
                                    f"{attempt_path}: {tag_id}/{layer} cannot PASS without an incoming request"
                                )
                    elif all(request.get("claim_state") == "unclaimed" for request in requests):
                        if layer_status.get("client_claim") != "FAIL":
                            errors.append(
                                f"{attempt_path}: wholly unclaimed request window requires client_claim=FAIL"
                            )
                        if occurrences:
                            errors.append(
                                f"{attempt_path}: unclaimed requests cannot own generated event occurrences"
                            )
                    if requests and not expected_occurrence:
                        if layer_status.get("generated_event") != "FAIL":
                            errors.append(
                                f"{attempt_path}: missing expected child event requires generated_event=FAIL"
                            )
                        for layer in runtime_case_layers - {"client_claim", "generated_event"}:
                            if layer_status.get(layer) == "PASS":
                                errors.append(
                                    f"{attempt_path}: {layer} cannot PASS without the expected generated event"
                                )
                        for (tag_id, layer), status in tag_status.items():
                            if layer in runtime_tag_layers and status == "PASS":
                                errors.append(
                                    f"{attempt_path}: {tag_id}/{layer} cannot PASS without the expected generated event"
                                )
                    if (
                        layer_status.get("outgoing_http_response_when_applicable") == "PASS"
                        and layer_status.get("outgoing_http_request_when_applicable") != "PASS"
                    ):
                        errors.append(
                            f"{attempt_path}: outgoing response cannot PASS before outgoing request"
                        )
                    for tag_id in in_scope_ids:
                        if (
                            tag_status.get((tag_id, "outgoing_http_response_when_applicable"))
                            == "PASS"
                            and tag_status.get((tag_id, "outgoing_http_request_when_applicable"))
                            != "PASS"
                        ):
                            errors.append(
                                f"{attempt_path}: {tag_id} response cannot PASS before its request"
                            )
                computed_attempt = derive_attempt_status(attempt)
                if final and attempt.get("status") != computed_attempt:
                    errors.append(
                        f"{attempt_path}: stored status {attempt.get('status')} hides computed {computed_attempt}"
                    )

            computed_case = derive_case_status(case)
            if final and case.get("status") != computed_case:
                errors.append(
                    f"{case_path}: stored status {case.get('status')} hides computed {computed_case}"
                )

        computed_event = derive_event_status(event)
        if final and event.get("status") != computed_event:
            errors.append(
                f"{path}: stored status {event.get('status')} hides computed {computed_event}"
            )
        if final and not _is_timezone_aware(event.get("feedback_emitted_at")):
            errors.append(f"{path}: feedback_emitted_at is required and timezone-aware")
        if final and event_requirement_ids - used_event_requirement_ids:
            errors.append(
                f"{path}: requirements are not linked to layers: "
                f"{sorted(event_requirement_ids - used_event_requirement_ids)}"
            )

    if run.get("event_order") != expected_order:
        errors.append("$.run.event_order does not match exact plan order")
    unknown_evidence = all_referenced_evidence - set(evidence_map)
    for evidence_id in sorted(unknown_evidence):
        errors.append(f"Unknown referenced evidence_id: {evidence_id}")
    for evidence_id, item in evidence_map.items():
        evidence_path = f"$.evidence[{evidence_id}]"
        if item.get("server_container_id") != run.get("server_container_id"):
            errors.append(f"{evidence_path}: evidence belongs to another server container")
        if (
            item.get("source")
            in {"GTM Server Preview", "GTM read-only", "Browser", "Source system"}
            and item.get("capture_mode") != "direct"
        ):
            errors.append(f"{evidence_path}: direct source must use capture_mode=direct")
        if (
            item.get("source") == "Deterministic Validator"
            and item.get("capture_mode") != "deterministic"
        ):
            errors.append(
                f"{evidence_path}: deterministic source must use deterministic capture mode"
            )
        if (
            item.get("source") == "Analyst supplied"
            and item.get("capture_mode") != "analyst_supplied"
        ):
            errors.append(f"{evidence_path}: analyst source must use analyst_supplied capture mode")
        if item.get("source") == "GTM Server Preview":
            if not item.get("preview_surface"):
                errors.append(f"{evidence_path}: Server Preview evidence requires preview_surface")
            if not isinstance(item.get("connection_epoch"), int):
                errors.append(f"{evidence_path}: Server Preview evidence requires connection_epoch")
        if item.get("attempt_id") and item.get("attempt_id") not in attempt_ids:
            errors.append(f"{evidence_path}: unknown attempt_id")
        if item.get("request_id") and item.get("request_id") not in request_ids:
            errors.append(f"{evidence_path}: unknown request_id")
        if item.get("occurrence_id") and item.get("occurrence_id") not in occurrence_ids:
            errors.append(f"{evidence_path}: unknown occurrence_id")
    errors.extend(f"Privacy: {issue}" for issue in privacy_issues(data))
    if final:
        expected_run_status = _worst_status([event.get("status", "PENDING") for event in events])
        if run.get("status") not in {expected_run_status, "FINISHED"}:
            errors.append("$.run.status does not match event roll-up")
        if run.get("status") == "FINISHED" and not _is_timezone_aware(run.get("completed_at")):
            errors.append("$.run.completed_at is required for FINISHED runs")
    return errors


def _first_non_pass(event: dict[str, Any]) -> str:
    for case in event.get("cases", []):
        final_id = case.get("final_attempt_id")
        attempt = next(
            (item for item in case.get("attempts", []) if item.get("attempt_id") == final_id), None
        )
        if not attempt:
            return f"{case.get('case_id')}: missing final attempt"
        for row in attempt.get("layer_results", []):
            if row.get("status") not in {"PASS", "NOT_APPLICABLE"}:
                return f"{case.get('case_id')} / {row.get('layer')}"
        for row in attempt.get("tag_results", []):
            if row.get("status") not in {"PASS", "NOT_APPLICABLE"}:
                return f"{case.get('case_id')} / {row.get('tag_name')} / {row.get('layer')}"
        for occurrence in attempt.get("occurrences", []):
            if occurrence.get("status") not in {"PASS", "NOT_APPLICABLE"}:
                return f"{case.get('case_id')} / occurrence {occurrence.get('classification')}"
    return "server_segment_certified"


def _anomaly_flags(event: dict[str, Any]) -> list[str]:
    flags: set[str] = set()
    for case in event.get("cases", []):
        for attempt in case.get("attempts", []):
            for occurrence in attempt.get("occurrences", []):
                classification = occurrence.get("classification")
                if classification in ANOMALY_CLASSES:
                    flags.add(classification)
            for anomaly in attempt.get("anomalies", []):
                if anomaly.get("flag"):
                    flags.add(anomaly["flag"])
    return sorted(flags)


def close_event(data: dict[str, Any], event_id: str) -> tuple[dict[str, Any], str]:
    updated = copy.deepcopy(data)
    event = find_event(updated, event_id)
    event_index = updated["events"].index(event)
    for previous in updated["events"][:event_index]:
        if not previous.get("feedback_emitted_at"):
            raise ContractError("Events must close in original plan order")
    for case in event.get("cases", []):
        for attempt in case.get("attempts", []):
            attempt["status"] = derive_attempt_status(attempt)
        case["status"] = derive_case_status(case)
        final_attempt = next(
            (
                attempt
                for attempt in case.get("attempts", [])
                if attempt.get("attempt_id") == case.get("final_attempt_id")
            ),
            None,
        )
        if final_attempt and not case.get("reason"):
            case["reason"] = (
                final_attempt.get("reason") or f"Final attempt: {final_attempt['status']}"
            )
    event["status"] = derive_event_status(event)
    event["primary_outcome"] = _first_non_pass(event)
    event["anomaly_flags"] = _anomaly_flags(event)
    if not event.get("reason"):
        if event["status"] == "PASS":
            event["reason"] = (
                f"All server Preview layers passed across {len(event['cases'])} case(s)."
            )
        else:
            event["reason"] = f"First non-PASS server link: {event['primary_outcome']}"
    event["feedback_emitted_at"] = utc_now()
    strict_errors = validate(updated, final=True)
    event_errors: list[str] = []
    for error in strict_errors:
        if f"$.events[{event_index}]" in error:
            event_errors.append(error)
        elif "$.events[" in error or error.startswith(("$.run.status", "$.run.completed_at")):
            continue
        else:
            event_errors.append(error)
    if event_errors:
        raise ContractError("Cannot close event:\n- " + "\n- ".join(event_errors))
    return updated, render_feedback(updated, event_id)


def render_feedback(data: dict[str, Any], event_id: str | None = None) -> str:
    events = [find_event(data, event_id)] if event_id else data.get("events", [])
    lines: list[str] = []
    for event in events:
        lines.append(
            f"Event {event.get('plan_order'):02d} — {event.get('event_name')}: "
            f"{event.get('status')} (server segment)"
        )
        lines.append(f"- Primary outcome: {event.get('primary_outcome', 'pending')}")
        flags = event.get("anomaly_flags", [])
        lines.append(f"- Anomalies: {', '.join(flags) if flags else 'none'}")
        for case in event.get("cases", []):
            lines.append(
                f"- Case {case.get('case_id')}: {case.get('status')} — "
                f"{case.get('stimulus', {}).get('description', '')}"
            )
            for attempt in case.get("attempts", []):
                label = (
                    "final"
                    if attempt.get("attempt_id") == case.get("final_attempt_id")
                    else "retained"
                )
                lines.append(
                    f"  - Attempt {attempt.get('attempt_id')} ({label}): {attempt.get('status')}"
                )
                for row in attempt.get("layer_results", []):
                    lines.append(
                        f"    - {row.get('layer')}: {row.get('status')} — "
                        f"{row.get('reason') or 'pending'}"
                    )
                for row in attempt.get("tag_results", []):
                    lines.append(
                        f"    - {row.get('tag_name')} / {row.get('layer')}: "
                        f"{row.get('status')} — {row.get('reason') or 'pending'}"
                    )
            for tag in case.get("tag_inventory", []):
                if tag.get("scope_status") == "OUT_OF_SCOPE":
                    lines.append(
                        f"  - {tag.get('tag_name')}: OUT_OF_SCOPE — {tag.get('scope_reason')}"
                    )
            non_pass = case.get("status") not in {"PASS", "NOT_TESTED"}
            if non_pass:
                final = next(
                    (
                        item
                        for item in case.get("attempts", [])
                        if item.get("attempt_id") == case.get("final_attempt_id")
                    ),
                    None,
                )
                retest = final.get("retest") if final else ""
                lines.append(f"  - Retest: {retest or 'exact retest not yet recorded'}")
    return "\n".join(lines)


def mark_finished(data: dict[str, Any]) -> dict[str, Any]:
    updated = copy.deepcopy(data)
    for event in updated.get("events", []):
        if not event.get("feedback_emitted_at"):
            raise ContractError(f"Event {event.get('event_id')} is not closed")
    updated["run"]["status"] = "FINISHED"
    updated["run"]["completed_at"] = utc_now()
    errors = validate(updated, final=True)
    if errors:
        raise ContractError("Final validation failed:\n- " + "\n- ".join(errors))
    return updated
