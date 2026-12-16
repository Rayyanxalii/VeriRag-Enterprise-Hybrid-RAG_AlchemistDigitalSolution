-- Applied automatically when the backend starts. Safe to run repeatedly.

create extension if not exists vector;

create table if not exists documents (
    id               uuid primary key default gen_random_uuid(),
    name             text not null,
    file_type        text not null,
    department       text not null,
    size_bytes       integer not null,
    content_hash     text not null unique,
    status           text not null default 'processing' check (status in ('processing', 'ready', 'failed')),
    error_message    text,
    page_count       integer,
    chunk_count      integer not null default 0,
    flagged_passages integer not null default 0,
    uploaded_at      timestamptz not null default now()
);

create table if not exists chunks (
    id              bigint generated always as identity primary key,
    document_id     uuid not null references documents (id) on delete cascade,
    chunk_index     integer not null,
    content         text not null,
    section_heading text not null default '',
    page_number     integer,
    page_end        integer,
    -- 384 is the output size of bge-small-en-v1.5. Changing the embedding model means re-indexing.
    embedding       vector(384) not null
);

create index if not exists chunks_document_id_idx on chunks (document_id);

create table if not exists query_logs (
    id                bigint generated always as identity primary key,
    created_at        timestamptz not null default now(),
    question          text not null,
    document_id       uuid,
    department        text,
    status            text not null,
    reason            text not null default '',
    answer            text not null default '',
    citations         jsonb not null default '[]',
    top_relevance     real not null default 0,
    retrieval_ms      integer not null default 0,
    rerank_ms         integer not null default 0,
    generation_ms     integer not null default 0,
    total_ms          integer not null default 0,
    prompt_tokens     integer not null default 0,
    completion_tokens integer not null default 0
);

create index if not exists query_logs_created_at_idx on query_logs (created_at desc);

-- Supabase exposes public tables through its own web API. Enabling row level security
-- with no policies closes that door; this backend connects as the table owner and is unaffected.
alter table documents  enable row level security;
alter table chunks     enable row level security;
alter table query_logs enable row level security;
