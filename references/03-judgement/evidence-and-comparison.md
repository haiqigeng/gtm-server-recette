# Evidence and comparison contract

## Authoritative v1 evidence

Use structured GTM Server Preview evidence for:

- request boundary and cursor;
- incoming HTTP request;
- claiming Client or unclaimed state;
- generated child events;
- Event Data;
- server Variables;
- Tags Fired and Tags Not Fired;
- tag configuration, runtime properties, triggers and firing count;
- tag-scoped transformation result;
- outgoing HTTP request and response; and
- Console errors.

Read-only server-container configuration may support tag inventory, static
configuration, trigger, sequence and transformation interpretation when
Preview does not expose enough static context. It does not replace live
runtime proof.

Source-system state, browser observations, screenshots, vendor interfaces and
prior runs are supplemental. A screenshot cannot replace an exact structured
Preview row. Vendor reporting cannot repair a missing server evidence link.

## Non-substitution rules

Keep these pairs separate:

- incoming request vs generated Event Data;
- claiming Client vs event generator;
- raw Event Data vs tag-scoped transformed data;
- server variable vs tag configuration vs runtime tag parameter;
- tag firing vs outgoing HTTP request;
- outgoing request vs vendor HTTP response;
- server response vs downstream ingestion, attribution or reporting.

A later correct link never repairs an earlier mismatch. Record the status of
each layer independently and roll up the worst applicable result.

## Expected anchors

Every exact comparison has an accepted anchor containing:

- source kind and source coordinates;
- requirement ID;
- expected path/state/value/type;
- deterministic transform, if any; and
- target server layer/path.

Accepted anchor sources are `tracking_plan`, `explicit_acceptance_rule`,
`server_routing_specification`, `vendor_parameter_specification` and
`deterministic_mapping`. A container's current implementation is not its own
acceptance proof.

When an accepted tracking-plan value must be mapped from a dataLayer concept to
request/Event Data, document the exact mapping. If no accepted or deterministic
mapping exists, inspect the runtime layer but use `REVIEW` for the unresolved
semantic comparison rather than inventing an expectation.

## Value semantics

Compare these states distinctly:

- `absent`
- `undefined`
- `null`
- `empty_string`
- `empty_array`
- `empty_object`
- `value`

For `value`, preserve exact JSON type: `string`, `number`, `integer`,
`boolean`, `array` or `object`. Do not coerce numeric strings, case, currency,
whitespace, arrays or nested objects unless the accepted anchor declares that
transform.

For sensitive comparisons, omit raw expected/actual values and store only the
anchor, redaction category, safe comparison basis and status.

## Per-tag comparison

Apply all 11 tag sublayers to every in-scope tag. Each row repeats the exact
frozen `tag_id`, container and event occurrence identity. Tag-specific direct
evidence must carry that same `tag_id`.

For an expected non-fire or unexplained non-fire, inspect trigger conditions,
exceptions, variables, transformations, consent and Console. If direct Preview
evidence cannot establish the reason, write exactly:

`Reason not established from available Server Preview evidence`

Do not invent a root cause or correction.

## Outgoing requests and responses

For every outbound server tag capture:

- unique outgoing request ID and exact generating tag;
- endpoint, method and destination identity;
- safe decoded parameter paths, values/states and types;
- request count;
- returned status code;
- safe relevant response headers/body state; and
- direct error when applicable.

An available complete capture with an expected outgoing request absent is
`FAIL` after the tag source executed. Use `BLOCKED` only when capture or an
upstream generated event is unavailable. A positively proven `local_only` tag
has request/response layers `NOT_APPLICABLE`.

A 2xx response proves only that the endpoint responded successfully at HTTP
level. Inspect a vendor error body when exposed. Never claim ingestion,
attribution or reporting from Server Preview alone.

## Missing incoming requests

When no matching request is visible:

- `source_proof = unverified_upstream`: `BLOCKED`;
- `source_proof = server_endpoint_dispatch` plus a healthy settled Preview
  boundary: `FAIL`;
- unreliable/disconnected Preview: `BLOCKED`;
- source action not completed: `BLOCKED`.

This prevents a web-container, browser, application or source-system failure
from being misdiagnosed as a server-container defect.

## Evidence catalogue

Assign stable evidence IDs. Each evidence row records:

- evidence kind and canonical source;
- capture mode (`direct`, `deterministic`, `analyst_supplied`);
- timezone-qualified capture time;
- server container and connection epoch;
- request, child event and tag identity when applicable;
- exact Preview tab/detail surface; and
- concise redacted description and safe details.

Do not store credentials, Preview/debug tokens, authorization/cookie headers,
raw PII or complete unsafe URLs. Privacy-scan normalized JSON and every
workbook surface before delivery.

## Verdicts

- `PASS`: direct evidence proves the accepted server requirement.
- `FAIL`: settled evidence contradicts a confirmed server requirement.
- `BLOCKED`: an evidenced blocker prevents execution or authoritative proof.
- `REVIEW`: direct evidence exists but one precise semantic question remains.
- `NOT_TESTED`: deliberately outside confirmed scope.
- `NOT_APPLICABLE`: only a false conditional predicate.

`PENDING` is working state. Event status is the worst case, canonical layer,
tag row or mapped occurrence anomaly. Always label the aggregate as
`server segment`.
