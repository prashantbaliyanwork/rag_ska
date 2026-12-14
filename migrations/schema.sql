-- RAG Assistant Database Schema
-- Initialize with: psql -U rag_user -d rag_assistant -f migrations/schema.sql

-- ===== API Keys and Role Mapping =====
CREATE TABLE IF NOT EXISTS api_keys (
    id SERIAL PRIMARY KEY,
    api_key_hash VARCHAR(255) NOT NULL UNIQUE,
    role VARCHAR(50) NOT NULL,
    description VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP,
    is_active BOOLEAN DEFAULT TRUE,
    last_used TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_api_key_hash ON api_keys(api_key_hash);
CREATE INDEX IF NOT EXISTS idx_api_key_role ON api_keys(role);

-- ===== Sessions and Conversation History =====
CREATE TABLE IF NOT EXISTS sessions (
    id SERIAL PRIMARY KEY,
    session_id VARCHAR(36) NOT NULL UNIQUE,
    api_key_id INTEGER NOT NULL REFERENCES api_keys(id) ON DELETE CASCADE,
    role VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_activity TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN DEFAULT TRUE,
    conversation_history JSONB DEFAULT '[]'::jsonb,
    metadata JSONB DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_session_id ON sessions(session_id);
CREATE INDEX IF NOT EXISTS idx_session_role ON sessions(role);
CREATE INDEX IF NOT EXISTS idx_session_active ON sessions(is_active);
CREATE INDEX IF NOT EXISTS idx_session_created ON sessions(created_at);

-- ===== Conversation Turns (Denormalized for easier querying) =====
CREATE TABLE IF NOT EXISTS conversation_turns (
    id SERIAL PRIMARY KEY,
    session_id VARCHAR(36) NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
    turn_number INTEGER NOT NULL,
    user_query TEXT NOT NULL,
    agent_answer TEXT NOT NULL,
    citations JSONB NOT NULL DEFAULT '[]'::jsonb,
    confidence FLOAT,
    model_used VARCHAR(100),
    latency_ms INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_turn_session ON conversation_turns(session_id);
CREATE INDEX IF NOT EXISTS idx_turn_created ON conversation_turns(created_at);

-- ===== Audit Logs =====
CREATE TABLE IF NOT EXISTS audit_logs (
    id SERIAL PRIMARY KEY,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    role VARCHAR(50) NOT NULL,
    operation VARCHAR(100) NOT NULL,
    query_summary TEXT,
    results_count INTEGER,
    latency_ms INTEGER,
    status VARCHAR(50) NOT NULL,
    error_message TEXT,
    access_decision VARCHAR(50),
    document_accessed VARCHAR(255),
    metadata JSONB DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_logs(timestamp);
CREATE INDEX IF NOT EXISTS idx_audit_role ON audit_logs(role);
CREATE INDEX IF NOT EXISTS idx_audit_operation ON audit_logs(operation);
CREATE INDEX IF NOT EXISTS idx_audit_status ON audit_logs(status);

-- ===== Document Metadata =====
CREATE TABLE IF NOT EXISTS documents (
    id SERIAL PRIMARY KEY,
    document_name VARCHAR(255) NOT NULL UNIQUE,
    document_prefix VARCHAR(50) NOT NULL,
    role VARCHAR(50) NOT NULL,
    version VARCHAR(50),
    upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    file_path VARCHAR(500),
    file_size INTEGER,
    chunk_count INTEGER,
    metadata JSONB DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_doc_prefix ON documents(document_prefix);
CREATE INDEX IF NOT EXISTS idx_doc_role ON documents(role);

-- ===== Document Chunks =====
CREATE TABLE IF NOT EXISTS document_chunks (
    id SERIAL PRIMARY KEY,
    chunk_id VARCHAR(100) NOT NULL UNIQUE,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    section_title VARCHAR(500),
    content TEXT NOT NULL,
    embedding BYTEA,
    allowed_roles TEXT[] NOT NULL,
    document_prefix VARCHAR(50) NOT NULL,
    version VARCHAR(50),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    metadata JSONB DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_chunk_doc ON document_chunks(document_id);
CREATE INDEX IF NOT EXISTS idx_chunk_prefix ON document_chunks(document_prefix);
CREATE INDEX IF NOT EXISTS idx_chunk_active ON document_chunks(is_active);

-- ===== Retrieval Cache (Optional for Performance) =====
CREATE TABLE IF NOT EXISTS retrieval_cache (
    id SERIAL PRIMARY KEY,
    query_hash VARCHAR(64) NOT NULL UNIQUE,
    role VARCHAR(50) NOT NULL,
    cached_results JSONB NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP,
    hit_count INTEGER DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_cache_hash ON retrieval_cache(query_hash);
CREATE INDEX IF NOT EXISTS idx_cache_expires ON retrieval_cache(expires_at);

-- ===== System Configuration =====
CREATE TABLE IF NOT EXISTS system_config (
    id SERIAL PRIMARY KEY,
    config_key VARCHAR(100) NOT NULL UNIQUE,
    config_value TEXT NOT NULL,
    description TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Insert initial configuration
INSERT INTO system_config (config_key, config_value, description) VALUES
    ('system_prompt_hash', '', 'Hash of current system prompt')
ON CONFLICT (config_key) DO NOTHING;

-- ===== Views for Common Queries =====

-- Active sessions per role
CREATE OR REPLACE VIEW v_active_sessions AS
SELECT 
    s.session_id,
    s.role,
    s.created_at,
    s.last_activity,
    COUNT(ct.id) as turn_count
FROM sessions s
LEFT JOIN conversation_turns ct ON s.session_id = ct.session_id
WHERE s.is_active = TRUE
GROUP BY s.session_id, s.role, s.created_at, s.last_activity;

-- Audit summary by role
CREATE OR REPLACE VIEW v_audit_summary AS
SELECT 
    role,
    DATE(timestamp) as date,
    COUNT(*) as total_operations,
    SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END) as successful,
    SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed,
    SUM(CASE WHEN status = 'access_denied' THEN 1 ELSE 0 END) as access_denied,
    AVG(COALESCE(latency_ms, 0)) as avg_latency_ms
FROM audit_logs
GROUP BY role, DATE(timestamp);

-- Document coverage by role
CREATE OR REPLACE VIEW v_document_coverage AS
SELECT 
    d.role,
    d.document_prefix,
    COUNT(d.id) as document_count,
    COUNT(dc.id) as total_chunks,
    COUNT(DISTINCT dc.section_title) as unique_sections
FROM documents d
LEFT JOIN document_chunks dc ON d.id = dc.document_id
GROUP BY d.role, d.document_prefix;

-- ===== Grants =====
-- Assuming separate roles for security
-- GRANT USAGE ON SCHEMA public TO rag_app_role;
-- GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO rag_app_role;
-- GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO rag_app_role;

-- Migration: Make api_key_id nullable (for env-based API keys)
ALTER TABLE sessions ALTER COLUMN api_key_id DROP NOT NULL;
