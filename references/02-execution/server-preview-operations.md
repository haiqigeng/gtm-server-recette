# GTM Server Preview operations

## Connect the controlled session

Choose, in order:

1. an analyst-approved attached browser exposing the intended signed-in GTM
   and source tabs;
2. a dedicated persistent browser profile; or
3. a new controlled session in which the analyst signs in manually.

Do not copy browser cookies, login databases, credentials, GTM Preview tokens
or debug headers between profiles.

Confirm and record:

- GTM account and exact server container ID;
- workspace or version being previewed;
- server container URL/custom domain;
- Preview connection and selected server container;
- source website/app/backend and source method;
- connection epoch and current top-level request cursor.

For ordinary browser-generated traffic, open Server Preview and generate the
traffic from the same browser context unless an advanced Preview-routing method
is deliberately configured. A visible Preview page without incoming lifecycle
traffic is not sufficient readiness proof.

## Understand the Preview hierarchy

The left rail contains top-level incoming HTTP requests. A claimed request can
have zero, one or several generated event children. GA4 can bundle several
events in one `collect` request. Keep these identities separate:

```text
connection_epoch + request_index       -> incoming request
connection_epoch + request_index + child_event_index -> generated event
```

Do not use an event name alone as identity. The same event can occur several
times and several events can share one request.

Only one Client can claim a request. The claiming Client is not necessarily the
logic that generated every Event Data object. Capture both facts independently.

## Capture each Preview surface

For the selected top-level request capture:

- **Incoming HTTP Request**: method, path, safe relevant query/body fields and
  response context;
- **Client**: exact claiming Client or positive unclaimed state;
- **Outgoing HTTP Requests**: request identity, generating tag, endpoint,
  method, safe parameters and response link.

For every generated child event capture:

- **Event Data**: exact structured values, states and JSON types;
- **Variables**: relevant variable name, variable type, return type and value;
- **Tags**: fired/not-fired state, count, configuration, triggers and errors;
- **Tag details**: runtime properties, tag-scoped transformed view and outgoing
  requests;
- **Console**: every relevant error and source.

Open detail drawers. A tag-card title or green firing icon is not enough to
certify its configuration, runtime values, outgoing call or response.

## Request-window procedure

Before traffic:

1. rediscover the Preview and source surfaces by stable identity;
2. confirm container/workspace/URL and connection health;
3. record the last top-level request index;
4. wait for a quiet relevant stream; and
5. record source state and any independently visible completion baseline.

After the source action:

1. retain every new top-level request, not only the expected one;
2. retain all child events under each request;
3. restart the quiet window after every relevant request/event/outgoing call;
4. save the final cursor and observed counts; and
5. classify the complete window before clearing history or proceeding.

Use adaptive quiet periods and a bounded timeout. An unsettled stream cannot
prove absence, count or deduplication.

## Disconnect and recovery

If Preview disconnects, the selected container changes, request indexes reset,
or the source leaves the controlled context:

1. stop assigning implementation verdicts;
2. preserve the last trustworthy cursor and partial window;
3. mark the attempt interrupted and affected layers `BLOCKED`;
4. reconnect the same server container/workspace and source context;
5. advance `connection_epoch` when request numbering restarts;
6. restore a clean source checkpoint; and
7. retry only the affected safe case with a new attempt identity.

Retain both attempts. Never erase an interrupted window or call a request
missing when Preview health was uncertain.

## Missing traffic

Server Preview alone cannot locate an unobserved request upstream. Apply:

- source dispatch not independently proved: `BLOCKED — upstream request not
  observed in Server Preview`;
- direct dispatch to the server endpoint and healthy Preview proved: `FAIL` if
  the expected request is absent;
- request received but unclaimed: `client_claim = FAIL`;
- request claimed but no expected child event: `generated_event = FAIL`;
- source action itself could not be completed: case `BLOCKED`, not a tracking
  defect.

Recommend client-side investigation when appropriate, but do not perform or
claim it in v1.

## Safe evidence handling

Inspect sensitive fields when needed for the verdict, but export only safe
states, hashes or markers. Never store:

- `Authorization`, `Cookie`, `Set-Cookie` or Preview/debug tokens;
- raw email, phone, postal address, name, user ID or IP address;
- credentials or synthetic identity values;
- complete request headers or unredacted request URLs containing user data.

Use markers such as `[REDACTED:EMAIL]` and a comparison basis such as
`normalized SHA-256 value matched`; do not copy the underlying value.
