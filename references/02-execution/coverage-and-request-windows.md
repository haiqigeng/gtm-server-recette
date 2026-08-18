# Coverage and request windows

## Build cases from accepted semantics and actual source paths

Preserve original plan order. For each event enumerate every applicable:

- source interaction or backend action;
- placement or route that materially changes request/Event Data;
- finite value or quantity that changes server processing;
- consent state explicitly required by acceptance;
- expected Client/routing branch;
- transformation branch;
- destination or tag branch;
- authenticated/user-state branch; and
- responsive, experiment or personalized branch when materially different.

Use supplied journeys, URLs and screenshots first. Otherwise inspect the real
source system to identify the action. Execute actual source interactions;
discovery evidence is not execution evidence.

Do not sample one representative placement when several elements are accepted
as separate event sources. Exhaust practical finite sets. For large spaces,
record partitions, boundaries and the risk-based combinations actually run.

## Request and event occurrence ledger

For every action window record all top-level requests and all generated child
events. Classify each relevant occurrence as:

- `expected`
- `companion`
- `duplicate`
- `premature`
- `delayed`
- `wrong_order`
- `wrong_context`
- `unplanned_relevant`

Map each child event to its parent request and each outgoing call to the exact
tag and generated event that produced it. Never flatten a bundled request into
one event or attach one outgoing call to every child.

Inspect infrastructure/script-serving requests only when they affect routing,
Client claiming, tag execution or a declared requirement. Do not mechanically
retain irrelevant health checks or library requests.

## Count and chronology

Evaluate two independent questions:

1. Did every accepted case produce the expected request/event count?
2. Did every observed relevant request/event occur only in an accepted
   context, order and count?

A correct payload can still fail for duplicate, premature, delayed,
wrong-order or wrong-context occurrence. Do not invent arbitrary negative
journeys; detect these anomalies within the complete positive-journey stream.

## Source completion and retry

When the source UI is used, prove completion independently through URL, visible
state, control value or success message. Do not use the expected server event
as proof that the source action completed.

Preserve every failed attempt and its request window. Retry once after a clean
baseline for an evidenced transient source/control failure. Further retries
require a concrete reason. Never merge attempts or discard traffic from a
failed action.

## Tag inventory

Before the first attempt for a case, inventory every detected concerned server
tag and freeze:

- stable `tag_id` and exact name;
- container ID;
- category (`analytics`, `media`, `utility`, `other`);
- template type and vendor family;
- delivery (`outgoing_http`, `local_only`, `unknown`);
- destination identity when visible;
- scope status and reason; and
- direct inventory evidence.

If a material tag appears later, preserve the prior inventory revision, revise
the card and rerun the case. Do not validate old evidence against a new tag
inventory.

## Consent scenarios

Test natural consent values received by the server. Run granted/denied/partial
branches only when accepted requirements call for them. v1 verifies the
consent parameters in the incoming request/Event Data and the resulting
server-tag behaviour; it does not certify the CMP, web Consent Mode commands or
browser storage.
