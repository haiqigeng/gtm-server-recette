# Contributing

Use synthetic fixtures only. Never commit client traffic, domains, container
IDs, Preview tokens, headers, cookies, screenshots, credentials, personal data,
workbooks, or generated run output.

## Versioning

Use semantic `v` versioning:

- Store `MAJOR.MINOR.PATCH` in `pyproject.toml`; the current release is `1.0.0`.
- Use `v1.0.0` for the tag and `gtm-server-recette-v1.0.0.zip` for the asset.
- Increment PATCH for compatible fixes, MINOR for compatible features, and
  MAJOR for incompatible contracts.

Before opening a pull request, run:

```powershell
python -m pip install -e ".[dev]"
python -m ruff check --no-cache .
python -m ruff format --check .
python -m unittest discover -s tests -v
python -B scripts/check_release.py --tag v1.0.0
```

Changes to verdict logic require a synthetic regression that fails before the
change and passes after it. Preserve all independent request, Client, Event
Data, transformation, variable, tag, outbound request/response, consent, and
error verdicts; never let one layer substitute for another.

Keep this repository limited to server-container Preview acceptance. Do not
add web dataLayer, web-container, browser-network, end-to-end orchestration,
container mutation, publication, vendor reporting, or legal-decision scope.
