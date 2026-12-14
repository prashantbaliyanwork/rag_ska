# RAG Assistant - Secure Role-Based Retrieval-Augmented Generation

A production-ready AI assistant that answers employee questions from company documents with strict role-based access control, session-based conversations, and local LLM processing.

## Problem Statement

Companies manage knowledge across fragmented documents (policies, handbooks, runbooks, finance guidelines). Employees spend excessive time searching for answers, and sensitive information must be protected. This system solves both problems: it provides fast, accurate answers from company knowledge while enforcing strict access controls so HR employees see only HR documents and Finance employees see only Finance documents.

## System Overview

### Architecture

The system consists of three main layers:

1. **Backend (FastAPI)**: All business logic, access control, and reasoning
   - Retrieval pipeline with semantic search and reranking
   - LangGraph agent for multi-turn conversations
   - Role-based access control enforced server-side
   - Session management with conversation history
   - Local LLM integration (Ollama)

2. **Frontend (React + Vite)**: Thin client UI
   - User login with API key
   - Chat interface with message history
   - Session selection and management
   - Displays citations alongside answers
   - Zero business logic or access control decisions

3. **Data Layer (PostgreSQL + pgvector)**
   - Document embeddings for semantic search
   - Session history for stateful conversations
   - Audit logs for compliance
   - API key to role mappings

```
React + Vite UI (5174)
        ↓
FastAPI Backend (8003)
   ├─ Auth (API key → Role)
   ├─ Sessions (PostgreSQL)
   ├─ Retrieval (pgvector search + reranking)
   ├─ LangGraph Agent
   └─ Ollama LLM (11435)
        ↓
PostgreSQL + pgvector (5433)
   ├─ Documents & chunks
   ├─ Embeddings (vectors)
   ├─ Sessions & chat history
   └─ Audit logs
```

## Role-Based Access Control (RBAC)

### Two Core Roles

| Role | API Key Pattern | Document Access | Use Case |
|------|-----------------|-----------------|----------|
| **HR** | `hr_key_*` | Documents prefixed `hr_*` | HR policies, benefits, leave, compensation |
| **Finance** | `finance_key_*` | Documents prefixed `finance_*` | Finance guidelines, expense policy, budgets |

### How RBAC Works

1. **Role Extraction**: API key identifies the user's role (never from query or document content)
2. **Document Filtering**: During retrieval, only documents matching the role prefix are searched
3. **Generic Responses**: If a user asks about restricted content, they get "I don't know" (identical response to missing documents)
4. **Session Isolation**: HR users cannot access Finance sessions and vice versa

### Example Scenarios

**Scenario 1: HR User Queries Finance Content**
```
HR User: "What is the company expense budget?"
System:
  1. Extracts role from API key → "hr"
  2. Searches all documents
  3. Filters to only hr_* documents
  4. No relevant HR documents match
  5. Returns: "I don't know"
```

**Scenario 2: Finance User Queries Finance Content**
```
Finance User: "What is the company expense budget?"
System:
  1. Extracts role from API key → "finance"
  2. Searches all documents
  3. Filters to only finance_* documents
  4. Finds finance_expense_policy_v1.txt
  5. Returns: "Based on Finance Expense Policy (Section 2.1), the Q4 budget is..."
```

## Session-Based Architecture

### What Are Sessions?

Sessions maintain conversation history, allowing multi-turn interactions where the AI can reference previous turns for context. Each session is role-isolated: an HR user's session is completely separate from a Finance user's session.

### Session Lifecycle

1. **Create**: User provides API key → system creates unique session ID
2. **Store**: Each turn's (query, answer, citations) is stored server-side
3. **Retrieve**: On follow-up queries, system includes full history for context
4. **Expire**: After 24 hours of inactivity, session is marked inactive (can be resumed)
5. **Delete**: User can manually clear session history

### Example Multi-Turn Conversation

```
Turn 1:
  User: "What is the remote work policy?"
  Agent: "Employees can work remotely up to 2 days per week..." [with citations]
  
Turn 2:
  User: "Can I work remotely every day?"
  Agent: "No, based on the policy mentioned earlier, the limit is 2 days per week..."
  (Agent references Turn 1 for context)
```

## Quick Start

### Prerequisites
- Docker & Docker Compose
- Python 3.9+ (for local development)

### Run
```bash
./start.sh
```

This will:
1. Install all dependencies
2. Start Docker containers (Ollama, PostgreSQL, Backend, Frontend)
3. Initialize database and ingest sample documents
4. Display service URLs

**Services:**
- Backend API: http://localhost:8003
- Frontend UI: http://localhost:5174
- Ollama LLM: http://localhost:11435

**Test API Keys:**
- HR Role: `hr_key_12345`
- Finance Role: `finance_key_12345`

## API Usage Examples

### Example 1: HR User Querying HR Content

```bash
curl -X POST http://localhost:8003/api/v1/chat \
  -H "Authorization: Bearer hr_key_12345" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What is the remote work policy?"
  }'
```

**Response (200 OK):**
```json
{
  "session_id": "abc-123-def-456",
  "answer": "Based on HR Policy (Section 1.1), employees are allowed to work remotely up to 2 days per week. Remote work days must be coordinated with your manager.",
  "citations": [
    {
      "document": "hr_policy",
      "section": "1.1 Remote Work Policy",
      "version": "2024-01-15"
    }
  ],
  "confidence": 0.92,
  "turn_number": 1
}
```

### Example 2: Finance User Querying Finance Content

```bash
curl -X POST http://localhost:8003/api/v1/chat \
  -H "Authorization: Bearer finance_key_12345" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What is the company expense policy?"
  }'
```

**Response (200 OK):**
```json
{
  "session_id": "xyz-789-ijk-012",
  "answer": "According to Finance Expense Policy (Section 2.1), employees can submit expense reports within 30 days of the expense date. All expenses must include receipts and business justification.",
  "citations": [
    {
      "document": "finance_expense_policy",
      "section": "2.1 Expense Submission Guidelines",
      "version": "2024-02-01"
    }
  ],
  "confidence": 0.88,
  "turn_number": 1
}
```

### Example 3: HR User Querying Finance Content (Access Denied)

```bash
curl -X POST http://localhost:8003/api/v1/chat \
  -H "Authorization: Bearer hr_key_12345" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What is the company expense policy?"
  }'
```

**Response (200 OK - Generic Refusal):**
```json
{
  "session_id": "abc-123-def-456",
  "answer": "I don't know",
  "citations": [],
  "confidence": 0,
  "turn_number": 1
}
```

(Same response as if the document didn't exist - no information about access denial is revealed)

## Configuration Guide

### Environment Variables

**Core Settings (`.env`):**
```bash
# LLM Configuration
LLM_HOST=http://ollama:11434
LLM_MODEL=llama2

# Database
DATABASE_URL=postgresql://user:password@postgres:5432/rag_assistant
SESSION_TIMEOUT_HOURS=24

# API Keys & Roles
HR_API_KEY=hr_key_12345
FINANCE_API_KEY=finance_key_12345

# Document Prefixes
HR_DOCUMENT_PREFIX=hr_
FINANCE_DOCUMENT_PREFIX=finance_

# System Prompt (Backend-enforced)
SYSTEM_PROMPT_FILE=config/system_prompt.txt

# Server
API_HOST=0.0.0.0
API_PORT=8003
```

### Document Management

Place documents in `data/sample/` with role prefix:
- `hr_policy_v1.txt` - HR documents
- `finance_guidelines_v1.txt` - Finance documents

Documents are automatically ingested on startup. To re-ingest manually:
```bash
docker compose exec backend python3 -m src.scripts.seed_documents
```

**Version Management:**
- Always upload new versions with incremented numbers: `hr_policy_v1.txt` → `hr_policy_v2.txt`
- System automatically uses only the latest version
- Old versions are preserved for audit but not retrieved

### Retrieval Settings

```bash
CHUNK_SIZE=512                    # Max chars per chunk
MIN_CHUNK_SIZE=100               # Min chars to create chunk
CHUNK_OVERLAP=100                # Chars to overlap between chunks

RETRIEVAL_TOP_K=20              # Candidates from semantic search
RERANK_TOP_K=5                  # Final results after reranking
CONFIDENCE_THRESHOLD=0.5        # Min confidence for relevance
```

## Security & Access Control

- **Access Control**: Enforced server-side by API key → role extraction
- **Immutable Prompts**: System prompt loaded at startup, validated on every agent invocation
- **Role Isolation**: HR/Finance sessions are completely isolated (enforced at database level)
- **Generic Errors**: "I don't know" for both missing and restricted documents (no information leakage)
- **Audit Logging**: Every operation logged with timestamp, role, and outcome (sensitive data excluded)
- **Local LLM**: All processing happens locally via Ollama - no external API calls, no data leaves infrastructure

## Troubleshooting

### Services won't start
```bash
# Check Docker is running
docker ps

# View logs
docker compose logs

# Rebuild containers
docker compose down
docker compose up --build
```

### Invalid API Key Error
```
Error: Unauthorized - Invalid or missing API key
```
- Verify header format: `Authorization: Bearer hr_key_12345`
- Ensure key matches configured value in `.env`
- Check API key hasn't expired in database

### Session Not Found
```
Error: Session not found or access denied
```
- Verify session belongs to current role (HR user cannot access Finance session)
- Check session hasn't expired (default: 24 hours idle)
- Confirm session_id matches the authenticated user's role

### Poor Retrieval Quality
- Verify documents contain relevant content
- Check chunk size isn't too small (MIN_CHUNK_SIZE)
- Inspect embedding model is loaded: `curl http://localhost:11435/api/tags`
- Review reranking stage - usually slowest part of pipeline

### Database Connection Issues
```
Error: postgresql connection refused
```
- Ensure PostgreSQL container is running: `docker ps | grep postgres`
- Check DATABASE_URL is correct
- Verify port 5433 isn't already in use

### LLM Not Responding
```
Error: Failed to connect to Ollama at http://ollama:11434
```
- Check Ollama container is running: `docker ps | grep ollama`
- Verify LLM_HOST in `.env` matches docker-compose service name
- Ensure model is downloaded: `docker compose exec ollama ollama pull llama2`

---

## Technical Specifications

(Existing content preserved from earlier README...)

Supported formats:
- `.txt` - Plain text
- `.pdf` - PDF documents (via pypdf)
- `.docx` - Word documents (via python-docx)

**Naming convention:**
- `hr_policy_v1.txt` → HR document version 1
- `hr_policy_v2.txt` → HR document version 2 (latest used if present)
- `finance_guidelines_v1.txt` → Finance document version 1

**Version Management**: 
- Always upload new versions with incremented version numbers (v1 → v2 → v3, etc.)
- System automatically uses only the latest version for retrieval and answers
- Old versions are marked inactive and not retrieved
- Resolves document conflicts and ensures consistency

## API Documentation

Interactive docs available at: http://localhost:8003/docs

---

## Technical Specifications

### Document Processing & Chunking

**Chunk Strategy:**
- **Section-Aware Chunking**: Documents split by logical sections (## headers in Markdown/text files)
- **Semantic Preservation**: Chunks maintain section context with titles
- **Sentence-Aware Splitting**: Large sections further split on sentence boundaries to maintain semantic meaning
- **Overlap Support**: 100 characters overlap between chunks for context preservation in retrieval

**Chunk Sizes:**
| Parameter | Value | Description |
|-----------|-------|-------------|
| Minimum Chunk Size | 100 characters | Chunks smaller than this are skipped |
| Maximum Chunk Size | 2,048 characters | Sections larger than this are split on sentence boundaries |
| Chunk Overlap | 100 characters | Overlapping content between consecutive chunks |
| Target Chunk Size | 512 characters | Approximate target size for optimal retrieval |

**Document Parser/Formats:**
| Format | Parser | Features |
|--------|--------|----------|
| **.txt** | Native Python | UTF-8 encoding, unicode support |
| **.pdf** | pypdf | Page-aware splitting, text extraction |
| **.docx** | python-docx | Table support, formatting preservation |

**Example Chunking:**
```
Input: hr_policy_v1.txt (2,846 characters)
├─ Section 1.1: 450 chars → 1 chunk
├─ Section 1.2: 380 chars → 1 chunk
├─ Section 2.1: 2,500 chars → 3 chunks (split on sentences)
└─ Section 3.0: 536 chars → 1 chunk
Result: 6 total chunks with 100-char overlap
```

---

### Embedding Model & Configuration

**Embedding Model:**
- **Model Name**: `sentence-transformers/all-MiniLM-L6-v2`
- **Embedding Dimensions**: 384
- **Model Size**: 22MB (lightweight, optimized for inference)
- **Latency**: ~50ms per query embedding
- **Training Data**: MNLI, QQP, SNLI datasets (high-quality semantic understanding)

**Embedding Types:**
| Type | Purpose | Usage |
|------|---------|-------|
| **Document Embeddings** | Stored in pgvector | Generated during ingestion, used for similarity search |
| **Query Embedding** | Real-time generation | Generated when user queries, compared against document embeddings |
| **Batch Embeddings** | Efficiency | Processed in batches during document ingestion |

**Embedding Statistics:**
- **Dimensions**: 384 (smaller but efficient)
- **Similarity Metric**: Cosine distance (normalized 0-1 range)
- **Batch Size**: Configurable (default: entire document)
- **Caching**: Model cached in memory after first load

**Example:**
```
Query: "What is the remote work policy?"
└─ Generated Embedding: 384-dimensional vector
   └─ Compared against ~28 stored document embeddings
      └─ Top 20 results by cosine similarity returned
```

---

### Retrieval Pipeline Architecture

**Retrieval Stages:**

1. **Query Embedding** (~50ms)
   - Convert user query to 384-dimensional vector
   - Use same model as document embeddings (consistency)

2. **Semantic Search** (~200ms)
   - PostgreSQL pgvector similarity search
   - Retrieve top-20 candidates by cosine distance
   - Use `embedding <-> query_embedding` operator

3. **Role-Based Filtering** (~10ms)
   - Filter results by role prefix (hr_* or finance_*)
   - Verify role in allowed_roles array
   - Database-level filtering for efficiency

4. **Cross-Encoder Reranking** (~500ms)
   - Re-score top-20 with cross-encoder model
   - Model: `cross-encoder/ms-marco-MiniLM-L-6-v2`
   - Return top-5 with confidence scores

5. **Result Formatting** (~90ms)
   - Attach metadata (document, section, version)
   - Format citations and confidence scores

**Total Latency**: ~850ms (target: <1000ms ✓)

---

### Role-Based Access Control (RBAC)

**Roles & Permissions:**

| Role | API Key | Document Prefix | Access |
|------|---------|-----------------|--------|
| **HR** | `hr_key_12345` | `hr_*` | HR policies, benefits, leave, compensation |
| **Finance** | `finance_key_12345` | `finance_*` | Finance guidelines, expense policy, budgets |

**Access Control Levels:**
1. **API Level**: Validate API key → extract role
2. **Retrieval Level**: Filter by role prefix before search
3. **Database Level**: Check allowed_roles array in document_chunks table
4. **Response Level**: Generic "not found" for both missing and restricted docs

**Example Isolation:**
```
HR User Query: "What is the finance budget?"
├─ API: Validates hr_key_12345 → role = "hr"
├─ Retrieval: Filters to hr_* documents only
├─ Database: No finance_* documents accessible
└─ Response: "I don't know" (identical to missing doc)

Finance User Query: "What is the finance budget?"
├─ API: Validates finance_key_12345 → role = "finance"
├─ Retrieval: Filters to finance_* documents only
├─ Database: Returns finance_guidelines_v1.txt results
└─ Response: Answers from finance_* documents
```

---

### Versioning Strategy

**Document Versioning:**
- **Naming**: `{role}_{document_name}_{version}.{ext}`
- **Examples**: `hr_policy_v1.txt`, `finance_guidelines_v2.pdf`
- **Latest Version Used**: Only highest version number marked as `is_active`
- **Old Versions Preserved**: Kept for audit but not retrieved

**When to Update:**
1. Document content changes → increment version
2. Bug fixes or clarifications → increment version
3. Upload new version with same prefix → old version auto-deactivated

**Version Management:**
```
Timeline:
v1 (Jan 2024) → Ingested, marked active
v2 (Feb 2024) → Ingested, v1 marked inactive
v3 (Mar 2024) → Ingested, v2 marked inactive
Current: Only v3 used for retrieval
```

---

### Storage & Database

**Database: PostgreSQL 15 with pgvector**

**Key Tables:**

| Table | Purpose | Key Fields |
|-------|---------|-----------|
| `document_chunks` | Document text with embeddings | chunk_id, content, embedding (pgvector), version, is_active |
| `documents` | Document metadata | document_name, role, version, chunk_count |
| `api_keys` | Role mapping | api_key_hash, role |
| `audit_logs` | Access tracking | timestamp, role, operation, status |
| `sessions` | Conversation history | session_id, role, conversation_history (JSONB) |

**Vector Storage:**
- **Type**: pgvector extension for PostgreSQL
- **Dimensions**: 384 (matches embedding model)
- **Distance Metric**: Euclidean (L2) / Cosine
- **Index Type**: HNSW (Hierarchical Navigable Small World) for fast similarity search

---

### Sample Data

**Current Documents in `data/sample/`:**

| Document | Role | Sections | Chunks | Size |
|----------|------|----------|--------|------|
| `hr_policy_v1.txt` | HR | 5 | 5 | 2.8 KB |
| `hr_benefits_v1.txt` | HR | 7 | 7 | 3.3 KB |
| `finance_guidelines_v1.txt` | Finance | 8 | 8 | 5.3 KB |
| `finance_expense_policy_v1.txt` | Finance | 8 | 8 | 6.9 KB |

**To Add New Documents:**
1. Create file: `{role}_{name}_v1.{ext}`
2. Place in `data/sample/`
3. Run `./start.sh` or `docker compose exec backend python3 -m src.scripts.seed_documents`

---

### Performance Benchmarks

**Retrieval Performance:**
```
Scenario: User queries "remote work policy" (hr_key_12345)
├─ Query Embedding: 50ms
├─ Semantic Search (pgvector top-20): 200ms
├─ Role Filtering: 10ms
├─ Reranking (cross-encoder): 500ms
├─ Result Formatting: 90ms
└─ Total: ~850ms ✓ (target: <1000ms)
```

**Embedding Performance:**
```
Batch Embedding: 4 documents (28 chunks)
├─ Document Loading: 10ms
├─ Chunking: 50ms
├─ Embedding Generation: 200ms
└─ Database Insert: 100ms
Total: ~360ms (incremental on subsequent runs)
```

**Storage:**
- **Average Chunk Size**: 1.2 KB (after compression)
- **Embedding Size**: 384 floats × 4 bytes = 1.5 KB per embedding
- **Disk per Document**: ~15 KB (chunks + embeddings + metadata)

---

### Configuration Reference

**Environment Variables for Tuning:**

```bash
# Document Processing
CHUNK_SIZE=512                    # Max chars per chunk
MIN_CHUNK_SIZE=100               # Min chars to create chunk
CHUNK_OVERLAP=100                # Chars to overlap between chunks

# Embeddings
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
EMBEDDING_DIMENSION=384

# Retrieval
RETRIEVAL_TOP_K=20              # Candidates from semantic search
RERANK_TOP_K=5                  # Final results after reranking
CONFIDENCE_THRESHOLD=0.5        # Min confidence for relevance

# Sessions
SESSION_TIMEOUT_HOURS=24        # Session expiration time
```

---

### Troubleshooting Reference

**Problem: Empty or Few Chunks**
- Increase `CHUNK_SIZE` or decrease `MIN_CHUNK_SIZE`
- Ensure document has ## headers for section detection

**Problem: Slow Retrieval**
- Check pgvector index status
- Monitor embedding batch size
- Profile reranking stage (usually slowest)

**Problem: Incorrect Role Access**
- Verify API key format: `Bearer {api_key}`
- Check document filename prefix matches role
- Ensure database `is_active = TRUE` for intended version

**Problem: Poor Retrieval Quality**
- Verify chunks capture semantic meaning
- Check embedding model is loaded correctly
- Ensure reranking model (cross-encoder) is functioning

---
