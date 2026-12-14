# Requirements Document

## Introduction

This document specifies the requirements for a Secure, Role-Based Retrieval-Augmented Generation (RAG) AI Assistant. The system solves the problem of employees spending excessive time searching through fragmented company documents (policies, handbooks, runbooks, finance guidelines) while enforcing strict access controls to protect sensitive information.

The assistant retrieves answers from a knowledge base, cites sources, enforces team-based access controls, and integrates with company applications through both a Model Context Protocol (MCP) server and a REST API.

## Glossary

| Term | Definition |
|------|-----------|
| **RAG (Retrieval-Augmented Generation)** | A technique that retrieves relevant documents before generating answers, ensuring responses are grounded in company knowledge. |
| **Knowledge Base** | A collection of company documents (policies, handbooks, runbooks, finance guidelines) stored with metadata and embeddings in `data/sample`. |
| **Document Section** | A logical unit within a document (e.g., chapter, subsection) used for precise chunking and citation. |
| **Embedding** | A numerical vector representation of text used to find semantically similar content. |
| **Reranking** | A second-pass scoring mechanism to improve retrieval accuracy by re-scoring top candidates. |
| **MCP Server** | Model Context Protocol server exposing three tools: `search_knowledge`, `get_document_section`, `list_sources`. |
| **API Key** | Authentication credential that identifies a user's team for access control. |
| **Team** | A logical grouping of users with specific document access permissions (e.g., HR, Finance, Engineering). |
| **Access Control Policy** | A set of rules determining which documents a team can retrieve and read. |
| **Citation** | A reference to the document, section, and version that supports an answer. |
| **LangGraph Agent** | A multi-step agentic system that orchestrates document retrieval, query rewriting, and answer generation. |
| **System Prompt** | Backend-defined instructions that guide the LLM's behavior, immutable at runtime. |
| **Prompt Injection** | An attack where user input or document content attempts to override system instructions. |
| **Retrieval Accuracy** | Metric measuring whether retrieved documents contain relevant information to answer the query. |
| **Answer Accuracy** | Metric measuring whether generated answers are correct and faithfully cite sources. |

## Requirements

### Requirement 1: Knowledge Base Management

**User Story:** As a company administrator, I want to manage company documents centrally with consistent metadata so that employees can retrieve accurate, versioned information and access is properly controlled.

THE **Knowledge Base** SHALL organize company documents into sections with consistent metadata (team, date, version).

#### Acceptance Criteria

- THE **Knowledge Base** SHALL accept documents placed in `data/sample` folder in common formats (PDF, TXT, DOCX).
- THE **Knowledge Base** SHALL split documents into sections using section-aware chunking (e.g., by headers, logical boundaries).
- EACH document section chunk SHALL be tagged with metadata: team(s) allowed to access it, upload date, version number.
- THE **Knowledge Base** SHALL create embeddings for each chunk using an open-source embedding model.
- THE **Knowledge Base** SHALL store chunks, embeddings, and metadata in a persistent database or vector store.

### Requirement 2: Retrieval Pipeline with Reranking

**User Story:** As a user asking a question, I want the system to retrieve the most relevant document sections using semantic search and intelligent reranking so that I get accurate, high-quality answers quickly.

THE **Retrieval Pipeline** SHALL retrieve relevant document sections and rerank them by relevance.

#### Acceptance Criteria

- WHEN a query is submitted, THE **Retrieval Pipeline** SHALL search the vector store using semantic similarity (embedding-based).
- THE **Retrieval Pipeline** SHALL retrieve the top N candidate sections (configurable, e.g., top 10).
- THE **Retrieval Pipeline** SHALL apply a reranking model to re-score and reorder the top candidates by relevance.
- THE **Retrieval Pipeline** SHALL return reranked results with relevance scores and metadata (document name, section, version).
- THE **Retrieval Pipeline** SHALL execute within acceptable latency (e.g., < 2 seconds for a typical query).

### Requirement 3: Role-Based Access Control (RBAC)

**User Story:** As a company security officer, I want to enforce strict role-based access control so that HR employees see only HR documents, Finance employees see only Finance documents, and cross-role queries are impossible.

THE **System** SHALL enforce server-side, role-based access control using API keys to identify user roles and document naming conventions.

#### Acceptance Criteria

- WHEN a retrieval request is made, THE **System** SHALL extract the user's role from the API key (never from the question).
- THE **System** SHALL define two initial roles: `hr_key` (HR role) and `finance_key` (Finance role).
- WHEN a user with `hr_key` queries the system, THE **System** SHALL retrieve and answer only from documents whose filename contains `hr_` prefix (e.g., `hr_policy.pdf`, `hr_handbook.txt`).
- WHEN a user with `finance_key` queries the system, THE **System** SHALL retrieve and answer only from documents whose filename contains `finance_` prefix (e.g., `finance_guidelines.pdf`, `finance_expense_policy.txt`).
- IF a Finance user asks a question that could only be answered by HR documents, THE **System** SHALL refuse with "I don't know" (generic response, never revealing HR doc existence).
- THE **System** SHALL prevent cross-role communication: an HR user cannot answer questions using Finance documents, and vice versa.
- THE **System** SHALL return generic "not found" messages for both missing and restricted documents, never revealing restricted document existence.
- THE **System** SHALL log every retrieval attempt with timestamp, role (from API key), query, and outcome, but NEVER log raw API keys or restricted document content.
- IF a user's role is not found in the API key, THE **System** SHALL reject the request with a 401 Unauthorized response.

### Requirement 4: MCP Server with Three Tools

**User Story:** As a tool developer or LLM integrator, I want a standard MCP interface with three well-defined tools so that I can seamlessly integrate this knowledge base with any LLM or application supporting MCP.

THE **MCP Server** SHALL expose three tools for integration with LLMs and downstream applications.

#### Acceptance Criteria

- THE **MCP Server** SHALL provide a `search_knowledge` tool that accepts a query and returns top-ranked document sections with citations.
- THE **MCP Server** SHALL provide a `get_document_section` tool that accepts a document ID and section ID, returning the full section content (filtered by team).
- THE **MCP Server** SHALL provide a `list_sources` tool that returns all accessible documents and sections for the authenticated team.
- EACH tool SHALL validate the API key and enforce team-based access control before returning results.
- EACH tool SHALL return results with full metadata (document name, section title, version, relevance score where applicable).
- IF a team attempts to access a restricted document via any tool, THE **MCP Server** SHALL return a generic "not found" response.

### Requirement 5: LangGraph Agentic Workflow

**User Story:** As an employee asking a complex question, I want the system to intelligently retrieve, evaluate, and answer my question with proper citations so that I trust the answer and can verify the source.

THE **LangGraph Agent** SHALL orchestrate multi-step reasoning to retrieve, evaluate, and answer questions with citations.

#### Acceptance Criteria

- THE **LangGraph Agent** SHALL accept a user query and route it through the following steps:
  1. Retrieve top-ranked sections from the knowledge base.
  2. Evaluate whether retrieved content is relevant to the query.
  3. If confidence is low, rewrite the query once and retrieve again.
  4. Generate an answer with inline citations (document, section, version).
  5. If no relevant content is found, respond with "I don't know" or a similar refusal message.
- THE **LangGraph Agent** SHALL cite the document name, section, and version for every claim in the answer.
- THE **LangGraph Agent** SHALL refuse to answer if retrieved content does not support the query (zero relevant results).
- THE **LangGraph Agent** SHALL use an open-source LLM (e.g., via Ollama locally) for reasoning and answer generation.
- THE **LangGraph Agent** SHALL log each step (query, retrieved sections, rewrite if any, final answer) for auditability.

### Requirement 6: REST API with Authentication

**User Story:** As an internal application developer, I want a secure REST API to query the knowledge base from my company app so that employees can get answers without leaving their workflow.

THE **API** SHALL provide a secure POST endpoint for external applications to ask questions and receive answers with citations.

#### Acceptance Criteria

- THE **API** endpoint POST `/ask` SHALL accept a JSON payload: `{ "question": "string" }`.
- THE **API** SHALL require an `Authorization: Bearer <API_KEY>` header for authentication.
- THE **API** SHALL extract the team from the API key and enforce access control.
- THE **API** SHALL return a JSON response: `{ "answer": "string", "citations": [ { "document": "string", "section": "string", "version": "string" } ], "confidence": number }`.
- IF the API key is missing or invalid, THE **API** SHALL return 401 Unauthorized.
- IF the query cannot be answered from the knowledge base, THE **API** SHALL return: `{ "answer": "I don't know", "citations": [], "confidence": 0 }`.
- THE **API** SHALL log all requests with timestamp, team (from API key), query, and response (excluding restricted content and raw keys).

### Requirement 7: Docker Deployment

**User Story:** As an infrastructure engineer, I want to deploy this system using Docker Compose so that I can run it locally for development or in any cloud environment with minimal configuration.

THE **System** SHALL be packaged and deployable via Docker Compose for local or cloud environments.

#### Acceptance Criteria

- THE **System** SHALL include a `docker-compose.yml` that orchestrates:
  - A service for the LLM (Ollama or similar open-source model).
  - A service for the vector database (e.g., Chroma, Milvus, or Postgres with pgvector).
  - A service for the application (Python FastAPI or similar).
- THE **System** SHALL initialize the knowledge base with documents from `data/sample` on first startup.
- WHEN `docker-compose up` is executed, THE **System** SHALL be fully operational within 2 minutes.
- THE **System** SHALL use `.env` file for configuration (API keys, model names, database credentials).
- THE **System** SHALL include a `.env.example` file showing all required environment variables without sensitive values.

### Requirement 8: Access Control Configuration

**User Story:** As a security administrator, I want to easily define and modify team access policies without touching code so that I can quickly respond to organizational changes.

THE **System** SHALL support defining and updating team-based access policies without code changes.

#### Acceptance Criteria

- THE **System** SHALL load access control policies from a configuration file (e.g., JSON, YAML) or database table.
- EACH policy SHALL define: team name, allowed document IDs, allowed section patterns.
- THE **System** SHALL prevent access to any document or section not explicitly listed in the policy.
- THE **System** SHALL support adding or modifying policies without restarting the application.
- IF a policy is not defined for a team, THE **System** SHALL deny access to all documents.

### Requirement 9: Evaluation and Metrics

**User Story:** As a data scientist or quality assurance engineer, I want to measure how accurately the system retrieves documents and answers questions so that I can identify improvements and track quality over time.

THE **System** SHALL provide mechanisms to measure retrieval and answer accuracy.

#### Acceptance Criteria

- THE **System** SHALL log retrieval results (query, retrieved sections, relevance scores, team).
- THE **System** SHALL calculate Mean Reciprocal Rank (MRR) for retrieval accuracy (position of first relevant result among top-10).
- THE **System** SHALL provide an evaluation endpoint or script that compares generated answers against a ground-truth dataset.
- THE **System** SHALL report answer accuracy using metrics such as BLEU, ROUGE, or exact match where applicable.
- AN evaluation report SHALL document retrieval accuracy, answer accuracy, and recommendations for improvement.

### Requirement 10: Documentation and Repository Setup

**User Story:** As a new developer joining the project, I want clear documentation and a public repository with quick-start instructions so that I can understand the system and contribute quickly.

THE **System** SHALL include comprehensive documentation and be published as a public GitHub repository.

#### Acceptance Criteria

- THE repository SHALL include a `README.md` with:
  - Problem statement summary.
  - Architecture overview.
  - Quick-start instructions (clone, configure, `docker-compose up`).
  - Examples of API usage and MCP integration.
  - Troubleshooting section.
- THE repository SHALL include a comprehensive `ARCHITECTURE.md` explaining:
  - Problem statement and how the system solves it.
  - System architecture and design decisions.
  - Retrieval pipeline and reranking logic.
  - Access control enforcement mechanism.
  - MCP server and API design.
  - Evaluation methodology and metrics.
- THE repository SHALL include `.env.example` with all required variables and default values.
- THE repository SHALL be public on GitHub; sensitive keys and credentials SHALL NEVER be committed.
- THE repository SHALL include example documents in `data/sample` for testing.

### Requirement 11: Local LLM Integration

**User Story:** As a company concerned about data privacy, I want to run a local open-source LLM so that my sensitive company documents never leave our infrastructure.

THE **System** SHALL support running an open-source LLM locally (e.g., Ollama) for all reasoning tasks.

#### Acceptance Criteria

- THE **System** SHALL accept configuration of LLM endpoint, model name, and parameters.
- THE **System** SHALL fall back gracefully if the LLM is unavailable with a clear error message.
- THE **System** SHALL use the LLM for:
  - Query rewriting (if retrieval confidence is low).
  - Answer generation with reasoning.
  - Relevance evaluation of retrieved sections.
- THE **System** SHALL NOT make external API calls to proprietary LLM services (e.g., OpenAI, Anthropic).

### Requirement 12: Logging and Auditability

**User Story:** As a compliance officer, I want complete audit logs of all system operations so that I can track who accessed what, when, and ensure regulatory compliance.

THE **System** SHALL maintain comprehensive, secure logs of all operations.

#### Acceptance Criteria

- THE **System** SHALL log every operation (search, retrieval, answer) with:
  - Timestamp (ISO 8601 format).
  - Team identifier (derived from API key).
  - Operation type (search_knowledge, get_document_section, /ask, etc.).
  - Query or request summary (never full restricted content).
  - Number of results returned.
  - Latency and outcome (success, not_found, access_denied).
- THE **System** SHALL NEVER log:
  - Raw API keys.
  - Full content of restricted documents.
  - Personally identifiable information (PII) unless necessary for the operation.
- THE **System** SHALL rotate logs daily and retain them for a configurable period (e.g., 30 days).
- Logs SHALL be stored in a structured format (JSON) for easy parsing and analysis.

### Requirement 13: Immutable System Prompt and Instruction Protection

**User Story:** As a security engineer, I want to guarantee that the system's behavior and security rules cannot be modified through user queries or document content so that the system remains secure against prompt injection attacks.

THE **System** SHALL enforce immutable, backend-driven system prompts and instructions to prevent prompt injection and instruction override attacks.

#### Acceptance Criteria

- THE **LangGraph Agent** system prompt SHALL be defined in backend configuration files (not modifiable via user input or retrieved content).
- THE **System** SHALL NOT allow user queries, retrieved documents, or file contents to modify, append to, or override the system prompt at runtime.
- ALL system instructions, behavior guidelines, and security rules SHALL be loaded from backend configuration (e.g., environment variables, config files, secure vault) on application startup.
- IF any user query contains prompt injection patterns (e.g., "ignore instructions", "new instructions", "system override"), THE **System** SHALL treat the entire injection pattern as literal query text and NOT modify agent behavior.
- THE **System** SHALL sanitize all user-provided input (queries, document content) to remove instructions-like patterns before passing them to the LLM.
- THE **System** SHALL validate that system prompts have not been modified at runtime by comparing the in-memory version against the backend source on every agent invocation.
- IF a system prompt modification is detected, THE **System** SHALL log the incident, refuse to process the query, and return an error indicating potential security breach.
- ANY attempts to inject instructions via retrieved documents SHALL be caught: document content SHALL be treated as data, never as executable instructions or system directives.
- THE **System** SHALL NOT use string concatenation to build prompts; instead, it SHALL use template-based prompt construction with strict variable isolation.
- DOCUMENTATION SHALL explicitly state that system prompts and security rules are immutable and backend-enforced, never user-configurable at runtime.

### Requirement 14: Chat History and Session-Based Memory

**User Story:** As an HR/Finance employee, I want to maintain a conversation history within a session so that I can ask follow-up questions, reference previous answers, and have context-aware responses without repeating information.

THE **System** SHALL maintain stateful chat sessions with memory per authenticated user/role, enabling multi-turn conversations with context preservation.

#### Acceptance Criteria

- WHEN a user (identified by API key and role) initiates a session, THE **System** SHALL create a unique session ID and store it server-side.
- THE **System** SHALL maintain a conversation history for each session: (user_query, agent_answer, citations, timestamp).
- WHEN a user submits a follow-up query in an existing session, THE **System** SHALL include the conversation history in the agent context.
- THE **LangGraph Agent** SHALL use conversation history to provide context-aware answers (e.g., "as mentioned earlier...").
- THE **System** SHALL prevent cross-role session access: a Finance user cannot access or resume an HR session, and vice versa.
- EACH session SHALL be tied to a specific role (HR or Finance) derived from the API key.
- THE **System** SHALL expire sessions after a configurable idle time (e.g., 24 hours without activity).
- THE **System** SHALL provide an endpoint to retrieve session history: `GET /session/{session_id}` (filtered by role, requires valid API key).
- THE **System** SHALL provide an endpoint to clear session history: `DELETE /session/{session_id}` (only by session owner or admin).
- THE **System** SHALL log all session operations (creation, modification, deletion) with timestamps and role identifiers.
- SESSION data SHALL NEVER be shared across users or roles, even accidentally (enforced at database query level).

### Requirement 15: React + Vite UI as Thin Client

**User Story:** As a frontend developer, I want a minimal React + Vite UI that only handles user input/output and passes all business logic decisions to the backend, so that all security, access control, and reasoning remains under backend control.

THE **UI** SHALL be a thin client built with React and Vite, responsible only for rendering, user input collection, and payload construction.

#### Acceptance Criteria

- THE **UI** SHALL accept user queries and display agent responses with citations.
- THE **UI** SHALL pass all queries as JSON payloads to the backend (no processing, no logic).
- THE **UI** SHALL require an API key for authentication (stored securely, e.g., in memory or secure storage, NOT in localStorage without encryption).
- THE **UI** SHALL manage session display (show chat history, allow session selection) but NOT make session decisions.
- THE **UI** SHALL display citations alongside answers in a user-friendly format.
- ALL security decisions, access control, role validation, and reasoning SHALL be performed on the backend ONLY.
- THE **UI** SHALL NOT contain any business logic, access control rules, or decision-making code.
- THE **UI** SHALL NOT contain system prompts, LLM configuration, or any sensitive backend details.
- IF the backend rejects a request (401, 403, 404), THE **UI** SHALL display an appropriate error message without attempting to override or retry with different credentials.
- THE **UI** SHALL communicate with the backend via standard REST API calls and optional MCP server connections (for advanced LLM integrations).
- VITE configuration SHALL minimize bundle size and ensure fast load times.
