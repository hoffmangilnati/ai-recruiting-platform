-- Migration 0004 — interviews, questions/answers, transcripts, rubric scores (P4).
-- Source of truth: SPEC.md section 11. Postgres / Supabase compatible.
-- Forward-only migration. Apply once, on top of 0003 (see backend/db/README.md).

create extension if not exists pgcrypto;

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

-- agent_evaluations also back interview evaluations: link them to an interview and
-- carry the agent's overall score (screening rows keep interview_id null).
alter table agent_evaluations
    add column interview_id uuid references interviews(id) on delete cascade;
alter table agent_evaluations
    add column overall_score numeric;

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

-- Indexes for foreign-key lookups.
create index idx_interviews_application_id on interviews (application_id);
create index idx_interview_questions_interview_id on interview_questions (interview_id);
create index idx_interview_answers_question_id on interview_answers (question_id);
create index idx_interview_transcripts_interview_id on interview_transcripts (interview_id);
create index idx_agent_evaluations_interview_id on agent_evaluations (interview_id);
create index idx_rubric_scores_agent_evaluation_id on rubric_scores (agent_evaluation_id);

-- Row Level Security enabled now; access policies are defined in a later phase (P7 hardening).
alter table interviews enable row level security;
alter table interview_questions enable row level security;
alter table interview_answers enable row level security;
alter table interview_transcripts enable row level security;
alter table rubric_scores enable row level security;
