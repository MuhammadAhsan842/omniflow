# Ridgeline Construction scenario

Sister demo to **TechVentures** (`techventures_scenario.py`): same mechanics (**Twenty** optional + **Mailpit** required for full pass), different **construction** story.

## Narrative

| Phase | Story |
|-------|--------|
| **1** | Field tech **Tom** cannot **close** a safety observation — **403** (simulated by default, or real Twenty if `TWENTY_API_KEY_JANE` + `RIDGELINE_SIMULATE_FIELD_DENIAL=false`). |
| **2** | **Change order** **$180k** > **$50k** threshold → Mailpit approval email to **project exec** (`RIDGELINE_PROJECT_EXEC_EMAIL`). |
| **3** | **Twenty:** create **company** “Ridgeline Electric Co.” (or `PATCH` if `RIDGELINE_TWENTY_COMPANY_ID` set). Skips if CRM not configured. |
| **4** | **Pay app** email to AP with **integer cents**; Mailpit asserts `billing_amount_cents` and **$180,000.00** display. |

## Environment variables (`backend/.env`)

Shared with TechVentures:

- `TWENTY_SERVER_URL`, `TWENTY_API_KEY`, optional `TWENTY_API_KEY_JANE`
- `MAILPIT_SMTP_HOST`, `MAILPIT_SMTP_PORT`, `MAILPIT_HTTP_BASE`

Ridgeline-specific (defaults in `src/config.py`):

- `RIDGELINE_SIMULATE_FIELD_DENIAL` (default `true`)
- `RIDGELINE_CO_THRESHOLD_USD` (default `50000`)
- `RIDGELINE_CO_AMOUNT_USD` (default `180000`)
- `RIDGELINE_PROJECT_EXEC_EMAIL`, `RIDGELINE_AP_EMAIL`
- `RIDGELINE_TWENTY_COMPANY_ID` — optional existing UUID to PATCH instead of create

## Run

```bash
cd backend
docker compose --profile techventures up -d mailpit   # if not running
PYTHONPATH=src python scripts/run_ridgeline_twenty_mailpit.py
```

Exit code **0** = all phases passed.

## Tests

From `backend/` (uses `pythonpath` in `pyproject.toml`):

```bash
cd backend && ./venv/bin/pytest tests/test_ridgeline_construction_scenario.py -q
```
