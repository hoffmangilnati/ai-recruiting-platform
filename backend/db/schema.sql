-- schema.sql — full current database schema (canonical).
-- Represents the cumulative state after applying all migrations through 0001.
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

-- Indexes for foreign-key lookups.
create index idx_job_blueprint_versions_job_id on job_blueprint_versions (job_id);
create index idx_reason_codes_job_id on reason_codes (job_id);

-- At most one active blueprint version per job.
create unique index uq_job_active_blueprint_version
    on job_blueprint_versions (job_id)
    where is_active;

-- Row Level Security enabled now; access policies are defined in a later phase (P7 hardening).
alter table admins enable row level security;
alter table jobs enable row level security;
alter table job_blueprint_versions enable row level security;
alter table reason_codes enable row level security;
