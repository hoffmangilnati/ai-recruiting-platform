-- schema.sql — full current database schema (canonical).
-- Represents the cumulative state after applying all migrations through 0002.
-- Source of truth: SPEC.md section 11. Postgres / Supabase compatible.
-- Use this file as a reference / to bootstrap a fresh database. Production
-- changes go through numbered files in backend/db/migrations.

create extension if not exists pgcrypto;

-- admins: platform administrators (linked to Supabase Auth via auth_user_id).
create table admins (
    id uuid primary key default gen_random_uuid(),
    auth_user_id uuid,
    email text,
    name text,
    role text check (role in ('super', 'hiring_manager')),
    created_at timestamptz default now()
);

-- jobs: open/closed positions. current_version_no points at the active blueprint version.
create table jobs (
    id uuid primary key,
    title text not null,
    status text not null default 'open' check (status in ('open', 'closed')),
    current_version_no int,
    created_by uuid references admins(id),
    created_at timestamptz default now(),
    updated_at timestamptz default now()
);

-- job_blueprint_versions: frozen, versioned blueprint content (SPEC section 8) stored as jsonb.
create table job_blueprint_versions (
    id uuid primary key,
    job_id uuid not null references jobs(id) on delete cascade,
    version_no int not null,
    payload jsonb not null,
    is_active boolean not null default true,
    created_at timestamptz default now(),
    unique (job_id, version_no)
);

-- reason_codes: global taxonomy or per-blueprint reason codes.
create table reason_codes (
    id uuid primary key,
    scope text not null default 'global' check (scope in ('global', 'blueprint')),
    job_id uuid references jobs(id),
    code text not null,
    description text,
    category text,
    created_at timestamptz default now()
);

-- candidates: people who applied. Details may be supplied by the form or extracted
-- from the CV; no candidate account/login. source = 'form' | 'cv'.
create table candidates (
    id uuid primary key default gen_random_uuid(),
    full_name text,
    email text,
    phone text,
    source text default 'form',
    created_at timestamptz default now()
);

-- applications: a candidate's application to exactly one job, pinned to the blueprint
-- version that was active at submission time. status follows the Candidate Lifecycle.
create table applications (
    id uuid primary key,
    candidate_id uuid references candidates(id),
    job_id uuid references jobs(id),
    blueprint_version_no int,
    status text not null default 'Applied' check (status in (
        'Applied',
        'Resume Screening In Progress',
        'Awaiting Human Review 1',
        'Rejected After Screening',
        'First Interview Pending',
        'First Interview In Progress',
        'Awaiting Human Review 2',
        'Rejected After First Interview',
        'Executive Interview Pending',
        'Executive Interview In Progress',
        'Final Decision Pending',
        'Final Human Review Pending',
        'Accepted',
        'Rejected',
        'Process Completed'
    )),
    availability text,
    salary_expectation text,
    note text,
    consent_at timestamptz,
    current_score numeric,
    created_at timestamptz default now(),
    updated_at timestamptz default now()
);

-- resumes: the uploaded CV for an application, plus extracted text and parse status.
create table resumes (
    id uuid primary key,
    application_id uuid references applications(id) on delete cascade,
    storage_path text,
    file_type text,
    extracted_text text,
    parse_status text,
    created_at timestamptz default now()
);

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
create index idx_job_blueprint_versions_job_id on job_blueprint_versions (job_id);
create index idx_reason_codes_job_id on reason_codes (job_id);
create index idx_applications_job_id on applications (job_id);
create index idx_applications_candidate_id on applications (candidate_id);
create index idx_resumes_application_id on resumes (application_id);
create index idx_screening_reports_application_id on screening_reports (application_id);
create index idx_agent_evaluations_application_id on agent_evaluations (application_id);

-- At most one active blueprint version per job.
create unique index uq_job_active_blueprint_version
    on job_blueprint_versions (job_id)
    where is_active;

-- Row Level Security enabled now; access policies are defined in a later phase (P7 hardening).
alter table admins enable row level security;
alter table jobs enable row level security;
alter table job_blueprint_versions enable row level security;
alter table reason_codes enable row level security;
alter table candidates enable row level security;
alter table applications enable row level security;
alter table resumes enable row level security;
alter table screening_reports enable row level security;
alter table agent_evaluations enable row level security;
