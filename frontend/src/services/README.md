# API Service Layer

## Overview

The API service layer (`api.js`) is an axios-based HTTP client that abstracts all API calls for the frontend. It provides structured error handling, request/response logging, and automatic Authorization header injection.

## Features

- **Axios Instance**: Pre-configured with base URL from environment variables
- **Interceptors**: Automatic Authorization header injection and comprehensive error handling
- **Services**: Two service objects (`chatService` and `sessionService`) with methods for all backend endpoints
- **Error Handling**: Structured error responses with type classification (auth, network, server)
- **Logging**: Non-sensitive request/response logging with timing
- **Environment Configuration**: Support for API_BASE_URL via environment variables

## Usage

### Environment Setup

Create a `.env.local` file in the frontend directory with:

```
VITE_API_BASE_URL=http://localhost:8003
```

Or use the default of `http://localhost:8003`.

### Chat Service

Send messages and start/continue conversations:

```javascript
import { chatService } from './services/api'

// New conversation
try {
  const response = await chatService.sendMessage(
    'your-api-key',
    null,
    'What is the company policy?'
  )
  console.log(response)
  // { session_id, answer, citations, confidence, turn_number }
} catch (error) {
  console.error(error)
  // { status, message, type: 'auth'|'network'|'server' }
}

// Continue conversation
try {
  const response = await chatService.sendMessage(
    'your-api-key',
    'session-123',
    'Tell me more'
  )
} catch (error) {
  // Handle error
}
```

### Session Service

Manage user sessions:

```javascript
import { sessionService } from './services/api'

// List all sessions
try {
  const sessions = await sessionService.listSessions('your-api-key')
  // [{ session_id, created_at, turn_count }, ...]
} catch (error) {
  // Handle error
}

// Get specific session
try {
  const session = await sessionService.getSession('your-api-key', 'session-123')
  // { session_id, created_at, turns: [...] }
} catch (error) {
  // Handle error
}

// Delete session
try {
  const result = await sessionService.deleteSession('your-api-key', 'session-123')
  // { status: 'deleted' }
} catch (error) {
  // Handle error
}
```

## Error Handling

All service methods throw structured error objects on failure:

```javascript
{
  status: number,           // HTTP status code or 0 for network errors
  message: string,          // Human-readable error message
  type: 'auth'|'network'|'server',  // Error category
  originalError: Error      // The original axios error (for debugging)
}
```

### Error Types

- **Auth Errors** (401, 403):
  - 401: Invalid API key
  - 403: Access denied
  
- **Server Errors** (5xx and others):
  - Returned when backend returns 5xx status or other error responses
  
- **Network Errors** (0):
  - No response from server
  - Request setup failures
  - Connection timeouts

## Request/Response Logging

The service automatically logs request and response information (non-sensitive) to the browser console:

```
→ POST /chat
← POST /chat → 200 (1234ms)
→ GET /sessions
← GET /sessions → 200 (567ms)
```

**Note**: API keys and response content are never logged.

## Implementation Details

### Authorization Header

The Authorization header is injected via a request interceptor. The API key must be passed to each service method and is temporarily stored in `sessionStorage` during the request, then cleared immediately after.

### Timeout

Requests have a 30-second timeout by default.

### Base URL

The base URL is configured from the `VITE_API_BASE_URL` environment variable (Vite convention). If not set, defaults to `http://localhost:8003`.

## Testing

Tests are provided in `api.test.js` using Vitest. Run tests with:

```bash
npm test
```

Tests cover:
- Successful requests with and without session IDs
- Error handling (401, 403, 500, network errors)
- Session list operations
- Session detail retrieval
- Session deletion
- API key cleanup in success and error cases

## API Endpoints Reference

### Chat
- **POST /chat**: Send a message
  - Request: `{ question, session_id: null|string }`
  - Response: `{ session_id, answer, citations, confidence, turn_number }`

### Sessions
- **GET /sessions**: List all sessions
  - Response: `{ sessions: [...] }`
- **GET /session/{session_id}**: Get session details
  - Response: `{ session_id, created_at, turns }`
- **DELETE /session/{session_id}**: Delete session
  - Response: `{ status: 'deleted' }`

All endpoints require Authorization header with Bearer token (API key).
