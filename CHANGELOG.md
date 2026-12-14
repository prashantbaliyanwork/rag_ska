# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2024-01-15

### Added

#### Core Features
- **Role-Based Access Control (RBAC)**: HR and Finance roles with document-level isolation
  - API key-based authentication with role extraction
  - Server-side access control enforcement
  - Generic error responses prevent information leakage

- **Session-Based Conversations**: Stateful chat with full history
  - Unique session IDs for each conversation
  - Persistent conversation history in PostgreSQL
  - Session timeout configurable (default: 24 hours)
  - Cross-session context preservation

- **Semantic Document Retrieval**: pgvector-based similarity search
  - 384-dimensional embeddings via `sentence-transformers/all-MiniLM-L6-v2`
  - Efficient cosine similarity search in PostgreSQL
  - Top-20 candidate retrieval with cross-encoder reranking
  - <1000ms retrieval latency on average queries

- **Document Versioning**: Track and manage document versions
  - Semantic versioning: `{role}_{name}_{version}.{ext}`
  - Only latest version marked active for retrieval
  - Automatic version deactivation on upload
  - Full audit trail of document versions

- **React UI**: Modern, responsive single-page application
  - Built with React 18+ and Vite
  - Real-time message streaming
  - Citation display with document metadata
  - Session management and switching
  - Error handling and retry logic

- **FastAPI Backend**: Production-ready REST API
  - Async/await architecture for scalability
  - Comprehensive OpenAPI documentation
  - Health check and monitoring endpoints
  - Structured logging with audit trails

#### Security Features
- **Immutable Prompts**: Backend-enforced system prompts prevent prompt injection
  - Loaded at startup from `config/system_prompt.txt`
  - Validation on every inference request
  - LangGraph agent enforcement of prompt rules
  - User input treated as literal queries, never directives

- **Prompt Injection Defense**: Multiple layers of protection
  - Documents treated as untrusted data
  - No code execution from document content
  - Semantic constraints via LangGraph agent
  - Session isolation prevents cross-conversation attacks

- **API Key Security**: Secure authentication and authorization
  - Keys transmitted via Authorization header (not URL parameters)
  - Hash-based verification in database
  - Role extraction from API keys
  - Never exposed in logs or responses

- **Session Security**: Session-level isolation and protection
  - Sessions tied to specific role
  - Cross-role hijacking prevention
  - Session timeout enforcement
  - Encrypted session data at rest (configurable)

- **Audit Logging**: Complete operation audit trail
  - Logs: timestamp, role, operation, status, documents accessed
  - API key hashes (never full keys) in logs
  - Query content NOT logged (privacy)
  - Tamper-resistant audit log format

#### Integration Features
- **MCP (Model Context Protocol) Support**: LangGraph agent integration
  - Tool use for document retrieval
  - Multi-step reasoning capabilities
  - Extensible tool system for future enhancements

- **REST API Endpoints**:
  - `POST /api/v1/chat` - Query with optional session context
  - `GET /api/v1/sessions/{session_id}` - Retrieve session history
  - `GET /api/v1/documents` - List available documents (filtered by role)
  - `GET /api/v1/sessions` - List user sessions
  - `GET /health` - Health check endpoint

- **Document Processing**: Multi-format support
  - `.txt` - Plain text with UTF-8 encoding
  - `.pdf` - PDF documents via pypdf
  - `.docx` - Word documents via python-docx
  - Section-aware chunking with semantic preservation
  - 100-character overlap between chunks
  - Configurable chunk sizes (min: 100, max: 2048, target: 512 chars)

#### Database Features
- **PostgreSQL with pgvector**: Production-grade vector database
  - HNSW indexing for fast similarity search
  - 384-dimensional embedding storage
  - JSONB support for session history
  - Parameterized queries for SQL injection prevention

- **Document Chunks Table**: Optimized retrieval structure
  - chunk_id, content, embedding, version, is_active
  - allowed_roles array for access control
  - metadata for citations and tracking

#### Development Features
- **Docker Compose Setup**: One-command local development
  - Ollama LLM container (port 11434)
  - PostgreSQL database container (port 5432)
  - Backend and frontend containers
  - Automated database initialization

- **Sample Data**: Ready-to-use documents
  - `hr_policy_v1.txt` - HR policies and procedures
  - `hr_benefits_v1.txt` - Benefits information
  - `finance_guidelines_v1.txt` - Finance policies
  - `finance_expense_policy_v1.txt` - Expense guidelines
  - 28 total chunks across 4 documents

- **Comprehensive Testing**
  - Unit tests for backend services
  - Component tests for React components
  - Integration tests for API endpoints
  - Property-based tests for core logic

### Configuration

- **Environment Variables**: Fully configurable via `.env`
  - LLM: `LLM_HOST`, `LLM_MODEL`
  - Database: `DATABASE_URL`, `SESSION_TIMEOUT_HOURS`
  - RBAC: `HR_API_KEY`, `FINANCE_API_KEY`
  - Logging: `LOG_LEVEL`, `LOG_DIR`, `LOG_RETENTION_DAYS`
  - Server: `API_HOST`, `API_PORT`, `UI_HOST`, `UI_PORT`
  - Security: `API_KEY_SALT` for key hashing
  - Embeddings: `EMBEDDING_MODEL`, `EMBEDDING_DIMENSION`
  - Processing: `CHUNK_SIZE`, `CHUNK_OVERLAP`, `MIN_CHUNK_SIZE`

### Documentation

- **README.md**: Complete feature overview and quick start guide
- **SECURITY.md**: Detailed security architecture and best practices
- **CONTRIBUTING.md**: Development setup and contribution guidelines
- **API Documentation**: Auto-generated OpenAPI/Swagger docs at `/docs`

### Known Limitations

- **Single LLM Model**: Currently supports only one LLM model per deployment
  - Recommendation: Use `llama2` or `mistral` for semantic accuracy
  - Future: Support for multi-model selection

- **Local LLM Only**: Uses Ollama for local inference
  - No integration with cloud LLMs (OpenAI, Claude, etc.)
  - Future: Add support for cloud LLM backends

- **Memory-Based Session History**: Sessions stored in JSONB
  - Current: Fits in PostgreSQL JSONB (practical for conversations <100k tokens)
  - Future: Implement session compression or time-windowing

- **No Multi-Factor Authentication**: API keys as single factor
  - Recommendation: Implement MFA for production deployments
  - Future: Add TOTP, email verification, etc.

- **No Field-Level Access Control**: Role-based at document level only
  - Current: HR/Finance roles access entire documents
  - Future: Fine-grained field-level RBAC

- **Basic Rate Limiting**: No built-in API rate limiting
  - Recommendation: Use API gateway or reverse proxy for rate limiting
  - Future: Implement per-role rate limits

### Breaking Changes

None - this is the initial release.

### Deprecated

None - this is the initial release.

### Removed

None - this is the initial release.

### Fixed

None - this is the initial release.

### Security

No security issues found at release.

See [SECURITY.md](SECURITY.md) for security policy and responsible disclosure.

---

## Deployment Guide

### Quick Start
```bash
./start.sh
```

### Docker Deployment
```bash
docker compose up -d
```

### Production Checklist
- [ ] Change all default API keys and passwords
- [ ] Enable HTTPS/TLS with valid certificates
- [ ] Configure environment variables securely
- [ ] Set up audit logging and monitoring
- [ ] Run security audit and penetration testing
- [ ] Enable database backups and encryption
- [ ] Configure CORS to production domain(s)

See [SECURITY.md](SECURITY.md) for complete deployment checklist.

---

## Future Roadmap

### v1.1.0
- [ ] Multi-model LLM support (switch between Ollama models)
- [ ] Query result caching for identical queries
- [ ] Advanced session management (pause/resume)

### v1.2.0
- [ ] Cloud LLM integration (OpenAI, Anthropic, etc.)
- [ ] Field-level RBAC for granular access control
- [ ] Multi-factor authentication (TOTP, email verification)

### v1.3.0
- [ ] Real-time document updates without restart
- [ ] Advanced reranking models
- [ ] Multilingual support

### v2.0.0
- [ ] Team collaboration features
- [ ] Fine-tuning capabilities
- [ ] Custom embedding models

---

## Contributors

Initial contributors: RAG Assistant Team

## License

This project is licensed under the MIT License - see [LICENSE](LICENSE) file for details.
