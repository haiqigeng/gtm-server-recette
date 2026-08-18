# Workbook architecture

Build the report with:

```powershell
python -B scripts/server_recette.py report results.json server-recette.xlsx --strict
```

The workbook contains these sheets in order:

1. `Summary`
2. `Defects`
3. `Requirements`
4. `Cases`
5. `Request Stream`
6. `Event Data`
7. `Layer Verdicts`
8. `Tag Evidence`
9. `Outgoing HTTP`
10. `Consent & Transform`
11. `Console & Privacy`
12. `Blockers`
13. `Evidence Catalogue`
14. `Run Context`

`Summary` lists every event once in original plan order with the explicit
certification label `server segment`, aggregate status, executed/total cases,
primary outcome, anomalies, concise reason and exact retest.

`Defects` contains one concise actionable row for every non-PASS layer, tag row
and occurrence anomaly: event/case, request/occurrence/tag, failed layer,
expected/observed safe comparison, reason, evidence, blocker and retest.

`Requirements` preserves every atomic accepted requirement, source coordinate,
target server layer, expected state/value/type, rolled-up status and exact
evidence linkage. It prevents a passed event summary from hiding an untested
tracking-plan row.

`Cases` preserves each source action, variant, source-proof boundary, execution
status, completion signal, connection epoch, request cursors, settlement,
inventory revision and aggregate status.

`Request Stream` keeps top-level requests and generated child events distinct
while showing their parent link, indexes, Client, classification and evidence.
`Event Data` exports safe structured comparison rows without flattening raw
Event Data into the incoming request.

`Layer Verdicts` is the omission-control surface: exactly one row per
case/canonical layer plus one per tag sublayer. `Tag Evidence` adds frozen tag
identity, scope, template, delivery and destination context.

`Outgoing HTTP` shows the exact generating tag, outgoing request ID, endpoint,
safe parameters, count, response status/body state and evidence. It must not
claim vendor ingestion or reporting.

Keep every sheet even when it has no data rows. Freeze headers, apply filters,
use readable widths and status colours, and write every string as literal text
so values beginning with `=`, `+`, `-` or `@` cannot execute as formulas.

Excel cells cannot exceed 32,767 characters. Split long serialized structured
values into explicit `[part i/n]` continuation rows or fail with an actionable
message. Reload the completed workbook and verify sheet order, filters, frozen
headers, cell lengths and server-only certification wording before delivery.
