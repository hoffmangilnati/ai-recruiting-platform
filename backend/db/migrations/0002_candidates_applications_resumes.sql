-- Migration 0002 — candidates, applications and resumes (P2 candidate intake)
-- Source of truth: SPEC.md section 11; status lifecycle from SPEC.md appendix א' (section 20).
-- Forward-only migration. Apply once, on top of 0001 (see backend/db/README.md).

create extension if not exists pgcrypto;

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

-- Indexes for foreign-key lookups.
create index idx_applications_job_id on applications (job_id);
create index idx_applications_candidate_id on applications (candidate_id);
create index idx_resumes_application_id on resumes (application_id);

-- Row Level Security enabled now; access policies are defined in a later phase (P7 hardening).
alter table candidates enable row level security;
alter table applications enable row level security;
alter table resumes enable row level security;
