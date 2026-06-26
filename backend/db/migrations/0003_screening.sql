-- Migration 0003 — screening reports and agent evaluations (P3 resume screening)
-- Source of truth: SPEC.md section 11. Postgres / Supabase compatible.
-- Forward-only migration. Apply once, on top of 0002 (see backend/db/README.md).

create extension if not exists pgcrypto;

-- screening_reports: the consolidated resume-screening outcome for an application
-- (equal-weight HR + Senior agents combined). One row per screening run.
create table screening_reports (
    id uuid primary key default gen_random_uuid(),
    application_id uuid references applications(id) on delete cascade,
    hr_score numeric,
    senior_score numeric,
    total_score numeric,
    recommendation text,
    confidence numeric,
    partial boolean default false,
    strengths jsonb,
    weaknesses jsonb,
    gaps jsonb,
    missing_must jsonb,
    risks jsonb,
    reason_codes jsonb,
    quotes jsonb,
    created_at timestamptz default now()
);

-- agent_evaluations: per-agent screening output. Agents run independently and at
-- equal weight; one row per agent (e.g. HR, Senior) per screening run.
create table agent_evaluations (
    id uuid primary key default gen_random_uuid(),
    application_id uuid references applications(id) on delete cascade,
    stage text,
    agent_name text,
    crew_name text,
    score numeric,
    recommendation text,
    confidence numeric,
    reasoning text,
    positive_indicators jsonb,
    negative_indicators jsonb,
    reason_codes jsonb,
    quotes jsonb,
    partial boolean default false,
    created_at timestamptz default now()
);

-- Indexes for foreign-key lookups.
create index idx_screening_reports_application_id on screening_reports (application_id);
create index idx_agent_evaluations_application_id on agent_evaluations (application_id);

-- Row Level Security enabled now; access policies are defined in a later phase (P7 hardening).
alter table screening_reports enable row level security;
alter table agent_evaluations enable row level security;
