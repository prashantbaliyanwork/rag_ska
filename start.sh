#!/bin/bash

# RAG Assistant - Start Script
# Installs all dependencies and starts Docker containers
# Usage: ./start.sh

set -e

echo "================================"
echo "RAG Assistant - Startup Script"
echo "================================"
echo ""

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if Docker is installed
echo -e "${YELLOW}[1/5] Checking Docker installation...${NC}"
if ! command -v docker &> /dev/null; then
    echo -e "${RED}ERROR: Docker is not installed. Please install Docker first.${NC}"
    exit 1
fi

if ! command -v docker-compose &> /dev/null && ! docker compose version &> /dev/null; then
    echo -e "${RED}ERROR: Docker Compose is not installed. Please install Docker Compose first.${NC}"
    exit 1
fi

echo -e "${GREEN}✓ Docker is installed${NC}"
echo ""

# Check if Python 3.9+ is installed (for local development)
echo -e "${YELLOW}[2/5] Checking Python installation...${NC}"
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}ERROR: Python 3 is not installed.${NC}"
    exit 1
fi

PYTHON_VERSION=$(python3 --version | cut -d' ' -f2 | cut -d'.' -f1,2)
echo -e "${GREEN}✓ Python ${PYTHON_VERSION} is installed${NC}"
echo ""

# Install Python dependencies locally
echo -e "${YELLOW}[3/5] Installing Python dependencies...${NC}"
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

source venv/bin/activate
pip install --upgrade pip setuptools wheel
pip install -r requirements.txt

echo -e "${GREEN}✓ Python dependencies installed${NC}"
echo ""

# Create necessary directories
echo -e "${YELLOW}[4/5] Setting up project directories...${NC}"
mkdir -p logs
mkdir -p data/sample
mkdir -p data/ingested
mkdir -p src
mkdir -p frontend
mkdir -p migrations

echo -e "${GREEN}✓ Project directories created${NC}"
echo ""

# Start Docker containers with seed data ingestion
echo -e "${YELLOW}[5/5] Starting Docker containers...${NC}"
echo "Starting services: Ollama, PostgreSQL, Chroma (pgvector), Backend, Frontend"
echo ""

# Use docker compose (v2 syntax)
docker compose up -d

echo ""
echo -e "${GREEN}✓ Docker containers started${NC}"
echo ""

# Wait for services to be healthy
echo -e "${YELLOW}Waiting for services to be healthy...${NC}"
max_attempts=60
attempt=0

while [ $attempt -lt $max_attempts ]; do
    if docker compose exec -T postgres pg_isready -U rag_user -d rag_assistant &> /dev/null && \
       docker compose exec -T ollama curl -s http://localhost:11434/api/status &> /dev/null && \
       docker compose exec -T backend curl -s http://localhost:8000/health &> /dev/null; then
        echo -e "${GREEN}✓ All services are healthy${NC}"
        break
    fi
    
    attempt=$((attempt + 1))
    if [ $((attempt % 10)) -eq 0 ]; then
        echo "Still waiting for services... ($attempt/$max_attempts)"
    fi
    sleep 1
done

if [ $attempt -eq $max_attempts ]; then
    echo -e "${YELLOW}Warning: Services took longer than expected to start${NC}"
fi

echo ""
echo -e "${YELLOW}Running document ingestion and seed data loading...${NC}"

# Run incremental seed ingestion
docker compose exec -T backend python3 -m src.scripts.seed_documents

echo ""
echo -e "${GREEN}✓ Seed documents ingested${NC}"
echo ""

echo "================================"
echo -e "${GREEN}RAG Assistant is ready!${NC}"
echo "================================"
echo ""
echo "Services running:"
echo "  - Backend API: http://localhost:8003"
echo "  - Frontend UI: http://localhost:5174"
echo "  - Ollama LLM: http://localhost:11435"
echo "  - PostgreSQL: localhost:5433"
echo ""
echo "API Keys for testing:"
echo "  - HR Role:     hr_key_12345"
echo "  - Finance Role: finance_key_12345"
echo ""
echo "Next steps:"
echo "  1. Open http://localhost:5173 in your browser"
echo "  2. Use an API key to login"
echo "  3. Start asking questions!"
echo ""
echo "To stop services: docker compose down"
echo "To view logs: docker compose logs -f backend"
echo ""
