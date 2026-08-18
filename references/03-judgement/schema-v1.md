# Normalized schema v1

## Root

Every run uses:

```json
{
  "schema_version": 1,
  "run": {
    "skill": "gtm-server-recette",
    "skill_version": "1.0.0",
    "certification_scope": "server_container_preview_only",
    "tag_scope": "analytics_only",
    "status": "PENDING",
    "event_order": ["EV-001"]
  },
  "events": [],
  "evidence": [],
  "blockers": [],
  "privacy_findings": []
}
```

Use `scripts/server_recette.py init` to convert a compact specification into a
working result containing every canonical layer. Do not hand-delete scaffolded
rows.

## Event and case

Each event stores stable ID, plan order, name, source coordinates, accepted
expectations, cases, aggregate status/reason, computed primary outcome,
anomaly flags and feedback timestamp.

Each case stores:

- exact stimulus type, description, source route/action/variant and
  `source_proof`;
- complete tag inventory and inventory revision;
- one or more retained attempts and an exact `final_attempt_id`; and
- aggregate status and reason.

Each attempt stores retry lineage, execution status and independent completion
signal, connection epoch and before/after top-level request cursors, Preview
health and settlement, every observed top-level request, every generated child
event mapped to its request, exactly 21 canonical rows, exactly 11 tag rows per
`IN_SCOPE` tag, occurrence anomalies, blocker, retest, and aggregate status.
An interrupted attempt remains in the array; a retry receives a new ID and
points to it through `retry_of_attempt_id`.

`source_proof` is one of:

- `unverified_upstream`
- `source_action_completed`
- `server_endpoint_dispatch`
- `observed_in_server_preview`

Only `server_endpoint_dispatch` can support a server `FAIL` for a completely
absent incoming request. `source_action_completed` proves the source action but
not that the client/browser/application dispatched to the server endpoint.

## Request and generated-event identities

Each incoming request has a unique `request_id`, `connection_epoch`,
`request_index`, safe method/path, claimed Client identity or positive
unclaimed state, child occurrence IDs and evidence IDs.

Each child occurrence has a unique `occurrence_id`, parent `request_id`, child
index, event name, classification, mapped event/case and evidence IDs. Request
identity and child-event identity are never interchangeable.

Allowed classifications are `expected`, `companion`, `duplicate`,
`premature`, `delayed`, `wrong_order`, `wrong_context` and
`unplanned_relevant`.

## Layer rows

Every canonical and per-tag row has:

```json
{
  "layer": "event_data",
  "applicability": "MANDATORY",
  "predicate": null,
  "predicate_result": null,
  "status": "PENDING",
  "reason": "",
  "comparisons": [],
  "evidence_ids": [],
  "blocker_id": null,
  "retest": ""
}
```

Conditional rows require a non-empty predicate. At closure,
`predicate_result=false` requires `NOT_APPLICABLE`; `true` requires a normal
verdict and direct proof. Mandatory rows cannot use `NOT_APPLICABLE`.

## Comparison rows

An exact non-sensitive comparison contains:

```json
{
  "field_path": "event_data.value",
  "expected_anchor": {
    "source": "tracking_plan",
    "requirement_id": "REQ-001",
    "source_path": "Events!H2",
    "target_path": "event_data.value",
    "transform": "identity"
  },
  "expected_state": "value",
  "expected_value": 49.9,
  "expected_type": "number",
  "actual_state": "value",
  "actual_value": 49.9,
  "actual_type": "number",
  "status": "PASS",
  "evidence_ids": ["EVD-EVENT-DATA-001"]
}
```

Sensitive rows set `redacted: true`, add `redaction_category` and
`comparison_basis`, and omit raw expected/actual values.

## Evidence

Evidence rows require unique ID, kind, source, capture mode, timezone-aware
timestamp, server container, connection epoch, Preview surface, concise
redacted description and applicable request/occurrence/tag IDs.

Primary direct sources are `GTM Server Preview` and `GTM read-only`.
`Deterministic Validator`, `Source system`, `Browser` and `Analyst supplied`
must retain their actual role and cannot substitute for required Preview proof.

## Strict closure

Final validation rejects:

- a certification scope other than `server_container_preview_only`;
- missing or reordered events/canonical layers/tag rows;
- `PENDING` or open cases;
- invalid request cursors or duplicate request/event identities;
- unclassified relevant occurrences;
- missing request-to-child or tag-to-outgoing-request links;
- a `FAIL` for absent traffic without proved server-endpoint dispatch;
- conditional rows without resolved predicates;
- normal verdicts without evidence;
- comparisons without accepted anchors;
- evidence references that do not exist or cross identities;
- aggregate statuses hiding worse component results;
- missing immediate feedback timestamps;
- end-to-end/client-side certification claims; or
- unsafe raw credentials, tokens, headers or personal values.
