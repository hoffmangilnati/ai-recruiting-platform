-- schema.sql — full current database schema (canonical).
-- Represents the cumulative state after applying all migrations through 0005.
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

-- interviews: one stage's chat session for an application (SPEC 7.3, appendix ב').
create table interviews (
    id uuid primary key default gen_random_uuid(),
    application_id uuid references applications(id) on delete cascade,
    stage text not null check (stage in ('first', 'executive')),
    status text not null default 'Not Started' check (status in (
        'Not Started',
        'In Progress',
        'Completed',
        'Timed Out',
        'Partially Completed',
        'Evaluation In Progress',
        'Evaluated',
        'Failed'
    )),
    current_index int not null default 0,
    started_at timestamptz,
    ended_at timestamptz,
    partial boolean not null default false,
    created_at timestamptz default now()
);

-- interview_questions: the fixed blueprint questions served, in order. served_at
-- anchors the server-side 3-minute timer (SPEC 16).
create table interview_questions (
    id uuid primary key default gen_random_uuid(),
    interview_id uuid references interviews(id) on delete cascade,
    blueprint_question_id text,
    question_order int not null,
    owner_agent text,
    text text,
    rubric_id text,
    served_at timestamptz
);

-- interview_answers: the candidate's answer per question (No Answer => answered=false).
create table interview_answers (
    id uuid primary key default gen_random_uuid(),
    question_id uuid references interview_questions(id) on delete cascade,
    answer_text text default '',
    answered boolean not null default false,
    time_spent_sec int
);

-- interview_transcripts: the full Q&A log for an interview (SPEC 11).
create table interview_transcripts (
    id uuid primary key default gen_random_uuid(),
    interview_id uuid references interviews(id) on delete cascade,
    transcript jsonb,
    created_at timestamptz default now()
);

-- agent_evaluations: per-agent output for screening (interview_id null) and for
-- interviews (linked to an interview). Agents run independently and equal-weight.
create table agent_evaluations (
    id uuid primary key default gen_random_uuid(),
    application_id uuid references applications(id) on delete cascade,
    interview_id uuid references interviews(id) on delete cascade,
    stage text,
    agent_name text,
    crew_name text,
    score numeric,
    overall_score numeric,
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

-- rubric_scores: per-criterion score (1-5) for one agent evaluation, backed by quotes.
create table rubric_scores (
    id uuid primary key default gen_random_uuid(),
    agent_evaluation_id uuid references agent_evaluations(id) on delete cascade,
    blueprint_question_id text,
    criterion_name text,
    score numeric,
    reasoning text,
    positive_indicators jsonb,
    negative_indicators jsonb,
    quotes jsonb
);

-- final_decisions: the deterministic final outcome per application (SPEC 7.6).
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
create index idx_job_blueprint_versions_job_id on job_blueprint_versions (job_id);
create index idx_reason_codes_job_id on reason_codes (job_id);
create index idx_applications_job_id on applications (job_id);
create index idx_applications_candidate_id on applications (candidate_id);
create index idx_resumes_application_id on resumes (application_id);
create index idx_screening_reports_application_id on screening_reports (application_id);
create index idx_agent_evaluations_application_id on agent_evaluations (application_id);
create index idx_agent_evaluations_interview_id on agent_evaluations (interview_id);
create index idx_interviews_application_id on interviews (application_id);
create index idx_interview_questions_interview_id on interview_questions (interview_id);
create index idx_interview_answers_question_id on interview_answers (question_id);
create index idx_interview_transcripts_interview_id on interview_transcripts (interview_id);
create index idx_rubric_scores_agent_evaluation_id on rubric_scores (agent_evaluation_id);
create index idx_final_decisions_application_id on final_decisions (application_id);
create index idx_human_decisions_application_id on human_decisions (application_id);
create index idx_candidate_messages_application_id on candidate_messages (application_id);
create index idx_audit_logs_application_id on audit_logs (application_id);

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
alter table interviews enable row level security;
alter table interview_questions enable row level security;
alter table interview_answers enable row level security;
alter table interview_transcripts enable row level security;
alter table rubric_scores enable row level security;
alter table final_decisions enable row level security;
alter table human_decisions enable row level security;
alter table candidate_messages enable row level security;
alter table audit_logs enable row level security;
alter table system_events enable row level security;

-- Least-privilege backend role + real RLS policies (0006, P7 hardening). The
-- backend is the only client that ever connects directly; this role replaces
-- the superuser connection used until now. See db/migrations/0006_*.sql.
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
