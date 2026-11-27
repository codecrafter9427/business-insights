# Business Insights — Backup & restore

Local/demo guidance only. No paid backup SaaS.

## What to back up

| Asset | Location | Notes |
|-------|----------|--------|
| PostgreSQL data | Docker volume for compose Postgres (`5437` / `business_insights`) | Primary store: orgs, datasets, KPIs, alerts, **connector connections/creds/sync runs** |
| Env secrets | `.env` (never commit) | `DEMO_SECRET_KEY`, `CONNECTOR_CREDENTIALS_KEY`, DB password |
| Migrations | `backend/alembic/versions/` | Schema history including M6 connectors (`20261127_0002`) |

Connector API tokens are **encrypted at rest** (`CONNECTOR_CREDENTIALS_KEY`). Losing that key makes stored credentials unreadable — rotate by reconnecting each sibling.

## Dump (Docker)

```bash
cd products/business-insights
docker compose exec -T postgres pg_dump -U insights business_insights > backup_insights_YYYYMMDD.sql
```

## Restore

```bash
docker compose up -d
# wait for healthy Postgres
docker compose exec -T postgres psql -U insights business_insights < backup_insights_YYYYMMDD.sql
cd backend && alembic upgrade head
```

## Demo reset vs backup

- **Demo reset** (`POST /api/v1/demo/reset` or `python -m scripts.seed`) wipes demo orgs including connectors and re-seeds fictional data.
- Restoring a SQL dump restores whatever was captured (including connector ciphertext).

## Production notes (not implemented in M6)

- Prefer managed Postgres PITR / snapshots.
- Store `CONNECTOR_CREDENTIALS_KEY` in a secret manager; rotate with re-connect.
- Do not log connector tokens or dump them into support tickets.
