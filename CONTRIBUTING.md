# Contributing Guide

Thank you for your interest in contributing to the RAG Assistant! This guide will help you get started with development.

## Code of Conduct

We are committed to providing a welcoming and inclusive environment for all contributors. Please treat all community members with respect and professionalism.

## Ways to Contribute

- **Report Bugs**: Found an issue? Open a GitHub issue with reproduction steps
- **Suggest Enhancements**: Have an idea? Open a GitHub discussion
- **Submit Code**: Fix bugs, implement features, improve documentation
- **Improve Documentation**: Help us write better docs and examples
- **Share Feedback**: Let us know what you think

## Development Setup

### Prerequisites

Before you start, ensure you have the following installed:

- **Node.js** 18+ and npm 9+ (for frontend)
- **Python** 3.9+ and pip (for backend)
- **Docker** and Docker Compose (for database and LLM)
- **Git** (for version control)

### Quick Start

1. **Clone the repository:**
   ```bash
   git clone https://github.com/yourusername/rag-ska.git
   cd rag-ska
   ```

2. **Set up environment variables:**
   ```bash
   # Backend environment
   cp .env.example .env
   
   # Frontend environment
   cd frontend
   cp .env.example .env.local
   cd ..
   ```

3. **Install dependencies:**
   ```bash
   # Backend
   pip install -r requirements.txt
   
   # Frontend
   cd frontend
   npm install
   cd ..
   ```

4. **Start services:**
   ```bash
   # Start Docker containers (Ollama, PostgreSQL)
   docker compose up -d
   
   # In one terminal: Run backend
   python -m uvicorn src.main:app --reload --host 0.0.0.0 --port 8003
   
   # In another terminal: Run frontend
   cd frontend
   npm run dev
   ```

5. **Access the application:**
   - Frontend: http://localhost:5174
   - Backend API: http://localhost:8003
   - API Docs: http://localhost:8003/docs
   - Ollama LLM: http://localhost:11434

### Docker Compose Services

The `docker-compose.yml` file starts:

- **ollama** (port 11434): Local LLM inference engine
- **postgres** (port 5432): Vector database with pgvector
- **pgvector**: PostgreSQL extension for semantic search

To view logs:
```bash
docker compose logs -f [service-name]
```

## Running Tests

### Backend Tests

```bash
# Run all tests
pytest

# Run specific test file
pytest tests/test_chat.py

# Run with verbose output
pytest -v

# Run with coverage report
pytest --cov=src --cov-report=html
```

### Frontend Tests

```bash
cd frontend

# Run all tests
npm test

# Run tests in watch mode
npm run test:watch

# Run with coverage
npm run test:coverage

# Run E2E tests
npm run test:e2e
```

### Integration Tests

```bash
# Requires all services running (docker compose up -d)
pytest tests/integration/

# Frontend integration tests
cd frontend
npm run test:integration
```

## Code Style Guidelines

### Python

We follow **PEP 8** with these conventions:

```python
# Imports grouped: stdlib, third-party, local
import os
import logging
from typing import List, Optional

from fastapi import FastAPI
from sqlalchemy import create_engine

from src.config.settings import Settings
from src.db.database import init_db

# Functions documented with docstrings
def get_user_role(api_key: str) -> str:
    """
    Extract user role from API key.
    
    Args:
        api_key: The API key from Authorization header
        
    Returns:
        The user role (hr or finance)
        
    Raises:
        ValueError: If API key is invalid
    """
    # Implementation
    pass

# Type hints required
def process_documents(docs: List[str], chunk_size: int = 512) -> dict[str, any]:
    pass
```

**Formatting Tools:**
```bash
# Format code with Black
black src/

# Check style with Flake8
flake8 src/

# Check type hints with Mypy
mypy src/
```

### JavaScript/React

We follow **ESLint** and **Prettier** conventions:

```javascript
// Imports at top, organized
import React, { useState, useEffect } from 'react';
import axios from 'axios';

// Components use PascalCase
export function ChatComponent() {
  const [messages, setMessages] = useState([]);
  
  // Hooks organized together
  useEffect(() => {
    // Effect
  }, []);
  
  return (
    <div className="container">
      {/* JSX */}
    </div>
  );
}

// Utility functions use camelCase
export const formatMessage = (msg) => {
  return msg.trim();
};
```

**Formatting Tools:**
```bash
cd frontend

# Format code with Prettier
npm run format

# Lint code with ESLint
npm run lint

# Fix linting issues
npm run lint:fix
```

### Naming Conventions

| Type | Convention | Example |
|------|-----------|---------|
| Python functions | snake_case | `get_user_role()` |
| Python classes | PascalCase | `DocumentProcessor` |
| Python constants | UPPER_SNAKE_CASE | `DEFAULT_CHUNK_SIZE = 512` |
| JS functions | camelCase | `getUserRole()` |
| React components | PascalCase | `ChatComponent` |
| React hooks | camelCase | `useChat()` |
| CSS classes | kebab-case | `chat-container` |

## Commit Guidelines

Write clear, descriptive commit messages:

```bash
# Good
git commit -m "feat: add role-based document filtering in retrieval pipeline"
git commit -m "fix: prevent prompt injection in system prompt validation"
git commit -m "docs: update SECURITY.md with RBAC implementation details"

# Avoid
git commit -m "update code"
git commit -m "WIP"
git commit -m "asdf"
```

**Commit Types:**
- `feat:` - New feature
- `fix:` - Bug fix
- `docs:` - Documentation
- `style:` - Code style changes (formatting, missing semicolons, etc.)
- `refactor:` - Code refactoring
- `perf:` - Performance improvements
- `test:` - Test additions or updates
- `chore:` - Build, dependencies, etc.

## Pull Request Process

1. **Create a feature branch:**
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. **Make your changes:**
   - Write code following style guidelines
   - Add tests for new functionality
   - Update documentation as needed

3. **Run tests locally:**
   ```bash
   # Backend
   pytest --cov=src
   
   # Frontend
   cd frontend
   npm test
   ```

4. **Push your branch:**
   ```bash
   git push origin feature/your-feature-name
   ```

5. **Open a Pull Request:**
   - Use a descriptive title
   - Reference related issues
   - Include a summary of changes
   - Link before/after screenshots for UI changes

**PR Template:**
```markdown
## Description
Brief description of what this PR does

## Related Issue
Fixes #123

## Type of Change
- [ ] Bug fix
- [ ] New feature
- [ ] Breaking change
- [ ] Documentation update

## Testing
- [ ] Unit tests added/updated
- [ ] Integration tests pass
- [ ] Manual testing completed

## Checklist
- [ ] Code follows style guidelines
- [ ] No hardcoded secrets or API keys
- [ ] Documentation updated
- [ ] Tests pass locally
```

## Project Structure

```
rag_ska/
├── frontend/              # React + Vite frontend
│   ├── src/
│   │   ├── components/   # React components
│   │   ├── pages/        # Page components
│   │   ├── services/     # API service layer
│   │   └── __tests__/    # Component tests
│   ├── vitest.config.js
│   └── package.json
├── src/                   # Python backend
│   ├── config/           # Configuration
│   ├── db/               # Database layer
│   ├── routers/          # API endpoints
│   ├── services/         # Business logic
│   ├── servers/          # MCP server
│   └── main.py           # FastAPI app
├── tests/                # Backend tests
├── data/sample/          # Sample documents
├── config/               # Configuration files
├── requirements.txt      # Python dependencies
└── docker-compose.yml    # Docker services
```

## Important Files

- **`.env.example`** - Environment variable template (commit this)
- **`.env`** - Local environment (DO NOT commit)
- **`.gitignore`** - Files to ignore (commit this)
- **`config/system_prompt.txt`** - System prompt (commit this, immutable at runtime)
- **`requirements.txt`** - Python dependencies (commit changes)
- **`frontend/package.json`** - Node.js dependencies (commit changes)

## Security Considerations

When contributing:

1. **Never commit secrets:**
   - API keys, passwords, tokens
   - Private keys or certificates
   - Personal information

2. **Use `.env.example` for defaults:**
   - Environment variable templates with placeholder values
   - No real secrets in examples

3. **Follow OWASP guidelines:**
   - Input validation and sanitization
   - SQL injection prevention (use parameterized queries)
   - XSS prevention (escape user input in JSX)
   - CSRF protection for state-changing operations

4. **Report security issues privately:**
   - Email security@example.com instead of opening public issues
   - See SECURITY.md for responsible disclosure process

## Documentation Standards

Write clear documentation:

```markdown
# Feature Name

## Overview
Brief explanation of what this feature does

## Usage
```bash
# Example command or code
```

## Parameters
| Param | Type | Description |
|-------|------|-------------|
| name | string | What it is |

## Examples
Concrete examples of using the feature

## See Also
Links to related features or documentation
```

## Getting Help

- **Questions:** Open a GitHub Discussion
- **Bugs:** Open a GitHub Issue with reproduction steps
- **Security:** Email security@example.com
- **Chat:** Join our Discord community (if available)

## License

By contributing, you agree your contributions are licensed under the same license as this project.

---

Thank you for contributing to the RAG Assistant! 🚀
