-- Creates the application database (when missing) and then its schema.
--
-- Run it from any database on the server; it creates and connects to the
-- application database itself:
--
--     psql -U postgres -d postgres -f sql/schema.sql
--
-- Use another name with `-v db_name=<name>`. CREATE DATABASE cannot run inside
-- a transaction, so do not wrap this file in BEGIN/COMMIT.
\if :{?db_name}
\else
  \set db_name document_rag_db
\endif

SELECT format('CREATE DATABASE %I', :'db_name')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = :'db_name')\gexec

\connect :"db_name"

-- pgvector must exist before any vector(n) column is declared.
-- This is database-scoped, so it only needs to run once per database.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE SCHEMA IF NOT EXISTS rag;

CREATE TABLE IF NOT EXISTS rag.documents (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    filename     TEXT NOT NULL,
    file_hash    TEXT NOT NULL UNIQUE,
    file_type    TEXT NOT NULL CHECK (file_type IN ('pdf','excel','csv')),
    status       TEXT NOT NULL DEFAULT 'pending',
    error        TEXT,
    uploaded_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Added after the first release: failed ingestions record why they failed so
-- the UI can show the reason instead of a bare "Failed" badge.
ALTER TABLE rag.documents ADD COLUMN IF NOT EXISTS error TEXT;

CREATE TABLE IF NOT EXISTS rag.chat_sessions (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS rag.chat_messages (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID NOT NULL REFERENCES rag.chat_sessions(id) ON DELETE CASCADE,
    role       TEXT NOT NULL CHECK (role IN ('user','assistant','system')),
    content    TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_chat_messages_session ON rag.chat_messages(session_id);

CREATE TABLE IF NOT EXISTS rag.vector_records (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id  UUID NOT NULL REFERENCES rag.documents(id) ON DELETE CASCADE,
    content      TEXT NOT NULL,
    embedding    vector(1024) NOT NULL,
    metadata     JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_vector_records_document
    ON rag.vector_records(document_id);

CREATE INDEX IF NOT EXISTS idx_vector_records_embedding
    ON rag.vector_records
    USING hnsw (embedding vector_cosine_ops);