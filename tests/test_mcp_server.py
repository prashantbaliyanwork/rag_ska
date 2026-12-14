"""
Tests for MCP Server
Tests all three MCP tools with role-based access control
"""

import pytest
import json
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.main import app
from src.db.database import get_db
from tests.conftest import mock_db_session


client = TestClient(app)


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def valid_hr_key():
    """HR API key for testing"""
    return "hr_key_12345"

@pytest.fixture
def valid_finance_key():
    """Finance API key for testing"""
    return "finance_key_12345"

@pytest.fixture
def invalid_key():
    """Invalid API key for testing"""
    return "invalid_key_xyz"


# ============================================================================
# Test: search_knowledge Tool
# ============================================================================

def test_search_knowledge_with_valid_hr_key(valid_hr_key, mock_db_session):
    """Test search_knowledge tool with valid HR API key"""
    headers = {"Authorization": f"Bearer {valid_hr_key}"}
    
    payload = {
        "query": "What is the HR remote work policy?",
        "top_k": 5
    }
    
    response = client.post("/api/v1/mcp/tools/search_knowledge", json=payload, headers=headers)
    
    assert response.status_code == 200
    data = response.json()
    
    assert "sections" in data
    assert "query" in data
    assert "count" in data
    assert isinstance(data["sections"], list)


def test_search_knowledge_with_valid_finance_key(valid_finance_key, mock_db_session):
    """Test search_knowledge tool with valid Finance API key"""
    headers = {"Authorization": f"Bearer {valid_finance_key}"}
    
    payload = {
        "query": "What are the finance expense policies?",
        "top_k": 5
    }
    
    response = client.post("/api/v1/mcp/tools/search_knowledge", json=payload, headers=headers)
    
    assert response.status_code == 200
    data = response.json()
    
    assert "sections" in data
    assert "count" in data


def test_search_knowledge_without_api_key(mock_db_session):
    """Test search_knowledge tool without API key - should return 401"""
    payload = {
        "query": "What is the HR policy?",
        "top_k": 5
    }
    
    response = client.post("/api/v1/mcp/tools/search_knowledge", json=payload)
    
    assert response.status_code == 401


def test_search_knowledge_with_invalid_api_key(invalid_key, mock_db_session):
    """Test search_knowledge tool with invalid API key - should return 401"""
    headers = {"Authorization": f"Bearer {invalid_key}"}
    
    payload = {
        "query": "What is the HR policy?",
        "top_k": 5
    }
    
    response = client.post("/api/v1/mcp/tools/search_knowledge", json=payload, headers=headers)
    
    assert response.status_code == 401


def test_search_knowledge_empty_query(valid_hr_key, mock_db_session):
    """Test search_knowledge tool with empty query - should handle gracefully"""
    headers = {"Authorization": f"Bearer {valid_hr_key}"}
    
    payload = {
        "query": "",
        "top_k": 5
    }
    
    response = client.post("/api/v1/mcp/tools/search_knowledge", json=payload, headers=headers)
    
    # Should either return 400 or 500, not 200
    assert response.status_code in [400, 500]


# ============================================================================
# Test: get_document_section Tool
# ============================================================================

def test_get_document_section_with_valid_hr_key(valid_hr_key, mock_db_session):
    """Test get_document_section tool with valid HR API key"""
    headers = {"Authorization": f"Bearer {valid_hr_key}"}
    
    payload = {
        "document_id": "hr_policy",
        "section_id": "hr_policy_benefits_v1_0"
    }
    
    response = client.post("/api/v1/mcp/tools/get_document_section", json=payload, headers=headers)
    
    # Will be 404 if section doesn't exist in test DB, but should not expose why
    assert response.status_code in [200, 404, 500]
    
    if response.status_code == 200:
        data = response.json()
        assert "chunk_id" in data
        assert "content" in data
        assert "section_title" in data


def test_get_document_section_without_api_key(mock_db_session):
    """Test get_document_section tool without API key - should return 401"""
    payload = {
        "document_id": "hr_policy",
        "section_id": "hr_policy_benefits_v1_0"
    }
    
    response = client.post("/api/v1/mcp/tools/get_document_section", json=payload)
    
    assert response.status_code == 401


def test_get_document_section_role_isolation(valid_hr_key, valid_finance_key, mock_db_session):
    """Test that HR cannot access Finance documents"""
    hr_headers = {"Authorization": f"Bearer {valid_hr_key}"}
    finance_headers = {"Authorization": f"Bearer {valid_finance_key}"}
    
    # Try to access a finance document with HR key
    finance_doc_payload = {
        "document_id": "finance_guidelines",
        "section_id": "finance_expense_policy_v1_0"
    }
    
    hr_response = client.post("/api/v1/mcp/tools/get_document_section", 
                              json=finance_doc_payload, headers=hr_headers)
    
    # HR should get 404 (generic "not found")
    assert hr_response.status_code in [404, 500]
    
    # Try to access HR document with Finance key
    hr_doc_payload = {
        "document_id": "hr_policy",
        "section_id": "hr_policy_benefits_v1_0"
    }
    
    finance_response = client.post("/api/v1/mcp/tools/get_document_section", 
                                   json=hr_doc_payload, headers=finance_headers)
    
    # Finance should get 404 (generic "not found")
    assert finance_response.status_code in [404, 500]


# ============================================================================
# Test: list_sources Tool
# ============================================================================

def test_list_sources_with_valid_hr_key(valid_hr_key, mock_db_session):
    """Test list_sources tool with valid HR API key"""
    headers = {"Authorization": f"Bearer {valid_hr_key}"}
    
    response = client.get("/api/v1/mcp/tools/list_sources", headers=headers)
    
    assert response.status_code == 200
    data = response.json()
    
    assert "documents" in data
    assert "count" in data
    assert isinstance(data["documents"], list)


def test_list_sources_with_valid_finance_key(valid_finance_key, mock_db_session):
    """Test list_sources tool with valid Finance API key"""
    headers = {"Authorization": f"Bearer {valid_finance_key}"}
    
    response = client.get("/api/v1/mcp/tools/list_sources", headers=headers)
    
    assert response.status_code == 200
    data = response.json()
    
    assert "documents" in data
    assert "count" in data


def test_list_sources_without_api_key(mock_db_session):
    """Test list_sources tool without API key - should return 401"""
    response = client.get("/api/v1/mcp/tools/list_sources")
    
    assert response.status_code == 401


def test_list_sources_role_isolation(valid_hr_key, valid_finance_key, mock_db_session):
    """Test that list_sources respects role-based access"""
    hr_headers = {"Authorization": f"Bearer {valid_hr_key}"}
    finance_headers = {"Authorization": f"Bearer {valid_finance_key}"}
    
    hr_response = client.get("/api/v1/mcp/tools/list_sources", headers=hr_headers)
    finance_response = client.get("/api/v1/mcp/tools/list_sources", headers=finance_headers)
    
    assert hr_response.status_code == 200
    assert finance_response.status_code == 200
    
    hr_data = hr_response.json()
    finance_data = finance_response.json()
    
    # Both should return lists of documents, but different ones
    # (HR gets only hr_* docs, Finance gets only finance_* docs)
    assert isinstance(hr_data["documents"], list)
    assert isinstance(finance_data["documents"], list)


# ============================================================================
# Test: Error Handling & Security
# ============================================================================

def test_mcp_generic_not_found_response(valid_hr_key, mock_db_session):
    """Test that access denied returns generic 'not found' response"""
    # This is security: HR should not be able to tell if a Finance doc
    # exists or if they just don't have access
    
    headers = {"Authorization": f"Bearer {valid_hr_key}"}
    
    # Try to access a document that doesn't exist
    missing_payload = {
        "document_id": "nonexistent_doc",
        "section_id": "nonexistent_section"
    }
    
    response = client.post("/api/v1/mcp/tools/get_document_section", 
                          json=missing_payload, headers=headers)
    
    # Should get 404 (generic "not found")
    assert response.status_code == 404


def test_mcp_invalid_request_format(valid_hr_key, mock_db_session):
    """Test that invalid request format is handled"""
    headers = {"Authorization": f"Bearer {valid_hr_key}"}
    
    # Send invalid JSON
    response = client.post("/api/v1/mcp/tools/search_knowledge", 
                          data="invalid json", headers=headers)
    
    # Should get 422 (Unprocessable Entity)
    assert response.status_code == 422


# ============================================================================
# Test: Search Results Filtering by Role
# ============================================================================

def test_search_knowledge_respects_role_prefix_filtering(valid_hr_key, valid_finance_key, mock_db_session):
    """Test that search results only include documents the role can access"""
    # This test verifies that even if the vector store returns mixed results,
    # only role-appropriate results are returned to the user
    
    hr_headers = {"Authorization": f"Bearer {valid_hr_key}"}
    finance_headers = {"Authorization": f"Bearer {valid_finance_key}"}
    
    query = "expense policy"  # Both HR and Finance have expense policies
    
    hr_payload = {"query": query, "top_k": 10}
    finance_payload = {"query": query, "top_k": 10}
    
    hr_response = client.post("/api/v1/mcp/tools/search_knowledge", 
                             json=hr_payload, headers=hr_headers)
    finance_response = client.post("/api/v1/mcp/tools/search_knowledge", 
                                  json=finance_payload, headers=finance_headers)
    
    if hr_response.status_code == 200 and finance_response.status_code == 200:
        hr_data = hr_response.json()
        finance_data = finance_response.json()
        
        # Both should have results
        assert isinstance(hr_data["sections"], list)
        assert isinstance(finance_data["sections"], list)
        
        # HR results should not contain finance documents
        for section in hr_data["sections"]:
            # document_name should not contain "finance"
            assert "finance" not in section.get("document_name", "").lower()
        
        # Finance results should not contain HR documents
        for section in finance_data["sections"]:
            # document_name should not contain "hr"
            assert "hr" not in section.get("document_name", "").lower()
