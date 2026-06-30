-- Migration 0006 — least-privilege backend role + real RLS policies (P7 hardening).
-- Source of truth: SPEC.md sections 18, 19. Postgres / Supabase compatible.
-- Forward-only migration. Apply once, on top of 0005 (see backend/db/README.md).
-- Idempotent: safe to re-run (every statement is guarded).
-- Mirrored byte-for-byte in supabase/migrations/20260630120000_app_role_and_rls.sql
-- and appended to schema.sql — keep all three in sync if this changes.
--
-- The backend is the ONLY client that ever connects to this database directly
-- (no PostgREST / Supabase Auth path exists in this app). It previously connected
-- as the `postgres` superuser, which bypasses RLS entirely regardless of policies.
-- This migration creates a dedicated, non-superuser `app_backend` role, grants it
-- exactly the DML it needs, and adds one explicit RLS policy per table scoping
-- access to that role (every table was already RLS-enabled since 0001-0005, with
-- zero policies, which denied all access to non-superuser roles). Set the role's
-- password separately with backend/db/provision_app_role.py — never embed a
-- password in a committed migration.

do $$
begin
  if not exists (select from pg_roles where rolname = 'app_backend') then
    create role app_backend login;
  end if;
end
$$;

grant usage on schema public to app_backend;
grant select, insert, update, delete on all tables in schema public to app_backend;
grant usage, select on all sequences in schema public to app_backend;
alter default privileges in schema public grant select, insert, update, delete on tables to app_backend;
alter default privileges in schema public grant usage, select on sequences to app_backend;

-- One explicit "only app_backend" policy per table.
do $$
declare t text;
begin
  for t in
    select tablename from pg_tables
    where schemaname = 'public'
      and tablename in (
        'admins', 'jobs', 'job_blueprint_versions', 'reason_codes',
        'candidates', 'applications', 'resumes',
        'screening_reports', 'agent_evaluations',
        'interviews', 'interview_questions', 'interview_answers', 'interview_transcripts',
        'rubric_scores', 'final_decisions', 'human_decisions',
        'candidate_messages', 'audit_logs', 'system_events'
      )
  loop
    execute format('drop policy if exists app_backend_full_access on public.%I', t);
    execute format(
      'create policy app_backend_full_access on public.%I for all to app_backend using (true) with check (true)',
      t
    );
  end loop;
end
$$;
