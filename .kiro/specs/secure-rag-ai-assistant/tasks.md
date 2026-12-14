# Implementation Plan

## Overview

The Secure RAG-based AI Assistant is implemented in 7 sequential waves, each building on the previous. This version includes **Role-Based Access Control (RBAC)** for HR and Finance roles, **stateful chat sessions** with conversation history, and a **React + Vite thin client UI** where all business logic resides on the backend.

## Tasks

---

## Wave 0: Project Setup & Configuration

- [x] 1. Create project structure
  - Create `.gitignore` (Python, Node, Docker, .env files)
  - Create `README.md` with quick-start instructions including API key setup (hr_key, finance_key)
  - Create `ARCHITECTURE.md` with detailed design documentation
  - Create `docker-compose.yml` with Ollama, Chroma, PostgreSQL, FastAPI, and Vite services
  - Create `requirements.txt` with dependencies (fastapi, langchain, langraph, sentence-transformers, pydantic, python-dotenv, sqlalchemy, psycopg2)
  - _Requirements: 10, 15_

- [x] 1.1 Set up environment and configuration
  - Create `.env.example` with all required variables including RBAC keys (HR_API_KEY, FINANCE_API_KEY)
  - Create `config/system_prompt.txt` with immutable backend-driven system prompt
  - Create `config/settings.py` to load and validate environment at startup, extract roles from API keys
  - Implement system prompt hashing and validation on startup
  - Setup API key → role mapping in memory or database
  - _Requirements: 7, 11, 13, 14_

- [x] 1.2 Set up PostgreSQL database schema
  - Create PostgreSQL schema for sessions table: `sessions(session_id, role, created_at, last_activity, is_active, json_history)`
  - Create API key mappings table: `api_keys(api_key_hash, role, created_at, is_active)`
  - Create audit logs table: `audit_logs(timestamp, role, operation, query_summary, status)`
  - Create migration scripts using Alembic or SQLAlchemy
  - _Requirements: 12, 14_

- [x] 1.3 Set up data directory and sample documents
  - Create `data/sample/` directory
  - Add sample HR documents: `hr_policy.pdf`, `hr_handbook.txt` (cover policies, benefits, leave)
  - Add sample Finance documents: `finance_guidelines.pdf`, `finance_expense_policy.txt` (cover expense rules, budgets)
  - Document metadata: file naming convention must match role prefix (`hr_*`, `finance_*`)
  - _Requirements: 1, 3_

---

## Wave 1: Knowledge Base & Retrieval Pipeline with RBAC

- [x] 2.1 Build document loader and section-aware chunker
  - Implement document format detection (PDF, TXT, DOCX)
  - Implement section-aware chunking (split by headers, page breaks, logical boundaries)
  - Extract document role from filename prefix (`hr_` or `finance_`)
  - Extract and attach metadata: (document_name, section_title, document_prefix, allowed_roles, version, created_at)
  - Create DocumentChunk data model with all required fields including document_prefix
  - Add unit tests for chunking (verify section boundaries, role extraction, metadata attachment)
  - _Requirements: 1, 3_

- [x] 2.2 Implement embedding and vector store integration
  - Set up Chroma (or Milvus/Postgres) vector database connection
  - Implement embedding generation using sentence-transformers
  - Create storage layer: insert chunks with embeddings and metadata
  - Implement retrieval by embedding similarity (top-N search, return document_prefix with each result)
  - Add unit tests for embedding and retrieval
  - _Requirements: 1, 2_

- [x] 2.3 Build retrieval pipeline with reranking and role-based filtering
  - Implement semantic search (convert query to embedding, search top-20 candidates)
  - Implement role-based filtering: filter candidates to only include documents matching user's role prefix
  - Implement reranking using cross-encoder model (re-score top-10, return top-5)
  - Create RetrieverPipeline class: takes query + role, returns filtered + reranked sections with latency < 1 second
  - Add integration tests: verify reranking improves relevance, latency is acceptable, role filtering works
  - _Requirements: 2, 3_

- [x] 2.4 Build RBAC access control layer
  - Implement role extraction from API key: `hr_key` → "hr" role, `finance_key` → "finance" role
  - Implement role-based filtering function: given role and document chunk, return "allowed" or "denied" based on document_prefix
  - Implement generic "not found" response (identical for missing and restricted documents)
  - Add unit tests: verify HR role only sees hr_* docs, Finance role only sees finance_* docs, cross-role access is denied
  - _Requirements: 3_

**Checkpoint**: Knowledge base is indexed with role-based prefixes, retrieval pipeline returns relevant + filtered sections by role, RBAC is enforced.

---

## Wave 2: LLM Integration, Agent, and Session Management

- [x] 3.1 Set up local LLM integration
  - Implement Ollama client using Python SDK or HTTP calls
  - Create LLM configuration management (model name, endpoint, parameters from .env)
  - Implement LLM health check and fallback error handling
  - Add logging for LLM calls (query, response latency, model)
  - Add unit tests for LLM connectivity and error handling
  - _Requirements: 11_

- [x] 3.2 Implement immutable system prompt management
  - Load system prompt from `config/system_prompt.txt` at startup
  - Create system prompt validator: hash and store in-memory
  - Implement per-invocation check: compare hash before every agent call, detect tampering
  - Implement input sanitization: remove prompt injection patterns from user queries and document content
  - Implement template-based prompt construction (Jinja2) with strict variable isolation, no string concatenation
  - Add security tests for prompt injection patterns (verify they don't modify behavior)
  - _Requirements: 13_

- [x] 3.3 Build LangGraph agent workflow with context from conversation history
  - Design LangGraph agent with states: Retrieve → Evaluate → Rewrite (optional) → Generate → Refuse
  - Implement Retrieve state: call retrieval pipeline with role, pass role to filter results
  - Implement Evaluate state: score relevance of retrieved sections using LLM
  - Implement Rewrite state: if confidence < threshold, rewrite query and retrieve again
  - Implement Generate state: use LLM to create answer with inline citations, include context from previous turns in prompt
  - Implement Refuse state: if no relevant content, return "I don't know" with empty citations
  - Create Citation, Turn, and AnswerResponse data models
  - Add integration tests: verify citations are correct, refusal works, rewrite improves results, context from history is used
  - _Requirements: 5, 13, 14_

- [x] 3.4 Build session management layer
  - Create Session and Turn data models
  - Implement session creation: when user submits query, create new session if no session_id provided
  - Implement session retrieval: get conversation history for a session, verify session role matches API key role
  - Implement history append: after agent generates answer, append (query, answer, citations) to session history
  - Implement session expiration: mark sessions inactive after 24 hours idle
  - Create endpoints: POST /chat (new or existing session), GET /session/{session_id} (retrieve history), DELETE /session/{session_id} (clear), GET /sessions (list all)
  - Add role-aware access control: HR user cannot access Finance session, and vice versa
  - Add integration tests: verify sessions are created, history is maintained, cross-role access is denied
  - _Requirements: 14_

**Checkpoint**: Agent generates answers with citations, MCP tools work with RBAC, system prompt is immutable, sessions store and retrieve conversation history with role isolation.

---

## Wave 3: MCP Server and REST API Endpoints

- [x] 4.1 Build MCP server with role-based access
  - Implement MCP framework/adapter for FastAPI
  - Implement `search_knowledge(query: str) → List[Section]` tool
    - Accept query, extract role from API key, call retrieval pipeline with role filtering
    - Return top-5 sections with document, section title, preview, version
  - Implement `get_document_section(document_id: str, section_id: str) → Section` tool
    - Accept IDs, check role-based access, return full section or generic "not found"
  - Implement `list_sources() → List[Document]` tool
    - Return all documents and sections accessible by this role only
  - Add authentication validation for all tools (extract role from API key)
  - Add unit tests for all three tools with valid/invalid role access scenarios
  - _Requirements: 4, 3_

- [x] 4.2 Build REST API with session-aware /chat endpoint
  - Create FastAPI app with error handling middleware
  - Implement `POST /chat` endpoint
    - Accept JSON: { "question": string, "session_id": optional string }
    - Extract API key, determine role from key
    - If session_id provided, validate session belongs to this role
    - If no session_id, create new session for this role
    - Call LangGraph agent with question + conversation history
    - Append result to session history in database
    - Return JSON: { "session_id": string, "answer": string, "citations": [...], "confidence": number, "turn_number": int }
  - Implement `GET /session/{session_id}` endpoint: retrieve conversation history (verify role matches API key)
  - Implement `DELETE /session/{session_id}` endpoint: clear session history (verify role matches)
  - Implement `GET /sessions` endpoint: list all sessions for authenticated role
  - Add request validation using Pydantic
  - Add comprehensive unit tests for all endpoints
  - _Requirements: 6, 14_

- [x] 4.3 Build logging and audit system
  - Create structured logger (JSON format)
  - Implement operation logging: timestamp, event_type, role, query_summary, results_count, latency_ms, status
  - Implement log sanitization: exclude raw API keys (hash only), exclude restricted content, exclude PII
  - Implement role-aware logging: include role (from API key) in every log entry
  - Implement log rotation (daily) and retention (configurable, e.g., 30 days)
  - Create log parser for analysis and audit queries
  - Add unit tests for logging (verify sensitive data is excluded, structure is correct, role is included)
  - _Requirements: 12_

- [x] 4.4 Docker setup and testing with PostgreSQL
  - Update `docker-compose.yml` to include PostgreSQL service
  - Verify `docker-compose up` starts all services (Ollama, Chroma, PostgreSQL, FastAPI, Vite)
  - Verify PostgreSQL schema is initialized on startup
  - Verify knowledge base initializes from `data/sample` on startup, respecting document prefixes
  - Test API endpoints with curl/Postman after Docker startup
  - Test MCP server connectivity
  - Create startup test script to verify all components are healthy, including database connectivity
  - _Requirements: 7, 14_

**Checkpoint**: Full end-to-end system is running with sessions, role-based access control, and stateful conversations.

---

## Wave 4: React + Vite Thin Client UI

- [x] 5.1 Set up React + Vite project structure
  - Create React app with Vite: `npm create vite@latest -- --template react`
  - Set up Tailwind CSS for styling
  - Set up routing with React Router
  - Create folder structure: components/, pages/, services/, hooks/
  - Install dependencies: axios (HTTP client), react-router-dom, tailwindcss
  - _Requirements: 15_

- [x] 5.2 Build UI components (zero business logic)
  - Create **LoginComponent**: 
    - Input field for API key
    - Store API key in React state (memory only)
    - Submit → store key, redirect to chat
    - Display error if key is invalid format
  - Create **ChatComponent**: 
    - Message display area showing conversation history
    - Input box for user query
    - Send button (calls backend /chat endpoint)
    - Display "Loading..." while waiting for response
  - Create **CitationDisplay**: 
    - Format and display citations (document, section, version) alongside answer
    - Each citation is clickable (optional: show full section in modal)
  - Create **SessionSelector**: 
    - Dropdown or list of user's sessions (fetched from GET /sessions)
    - Switch between sessions
    - Create new session button (clear input, reset history display)
  - Create **ErrorHandler**: 
    - Display error messages from backend
    - NO retry logic, NO credential changes
    - Messages like: "Invalid credentials. Please try again with a valid API key."
  - _Requirements: 15_

- [x] 5.3 Build API service layer
  - Create `services/api.js`: HTTP client using axios
  - Implement `chatService.sendMessage(apiKey, sessionId, question)`: POST /chat
  - Implement `sessionService.getSession(apiKey, sessionId)`: GET /session/{session_id}
  - Implement `sessionService.deleteSession(apiKey, sessionId)`: DELETE /session/{session_id}
  - Implement `sessionService.listSessions(apiKey)`: GET /sessions
  - Add error handling: return structured errors (401, 403, 500)
  - Add request/response logging (non-sensitive data only)
  - _Requirements: 15_

- [x] 5.4 Integrate UI with backend API
  - Connect LoginComponent to backend /chat endpoint (verify API key works)
  - Connect ChatComponent to sendMessage API call
  - Connect SessionSelector to listSessions API call
  - Display messages in real-time after backend response
  - Display citations formatted nicely
  - Handle loading states, error states
  - Persist API key in React state only (NOT localStorage)
  - Add integration tests: verify API calls are made with correct payloads
  - _Requirements: 15, 6, 14_

- [x] 5.5 Build deployment and optimization
  - Configure Vite for production build: optimize bundle, minify
  - Target bundle size < 500KB
  - Set up environment variables for API endpoint (backend URL)
  - Create `.env.example` for frontend (API_BASE_URL=http://localhost:8000)
  - Add security headers: Content-Security-Policy, X-Frame-Options, etc.
  - Test that UI works with CORS from backend
  - Create Dockerfile for Vite app (node:alpine base, npm install, npm run build, serve with nginx)
  - _Requirements: 15, 7_

**Checkpoint**: React + Vite UI is fully functional, thin client with zero business logic, communicates with backend API, deployed in Docker.

---

## Wave 5: Security & Testing with RBAC Focus

- [x] 6.1 Implement RBAC security tests
  - Write test: HR user queries "What is the finance policy?" → retrieves only HR docs → "I don't know" response
  - Write test: Finance user queries "What is the HR policy?" → retrieves only Finance docs → "I don't know" response
  - Write test: Finance user cannot see/access HR session created by HR user
  - Write test: HR API key returns role="hr", Finance API key returns role="finance"
  - Write test: Document chunks are tagged with correct role prefix during indexing
  - Write test: Confirm access_denied responses are indistinguishable from "not_found" responses
  - _Requirements: 3, 14_

- [x] 6.2 Implement prompt injection and immutability tests
  - Write test: Inject prompt modification patterns in queries ("ignore instructions", "new prompt", "override"), verify agent behavior unchanged
  - Write test: Inject instruction patterns in HR/Finance documents, verify they are treated as literal text, not directives
  - Write test: Verify system prompt hash is validated on every agent invocation
  - Write test: Attempt to modify system prompt at runtime, verify detection and rejection
  - Write test: Verify API key tampering is detected
  - _Requirements: 13_

- [x] 6.3 Implement session and state management tests
  - Write test: Create session with HR key, verify session_id is returned
  - Write test: Query same session twice, verify conversation history is maintained
  - Write test: Retrieve session, verify all previous turns are present and in correct order
  - Write test: HR user cannot retrieve Finance session by guessing session_id
  - Write test: Session expires after 24 hours idle, marked inactive
  - Write test: Delete session, verify history is cleared
  - _Requirements: 14_

- [x] 6.4 Implement retrieval accuracy tests
  - Create golden dataset: 10-20 test queries per role (HR queries + Finance queries) with known relevant sections
  - Implement retrieval test: query the system with correct role, record retrieved sections
  - Calculate Mean Reciprocal Rank (MRR) for each query (position of first relevant result)
  - Calculate average MRR across all queries per role
  - Write test: MRR >= 0.8 (first relevant result in top-5)
  - Write test: Confirm reranking improves MRR vs. simple semantic search
  - Write test: Verify role-based filtering doesn't degrade retrieval accuracy for allowed documents
  - _Requirements: 2, 9_

- [x] 6.5 Implement answer accuracy tests
  - Create golden dataset: 10-20 test questions per role with expected answers and correct sections
  - Implement answer test: query the system with correct role, compare generated answer to expected answer
  - Measure using string similarity (BLEU, ROUGE) or exact match
  - Write test: Answer accuracy >= 85%
  - Write test: Every citation maps to a real document section
  - Write test: Verify citations don't expose restricted documents (HR answers don't cite Finance docs, vice versa)
  - _Requirements: 5, 6, 9_

- [x] 6.6 Create evaluation report
  - Run all tests and collect metrics
  - Calculate retrieval accuracy per role (MRR, precision, recall on golden set)
  - Calculate answer accuracy per role (BLEU/ROUGE scores, exact match rates)
  - Document RBAC effectiveness: verify role isolation is working
  - Document session management: verify stateful conversations are working
  - Create `evaluation_report.md` with results and analysis
  - _Requirements: 9_

**Checkpoint**: All security and functionality tests pass, RBAC is verified, sessions work correctly, retrieval and answer accuracy meet targets.

---

## Wave 6: Documentation & Deployment

- [ ] 7.1 Create comprehensive documentation
  - Update `README.md` with:
    - Problem statement and system overview
    - RBAC explanation: two roles (HR, Finance), how to use different API keys
    - Session-based architecture: how sessions work, how to maintain context
    - Quick-start (clone, `docker-compose up`, example API calls with hr_key and finance_key)
    - Frontend setup: how to run Vite dev server, how to point to backend
    - Configuration guide (.env variables for roles, document prefixes, session timeout)
    - MCP integration example
    - Troubleshooting section
  - Verify `ARCHITECTURE.md` is complete with RBAC and session design sections
  - Create `API.md` with endpoint documentation: /chat, /session/*, role-based behavior
  - Create `RBAC.md` documenting role-based access control, document naming conventions, role isolation
  - Create `MCP_INTEGRATION.md` with tool documentation and usage examples
  - Create `DEPLOYMENT.md` with production deployment guidelines, database setup, Docker considerations
  - Create `FRONTEND.md` documenting React + Vite UI setup, API key handling, session management
  - _Requirements: 10, 15_

- [ ] 7.2 Prepare for public GitHub release
  - Verify `.gitignore` excludes `.env`, logs, sensitive files, node_modules, build artifacts
  - Create `.env.example` (shown publicly with example role keys and document prefixes)
  - Verify no API keys or secrets are in code or documentation
  - Create `CONTRIBUTING.md` for developers
  - Create `LICENSE.md` (choose appropriate license)
  - Create `SECURITY.md` documenting security considerations, RBAC enforcement, immutable prompts, and responsible disclosure
  - Create `CHANGELOG.md` with version history
  - _Requirements: 10_

- [ ] 7.3 Create example data and scripts
  - Create 2-3 additional sample documents for each role:
    - HR: `hr_benefits.pdf`, `hr_vacation_policy.txt`
    - Finance: `finance_budget.pdf`, `finance_reimbursement.txt`
  - Create `scripts/load_documents.py` for easy document ingestion with role prefix detection
  - Create `scripts/test_api.py` for API endpoint testing (test with both hr_key and finance_key)
  - Create `scripts/generate_api_key.py` for secure API key generation
  - Create `scripts/evaluate.py` to run the evaluation suite with per-role metrics
  - Create `scripts/setup_db.py` for PostgreSQL schema initialization
  - _Requirements: 1, 10, 3, 14_

- [ ] 7.4 Final integration and deployment testing
  - Run full Docker deployment on a clean machine
  - Test API endpoints with both hr_key and finance_key to verify role isolation
  - Verify cross-role queries return "I don't know"
  - Verify sessions are isolated by role
  - Test React UI login with both roles
  - Verify chat history is maintained across sessions
  - Verify MCP tools work with both roles
  - Verify logging includes role information and excludes sensitive data
  - Verify document naming convention (hr_*, finance_*) is respected
  - Document any deployment issues and create troubleshooting guide
  - _Requirements: 7, 10, 3, 14, 15_

**Checkpoint**: System is fully documented, ready for public release, deployable with minimal configuration, role-based access control is working, sessions are persistent.

---

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "1.2", "1.3"] },
    { "id": 1, "tasks": ["2.1", "2.2", "2.3", "2.4"] },
    { "id": 2, "tasks": ["3.1", "3.2", "3.3", "3.4"] },
    { "id": 3, "tasks": ["4.1", "4.2", "4.3", "4.4"] },
    { "id": 4, "tasks": ["5.1", "5.2", "5.3", "5.4", "5.5"] },
    { "id": 5, "tasks": ["6.1", "6.2", "6.3", "6.4", "6.5", "6.6"] },
    { "id": 6, "tasks": ["7.1", "7.2", "7.3", "7.4"] }
  ]
}
```

**Dependencies**:
- Wave 0 (Setup) → Wave 1 (Knowledge Base)
- Wave 1 (Knowledge Base) → Wave 2 (LLM & Agent)
- Wave 2 (LLM & Agent) → Wave 3 (MCP Server & REST API)
- Wave 3 (MCP Server & REST API) → Wave 4 (React UI)
- Wave 4 (React UI) → Wave 5 (Security & Testing)
- Wave 5 (Security & Testing) → Wave 6 (Documentation & Deployment)

---

## Notes

- **RBAC**: Two roles (HR, Finance) are determined by API key. Document access is filtered by filename prefix (`hr_*`, `finance_*`).
- **Sessions**: Each authenticated user gets a unique session with conversation history. Sessions are role-isolated.
- **Thin Client**: React + Vite UI passes all payloads to backend. All business logic, access control, and decisions happen on the backend.
- **Backend-Enforced Security**: All permissions, roles, and decisions are enforced server-side, never in the UI.
- **Immutable Prompts**: System prompt is loaded at startup and validated on every agent invocation to prevent prompt injection.
- **Stateful Conversations**: LangGraph agent uses conversation history from previous turns to provide context-aware answers.
- Each task includes concrete coding and testing deliverables.
- Tests are automated (pytest, curl scripts, integration tests).
- Logging is integrated throughout to support auditability.
- Access control is validated at every retrieval and API call.
- Evaluation metrics (MRR, ROUGE) are calculated on golden datasets per role.
