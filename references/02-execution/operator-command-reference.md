# Operator command reference

Run commands from the skill directory with Python 3.11 or later.

## Initialize

Create a compact specification using the structure in `schema-v1.md`, then:

```powershell
python -B scripts/server_recette.py init specification.json working-results.json
```

The initializer fixes skill/schema identity, server-only certification scope,
event order, one initial attempt per case and all 21 canonical rows.

## Freeze tag matrices

After registering every detected tag and setting `tag_inventory_complete`:

```powershell
python -B scripts/server_recette.py scaffold-tags working-results.json
```

This creates exactly 11 rows for every `IN_SCOPE` tag and none for excluded
tags. It is idempotent and refuses rows outside the frozen inventory.

## Preserve an interrupted attempt

Complete the interrupted attempt as a fully retained `BLOCKED` attempt, then
add a linked retry:

```powershell
python -B scripts/server_recette.py add-retry working-results.json `
  --case-id CASE-001 `
  --attempt-id CASE-001-A2 `
  --retry-of CASE-001-A1
```

The earlier attempt remains immutable evidence. Fill the fresh attempt after a
new Preview boundary; do not reuse request, occurrence or evidence IDs.

## Validate while working

```powershell
python -B scripts/server_recette.py validate working-results.json
```

Use final validation only after all events are closed:

```powershell
python -B scripts/server_recette.py validate working-results.json --final
```

## Close and report each event

After resolving every case/attempt/layer/tag row for the next plan event:

```powershell
python -B scripts/server_recette.py close-event working-results.json `
  --event-id EV-001
```

The command computes aggregate status, primary outcome and anomaly flags,
validates the complete event slice, stamps immediate feedback and prints every
layer and tag row. Events can close only in original order.

Reprint feedback without changing state:

```powershell
python -B scripts/server_recette.py feedback working-results.json --event-id EV-001
```

## Finish

After every event closes:

```powershell
python -B scripts/server_recette.py finish working-results.json server-recette.xlsx
```

The command performs strict validation, builds and reload-validates the XLSX,
then marks the normalized JSON `FINISHED`. Results and workbook paths must be
different.
