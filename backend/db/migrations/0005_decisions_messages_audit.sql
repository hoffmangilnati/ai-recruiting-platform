-- Migration 0005 — final/human decisions, candidate messages, audit (P5, P6).
-- Source of truth: SPEC.md section 11. Postgres / Supabase compatible.
-- Forward-only migration. Apply once, on top of 0004 (see backend/db/README.md).

create extension if not exists pgcrypto;

-- final_decisions: the deterministic final outcome per application (SPEC 7.6).
-- outcome = accepted | rejected | borderline; decided_by = auto | human | pending.
create table final_decisions (
    id uuid primary key default gen_random_uuid(),
    application_id uuid references applications(id) on delete cascade,
    outcome text check (outcome in ('accepted', 'rejected', 'borderline')),
    decided_by text check (decided_by in ('auto', 'human', 'pending')),
    final_score numeric,
    confidence numeric,
    partial_info boolean default false,
    reason_codes jsonb,
    summary jsonb,
    created_at timestamptz default now()
);

-- human_decisions: an admin's explicit HITL call (decision 2). Append-only.
create table human_decisions (
    id uuid primary key default gen_random_uuid(),
    application_id uuid references applications(id) on delete cascade,
    stage text,
    decision text check (decision in ('accept', 'reject', 'continue')),
    admin_id uuid references admins(id),
    created_at timestamptz default now()
);

-- candidate_messages: accept/reject draft, sent only after admin approval (decision 4).
create table candidate_messages (
    id uuid primary key default gen_random_uuid(),
    application_id uuid references applications(id) on delete cascade,
    type text check (type in ('accept', 'reject')),
    body text,
    status text not null default 'draft' check (status in ('draft', 'sent')),
    sent_by text,
    sent_at timestamptz,
    created_at timestamptz default now()
);

-- audit_logs: append-only trail of pipeline actions / LLM calls (SPEC 17).
create table audit_logs (
    id uuid primary key default gen_random_uuid(),
    application_id uuid references applications(id) on delete cascade,
    stage text,
    action text,
    agent text,
    crew text,
    model text,
    detail jsonb,
    ts timestamptz default now()
);

-- system_events: infrastructure/error events (SPEC 17).
create table system_events (
    id uuid primary key default gen_random_uuid(),
    type text,
    level text,
    payload jsonb,
    ts timestamptz default now()
);

-- Indexes for foreign-key lookups.
create index idx_final_decisions_application_id on final_decisions (application_id);
create index idx_human_decisions_application_id on human_decisions (application_id);
create index idx_candidate_messages_application_id on candidate_messages (application_id);
create index idx_audit_logs_application_id on audit_logs (application_id);

-- Row Level Security enabled now; access policies are defined in a later phase (P7 hardening).
alter table final_decisions enable row level security;
alter table human_decisions enable row level security;
alter table candidate_messages enable row level security;
alter table audit_logs enable row level security;
alter table system_events enable row level security;
