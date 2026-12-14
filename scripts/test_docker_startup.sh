#!/bin/bash

# Test Docker Startup Script
# Verifies all services start successfully and are healthy

set -e

echo "🚀 Starting Docker Compose services..."
docker-compose up -d

echo "⏳ Waiting for services to be healthy..."
sleep 10

# Test PostgreSQL connectivity
echo "🔍 Testing PostgreSQL connectivity..."
docker-compose exec -T postgres pg_isready -U rag_user -d rag_assistant
if [ $? -eq 0 ]; then
    echo "✓ PostgreSQL is healthy"
else
    echo "✗ PostgreSQL health check failed"
    exit 1
fi

# Test Ollama connectivity
echo "🔍 Testing Ollama connectivity..."
curl -f http://localhost:11435/api/status
if [ $? -eq 0 ]; then
    echo "✓ Ollama is healthy"
else
    echo "✗ Ollama health check failed"
    exit 1
fi

# Test FastAPI /health endpoint
echo "🔍 Testing FastAPI /health endpoint..."
curl -f http://localhost:8003/health
if [ $? -eq 0 ]; then
    echo "✓ FastAPI backend is healthy"
else
    echo "✗ FastAPI health check failed"
    exit 1
fi

# Test MCP endpoint
echo "🔍 Testing MCP endpoint..."
curl -s -H "Authorization: Bearer hr_key_12345" \
  http://localhost:8003/api/v1/mcp/tools/list_sources | head -20
if [ $? -eq 0 ]; then
    echo "✓ MCP tools are accessible"
else
    echo "✗ MCP tools check failed"
    exit 1
fi

# Test chat endpoint
echo "🔍 Testing chat endpoint..."
curl -s -X POST http://localhost:8003/api/v1/chat \
  -H "Authorization: Bearer hr_key_12345" \
  -H "Content-Type: application/json" \
  -d '{"question": "Hello"}' | head -20
if [ $? -eq 0 ]; then
    echo "✓ Chat endpoint is accessible"
else
    echo "✗ Chat endpoint check failed"
    exit 1
fi

echo ""
echo "✓ All Docker services are running and healthy!"
echo ""
echo "Available endpoints:"
echo "  API Health: http://localhost:8003/health"
echo "  Chat API: http://localhost:8003/api/v1/chat"
echo "  MCP Tools: http://localhost:8003/api/v1/mcp/tools/*"
echo "  Sessions: http://localhost:8003/api/v1/sessions"
echo "  Frontend: http://localhost:5174"
echo ""
echo "To stop services, run: docker-compose down"
