---
name: gtm-server-recette
description: Execute expert GTM server-container acceptance recette using GTM Server Preview against a tracking plan or explicit server acceptance rules. Use to reconcile incoming HTTP requests, the claiming Client, generated Event Data, transformations, resolved server variables, server-tag configuration and firing, outgoing vendor requests and responses, consent propagation, occurrence anomalies, and Preview errors, with immediate per-event/per-layer verdicts and a validated XLSX. Excludes web GTM/dataLayer certification, browser transport certification, end-to-end client/server certification, container mutation or publication, vendor reporting, infrastructure load testing, and legal consent decisions.
---

# GTM Server Recette

Version: `1.0.0`

## North star

> Execute an expert GTM server-container recette using Server Preview against
> accepted tracking requirements. For every in-scope request and generated
> event, verify the exact incoming HTTP request, claiming Client, Event Data
> and transformations, resolved variables, expected server-tag configuration
> and firing behaviour, runtime parameters, outgoing vendor requests and
> responses, consent state, occurrence count, chronology and errors. Return
> immediate evidence-backed feedback per event and layer, omit nothing
> silently, and finish with a complete ordered status summary and validated
> workbook. Clearly limit every verdict to the server segment and never claim
> client-side or end-to-end correctness without corresponding evidence.

This first version certifies one GTM server container through Server Preview.
It may operate a website or another safe source to produce traffic, but it does
not inspect the dataLayer, web-container variables/tags, browser transport, or
source-system correctness. `PASS` therefore means `server segment certified`.

## One server-Preview workflow

Require a tracking plan or explicit acceptance rule and a target server
container/workspace. The acceptance source defines event semantics and any
declared destinations, transformations, consent, routing, occurrence, or
business rules. It never selects the evidence layers. A container export or
read-only configuration view is supporting context, not acceptance authority.

Test analytics tags by default and include exact plan-declared media
destinations. Expand to every relevant server tag or an explicit tag set only
when the analyst asks. Keep every detected exclusion visible.

Complete ordinary source journeys and forms with safe synthetic data when they
are needed to create server traffic. Pause only at protected authentication,
MFA, CAPTCHA, external verification, real payment, irreversible action, or a
genuinely verdict-changing ambiguity. Never retain credentials, Preview/debug
tokens, authorization or cookie headers, raw personal data, or synthetic
identity values in evidence, chat, JSON, or the workbook.

Do not change the web or server container, website, tagging server, routing,
or vendor configuration. A crafted request may be used only when the analyst
accepts that source method; label it clearly and never use it to certify the
real upstream integration.

## Fixed layer contract

For every executed case record these 21 canonical layers in this exact order:

1. `request_boundary`
2. `incoming_http_request`
3. `client_claim`
4. `generated_event`
5. `event_data`
6. `concerned_tag_inventory`
7. `server_variable`
8. `tag_configuration`
9. `tag_firing`
10. `tag_parameter`
11. `outgoing_http_request_when_applicable`
12. `outgoing_http_response_when_applicable`
13. `console_error`
14. `sensitive_data_scan`
15. `transformation_when_applicable`
16. `consent_when_applicable`
17. `trigger_logic_when_applicable`
18. `tag_sequence_when_applicable`
19. `business_rules_when_declared`
20. `regression_when_baseline_provided`
21. `conditional_scenarios_when_applicable`

Layers 1-10 and 13-14 are mandatory. Layers 11-12 are conditional on an
expected or observed outbound server request. Layers 15-21 are conditional on
their named predicate. A false predicate requires `NOT_APPLICABLE`, its reason,
and proof; a true predicate requires a normal verdict and direct evidence.
Never omit a canonical row.

For every in-scope server tag record these 11 sublayers:

1. `transformation_when_applicable`
2. `server_variable`
3. `tag_configuration`
4. `tag_firing`
5. `tag_parameter`
6. `outgoing_http_request_when_applicable`
7. `outgoing_http_response_when_applicable`
8. `consent_when_applicable`
9. `trigger_logic_when_applicable`
10. `tag_sequence_when_applicable`
11. `console_error`

Bind every tag row to the frozen tag identity and every request/event row to
its exact Preview identity. Do not use another tag, request, generated event,
or screenshot as substitute proof.

## Load references progressively

Always read:

- [inputs and outputs](references/01-orientation/inputs-outputs.md); and
- [evidence and comparison contract](references/03-judgement/evidence-and-comparison.md).

Before connecting or executing, read:

- [Server Preview operations](references/02-execution/server-preview-operations.md); and
- [coverage and request windows](references/02-execution/coverage-and-request-windows.md).

Before normalizing or validating JSON, read
[schema v1](references/03-judgement/schema-v1.md). Before exporting, read
[workbook architecture](references/03-judgement/workbook-architecture.md).
Use [operator commands](references/02-execution/operator-command-reference.md)
for the deterministic CLI sequence.
Consult [official sources](references/official-sources.md) when current Google
behaviour or a server concept needs confirmation.

## Execution workflow

### 0. Confirm readiness

Before opening client files or executing traffic, show at most five short
responsibility-labelled bullets:

- `Analyst`: provide the acceptance source and target server environment.
- `Codex`: after `READY`, normalize requirements and use the controlled browser.
- `Analyst`: complete protected GTM or source-system authentication if needed.
- `Shared`: confirm server container, workspace, Server Preview and source.
- `Codex`: execute all cases, give incremental feedback and build the XLSX.

Finish with `Reply READY to begin.` Do not repeatedly ask for permission for
ordinary, reversible synthetic journeys already inside the accepted run scope.

### 1. Normalize accepted requirements

Preserve source file, sheet, row/cell, section, hyperlinks, screenshots,
comments and original event order. Create one atomic requirement for every
accepted event field/value/type, request route, Client rule, Event Data rule,
transformation, variable, tag configuration, firing rule, runtime parameter,
outbound destination/parameter/response, consent rule, sequence, occurrence,
or business rule that is actually supplied or deterministically mapped.

Do not assume that a dataLayer path is an incoming-request or Event Data path.
Use an evidenced deterministic mapping or record the missing server-side
meaning as `REVIEW`. Missing tag columns do not remove Server Preview tag,
variable, runtime, outgoing-request or response inspection.

### 2. Build proportionate coverage

Create one case per applicable source interaction, route, branch, material
finite value, consent state expressly required, and server-routing variant.
Exhaust practical finite sets; otherwise document partitions and boundaries.
Register each case before generating traffic. Inventory concerned tags and
freeze tag scope before judging the case. A newly discovered material tag
requires an inventory revision and a fresh retained attempt.

Do not invent unrelated negative journeys. Detect unwanted requests/events by
classifying the complete observed request/event window. Execute an explicit
non-firing scenario only when acceptance requires it.

### 3. Establish Server Preview

Use an analyst-approved attached browser or dedicated controlled profile.
Confirm the exact GTM account, server container, workspace/version, server
container URL, Preview connection and traffic source. For ordinary browser
traffic, Server Preview and the source page normally need the same browser
context. Certify one server container per normalized run.

Record a connection epoch and the last visible request cursor before each
case. Treat a top-level incoming request and its generated child events as
different objects. One request can generate several events; the claiming
Client need not be the component that generated every Event Data object.

If Preview disconnects, preserve the last trustworthy cursor, block the open
attempt, reconnect, advance the epoch when numbering restarts, and repeat only
the affected safe action. Never call an event missing while capture was
unreliable.

### 4. Execute and capture every case

For each plan-ordered case:

1. Prove the intended container/workspace, Preview health and quiet baseline.
2. Save the before-request cursor and source state.
3. Perform one exact safe source action or accepted synthetic dispatch.
4. Prove source-action completion independently when it is observable.
5. Wait adaptively until relevant requests/events/outgoing calls settle.
6. Save the final cursor and classify every top-level request and child event.
7. For each concerned generated event inspect Request, Tags, Variables,
   Event Data and Console independently.
8. Open tag and request details to capture exact configuration, trigger,
   runtime values, outgoing request, response and transformation evidence.
9. Record all 21 canonical rows and every in-scope tag's 11 rows.
10. Validate, close and report the event before advancing.

Preserve failed source attempts and their request windows. Retry one evidenced
transient failure from a clean boundary; never collapse attempts.

### 5. Reconcile the non-substitutive server chain

Compare in this order:

```text
accepted requirement
-> request window, count, context and chronology
-> exact incoming HTTP request
-> claiming Client
-> every generated event under that request
-> raw generated Event Data
-> tag-specific transformation result
-> resolved server variables
-> frozen concerned-tag inventory
-> tag configuration
-> firing/non-firing and count
-> runtime tag parameters and types
-> outgoing HTTP request
-> outgoing vendor response
-> consent, trigger, sequence, console and declared rules
-> server-segment verdict
```

Each link is independent. An incoming request does not prove a Client claimed
it. A claimed request does not prove correct Event Data. A fired tag does not
prove correct runtime values or an outbound call. An outbound call does not
prove a successful response, attribution, ingestion or reporting.

Compare missing, `undefined`, `null`, empty and value states separately, with
exact JSON types. Transformations are tag-scoped: raw Event Data cannot replace
the transformed values exposed to a concerned tag.

When expected traffic is absent, use `BLOCKED` if upstream dispatch is not
independently proved. Use `FAIL` only when the expected dispatch to the server
endpoint and healthy Preview boundary are proved. A received but unclaimed
request is a server `FAIL`; unavailable downstream evidence is then explicit.

### 6. Judge and report incrementally

Use `PASS`, `FAIL`, `BLOCKED`, `REVIEW`, or `NOT_TESTED` for cases/events and
`NOT_APPLICABLE` only for a false conditional predicate. `PENDING` is working
state. The event result is the worst applicable case, layer, tag row or
occurrence anomaly.

After every event, return:

- aggregate event status, always labelled `server segment`;
- one status and concise reason for every canonical layer;
- one status and reason per in-scope tag and tag sublayer;
- every excluded detected tag and scope reason;
- occurrence anomalies and the first actionable broken link;
- exact source action, route and variant needed to retest each non-PASS case.

Continue automatically in original order after feedback. Do not wait until the
end to disclose defects.

### 7. Validate and export

Use the supplied scripts to scaffold results, create tag rows, validate,
generate event feedback and build the workbook. Final validation rejects
pending cases, missing layers, incomplete tag matrices, unclassified requests
or child events, invalid evidence links, unanchored comparisons, hidden worse
statuses, unsafe values, missing feedback, and an end-to-end claim.

Finish with every event once in original order and its server-segment status,
then provide the validated workbook. State client-side and upstream evidence
as outside this v1 certification boundary, not as silently tested or passed.
