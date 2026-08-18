# Inputs and outputs

## Essential inputs

Require only:

1. a tracking plan or explicit server-side acceptance rule; and
2. the target GTM server container environment.

Useful supporting inputs include the server container/workspace ID, tagging
server URL, source website/app/backend, test journey, known request paths,
expected Clients, server destinations, consent scenarios, screenshots,
container export, previous run and safe test identities. Infer supporting
details when the evidence can establish them; do not turn their absence into a
preflight blocker.

The acceptance source defines expected semantics. A GTM export, Preview state,
prior run or implementation comment can explain the current implementation but
cannot silently rewrite the accepted expectation.

## Accepted source boundaries

Normalize each expectation with exact provenance:

- `tracking_plan`
- `explicit_acceptance_rule`
- `server_routing_specification`
- `vendor_parameter_specification`
- `deterministic_mapping`

A deterministic mapping must name its input path, output path and transform.
Do not infer that a web dataLayer path is identical to a request query/body
path or generated Event Data path.

## Tag scope

Freeze one run-level value:

- `analytics_only`: default; includes analytics server tags and exact
  plan-declared media destinations;
- `all_relevant_server_tags`: only when explicitly requested; or
- `explicit_tag_set`: exact analyst-supplied tag identities.

Inventory detected excluded tags as `OUT_OF_SCOPE` with a reason. Do not create
an event-by-every-container-tag matrix.

## Certification scope

Every v1 run stores:

```json
"certification_scope": "server_container_preview_only"
```

The output may certify request reception and processing inside the server
container. It does not certify source generation, dataLayer, web GTM, browser
transport, destination ingestion, attribution or reporting.

## Deliverables

Produce:

- immediate per-event/per-layer/per-tag feedback during execution;
- normalized JSON retaining structured evidence and exact provenance;
- one validated XLSX with ordered summary, defects and detailed evidence.

Optional screenshots are supporting evidence. They never replace structured
Server Preview evidence.
