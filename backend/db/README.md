# Database

Postgres / Supabase schema for the P1 data model (SPEC.md section 11):
`admins`, `jobs`, `job_blueprint_versions`, `reason_codes`.

## Files

- `schema.sql` — full current schema (canonical). The cumulative state after all
  migrations. Use it to bootstrap a fresh database or as a reference.
- `migrations/0001_jobs_and_blueprints.sql` — forward-only migration that creates
  the P1 tables, indexes and RLS flags.

Both target Postgres 13+ and rely on `pgcrypto`'s `gen_random_uuid()` (pre-installed
on Supabase; the scripts also `create extension if not exists pgcrypto`).

## Apply on Supabase

### Option A — SQL editor (quickest)

1. Open the Supabase project → **SQL Editor** → **New query**.
2. Paste the contents of `migrations/0001_jobs_and_blueprints.sql`.
3. **Run**.

For a brand-new database you can paste `schema.sql` instead — it produces the same
result.

### Option B — Supabase CLI / psql

```bash
# Using the Supabase CLI migration runner (place file under supabase/migrations or pass directly):
psql "$DATABASE_URL" -f backend/db/migrations/0001_jobs_and_blueprints.sql

# Or bootstrap a fresh database from the canonical schema:
psql "$DATABASE_URL" -f backend/db/schema.sql
```

`DATABASE_URL` is the connection string from Supabase → **Project Settings → Database**.

## Notes

- **Migrations are forward-only.** Re-running `0001` on a database that already has the
  tables will error (tables already exist) — that is expected. To re-apply on a throwaway
  database, drop the tables first.
- **RLS is enabled** on every table, but **no policies are defined yet**. With RLS on and no
  policies, non-service-role clients are denied all access; the backend uses the Supabase
  service key. Access policies (`super` vs `hiring_manager` RBAC) are added in a later phase
  (P7 hardening, SPEC sections 18 / 20).
- This phase uses an in-memory repository in the app; no runtime DB integration yet. The
  Supabase implementation is a later phase.
