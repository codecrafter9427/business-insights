# Business Insights — Backup & restore

Local/demo guidance only. No paid backup SaaS. Not a GA/disaster-recovery certification.

## What to back up

| Asset | Location | Notes |
|-------|----------|--------|
| PostgreSQL data | Docker volume for compose Postgres (`5437` / `business_insights`) | Primary store: orgs, datasets, KPIs, alerts, **connector connections/creds/sync runs** |
| Env secrets | `.env` (never commit) | `DEMO_SECRET_KEY`, `CONNECTOR_CREDENTIALS_KEY`, DB password |
| Migrations | `backend/alembic/versions/` | Schema history including M6 connectors (`20261127_0002`) |

Connector API tokens are **encrypted at rest** (`CONNECTOR_CREDENTIALS_KEY`). Losing that key makes stored credentials unreadable — rotate by reconnecting each sibling (see [CONNECTORS.md](./CONNECTORS.md)).

## Before enabling connectors (pilot)

1. Confirm `CONNECTORS_ENABLED=false` demos still work (seed/CSV).
2. Dump Postgres (below).
3. Set a **unique** `CONNECTOR_CREDENTIALS_KEY` (≥24 chars, not a placeholder).
4. Set `CONNECTORS_ENABLED=true` and restart API.
5. Verify `GET /ready` → `database=ok`, `connector_vault=ok`.
6. Connect siblings and sync; keep the dump until pilot sign-off.

## Dump (Docker)

```bash
cd products/business-insights
docker compose exec -T postgres pg_dump -U insights business_insights > backup_insights_YYYYMMDD.sql
```

## Restore

```bash
cd products/business-insights
docker compose up -d
# wait for healthy Postgres
docker compose exec -T postgres psql -U insights business_insights < backup_insights_YYYYMMDD.sql
cd backend && alembic upgrade head
```

### Rollback (connectors pilot)

1. Set `CONNECTORS_ENABLED=false` (and optionally restore prior `.env`).
2. Restart API — seed/CSV path returns; connector mutations blocked.
3. If schema/data was damaged: restore SQL dump, then `alembic upgrade head`.
4. Demo reset (`POST /api/v1/demo/reset`) clears connectors + re-seeds (destructive to demo orgs).

## Demo reset vs backup

- **Demo reset** (`POST /api/v1/demo/reset` or seed scripts) wipes demo orgs including connectors and re-seeds fictional data.
- Restoring a SQL dump restores whatever was captured (including connector ciphertext).

## Sync-run retention

Retain `connector_sync_runs` ~**90 days** (`CONNECTOR_SYNC_RUN_RETENTION_DAYS`). Prune manually in maintenance; backup first.

## Production notes (not implemented as managed service)

- Prefer managed Postgres PITR / snapshots.
- Store `CONNECTOR_CREDENTIALS_KEY` in a secret manager; rotate with re-connect.
- Do not log connector tokens or dump them into support tickets.
- Probes: `GET /health` (liveness), `GET /ready` (DB + vault when connectors on).
