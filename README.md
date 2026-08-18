# GTM Server Recette

[![Latest release](https://img.shields.io/github/v/release/haiqigeng/gtm-server-recette?sort=semver)](https://github.com/haiqigeng/gtm-server-recette/releases/latest)
[![CI](https://github.com/haiqigeng/gtm-server-recette/actions/workflows/ci.yml/badge.svg)](https://github.com/haiqigeng/gtm-server-recette/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

## Current release

[v1.0.0](https://github.com/haiqigeng/gtm-server-recette/releases/tag/v1.0.0)
is the current supported release. Download the validated package:
[gtm-server-recette-v1.0.0.zip](https://github.com/haiqigeng/gtm-server-recette/releases/download/v1.0.0/gtm-server-recette-v1.0.0.zip).

This first release certifies one GTM server container through Server Preview.
It intentionally stops at the server-container boundary.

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

## Scope

The skill inspects the server chain from incoming request to outgoing vendor
response. It covers the claiming Client, generated child events, Event Data,
transformations, server variables, tag configuration and firing, runtime tag
parameters, consent, trigger and sequence logic, occurrence anomalies, and
Preview Console errors.

It does not certify the website dataLayer, a web GTM container, browser
transport, source-system correctness, vendor ingestion/reporting, or the full
client-to-server journey. A PASS is always labelled **server segment**.

## Evidence contract

Every executed case contains all 21 canonical layer rows. Every in-scope
server tag contains all 11 tag-sublayer rows. Mandatory layers require direct
Server Preview evidence; conditional layers require either direct evidence or
an evidenced `NOT_APPLICABLE` predicate. A later correct layer never repairs
an earlier mismatch.

The core comparison is:

```text
accepted requirement
-> request window and exact incoming HTTP request
-> claiming Client and generated Event Data
-> tag-scoped transformations and server variables
-> tag configuration, firing and runtime values
-> outgoing request and vendor response
-> consent, trigger, sequence, console and declared rules
-> server-segment verdict
```

## Inputs and outputs

Required inputs are a tracking plan or explicit server acceptance rule plus
the target server container environment. A container export, source journey,
routing specification, prior run, screenshots, and vendor documentation are
supporting inputs only.

The skill returns immediate per-event/per-layer/per-tag feedback, normalized
JSON with redacted evidence provenance, and a validated XLSX with 14 sheets.

## Run

Install the deterministic dependency set:

```powershell
python -m pip install -e ".[dev]"
```

Initialize, validate, close, and export a synthetic run:

```powershell
python -B scripts/server_recette.py init specification.json results.json
python -B scripts/server_recette.py scaffold-tags results.json
python -B scripts/server_recette.py validate results.json
python -B scripts/server_recette.py close-event results.json --event-id EVT-001
python -B scripts/server_recette.py finish results.json server-recette.xlsx
```

Build and verify a release artifact:

```powershell
python -B scripts/build_skill_package.py --output dist/gtm-server-recette-v1.0.0.zip
python -B scripts/verify_release_artifact.py dist/gtm-server-recette-v1.0.0.zip
```

## Repository map

- `SKILL.md`: activation, North Star, fixed layers, and execution workflow.
- `references/`: server-specific inputs, Preview operations, evidence rules,
  schema, workbook, and official Google sources.
- `scripts/`: normalized contract, operator, report builder, and package checks.
- `tests/`: synthetic contract, workbook, integrity, and release regressions.

## Release checks

```powershell
python -m ruff check --no-cache .
python -m ruff format --check .
python -m unittest discover -s tests -v
python -B scripts/check_release.py --tag v1.0.0
```

Never commit client requests, Preview tokens, headers, cookies, credentials,
personal data, container IDs, domains, screenshots, workbooks, or run output.

Licensed under the MIT License.
