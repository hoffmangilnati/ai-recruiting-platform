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
- **RLS is enabled and policy-backed (P7 hardening, `migrations/0006_app_role_and_rls.sql`).**
  The backend connects as a dedicated, non-superuser `app_backend` Postgres role (provisioned
  via `provision_app_role.py`) instead of the `postgres` superuser — the superuser connection
  used until P7 bypassed RLS entirely regardless of policies. Every table has one explicit
  `app_backend_full_access` policy; no other role can read or write any table. Per-admin
  `super` vs `hiring_manager` RBAC (real Supabase Auth, multiple authenticated identities) is
  still out of MVP scope (PLAN.md decision #7) — `app_backend` is the single role the backend
  uses for all its own DB access, which is what today's single shared-admin-token auth model
  (`app/auth.py`) actually needs.
- **Adding a new table?** `0006_app_role_and_rls.sql`'s default-privileges grant covers future
  tables automatically, but its RLS policy loop does not — a new RLS-enabled table with no
  policy denies `app_backend` too (fails closed, but breaks the app). Add a matching
  `create policy app_backend_full_access on public.<table> for all to app_backend using (true)
  with check (true);` in the same migration that creates the table.
- The app uses in-memory repositories by default (`DATABASE_URL` unset); setting it switches
  the factory (`app/repositories/factory.py`) to the Postgres-backed repositories.
