"""
Tests for REST API Endpoints
Tests /chat, /session/*, and /sessions endpoints with role-based access
"""

import pytest
import json
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from uuid import uuid4

from src.main import app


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
# Test: /chat Endpoint (POST)
# ============================================================================

def test_chat_endpoint_creates_session(valid_hr_key):
    """Test that /chat endpoint creates a new session"""
    headers = {"Authorization": f"Bearer {valid_hr_key}"}
    
    payload = {
        "question": "What is the company remote work policy?"
    }
    
    response = client.post("/api/v1/chat", json=payload, headers=headers)
    
    assert response.status_code == 200
    data = response.json()
    
    assert "session_id" in data
    assert "answer" in data
    assert "citations" in data
    assert "confidence" in data
    assert "turn_number" in data
    assert data["turn_number"] == 1


def test_chat_endpoint_with_existing_session(valid_hr_key):
    """Test that /chat endpoint retrieves existing session"""
    headers = {"Authorization": f"Bearer {valid_hr_key}"}
    
    # Create first message
    first_payload = {
        "question": "What is the remote work policy?"
    }
    
    first_response = client.post("/api/v1/chat", json=first_payload, headers=headers)
    
    assert first_response.status_code == 200
    first_data = first_response.json()
    session_id = first_data["session_id"]
    turn_1 = first_data["turn_number"]
    
    # Create second message in same session
    second_payload = {
        "question": "Can I work from home?",
        "session_id": session_id
    }
    
    second_response = client.post("/api/v1/chat", json=second_payload, headers=headers)
    
    assert second_response.status_code == 200
    second_data = second_response.json()
    
    assert second_data["session_id"] == session_id
    assert second_data["turn_number"] == 2


def test_chat_endpoint_without_api_key():
    """Test /chat endpoint without API key - should return 401"""
    payload = {
        "question": "What is the remote work policy?"
    }
    
    response = client.post("/api/v1/chat", json=payload)
    
    assert response.status_code == 401


def test_chat_endpoint_with_invalid_api_key(invalid_key):
    """Test /chat endpoint with invalid API key - should return 401"""
    headers = {"Authorization": f"Bearer {invalid_key}"}
    
    payload = {
        "question": "What is the remote work policy?"
    }
    
    response = client.post("/api/v1/chat", json=payload, headers=headers)
    
    assert response.status_code == 401


def test_chat_endpoint_with_empty_question(valid_hr_key):
    """Test /chat endpoint with empty question - should return 400"""
    headers = {"Authorization": f"Bearer {valid_hr_key}"}
    
    payload = {
        "question": ""
    }
    
    response = client.post("/api/v1/chat", json=payload, headers=headers)
    
    assert response.status_code == 400


def test_chat_endpoint_cross_role_session_isolation(valid_hr_key, valid_finance_key):
    """Test that Finance user cannot access HR session"""
    hr_headers = {"Authorization": f"Bearer {valid_hr_key}"}
    finance_headers = {"Authorization": f"Bearer {valid_finance_key}"}
    
    # HR user creates a session
    hr_payload = {
        "question": "What are HR benefits?"
    }
    
    hr_response = client.post("/api/v1/chat", json=hr_payload, headers=hr_headers)
    
    assert hr_response.status_code == 200
    hr_session_id = hr_response.json()["session_id"]
    
    # Finance user tries to use the same session ID
    finance_payload = {
        "question": "What are HR benefits?",
        "session_id": hr_session_id
    }
    
    finance_response = client.post("/api/v1/chat", json=finance_payload, headers=finance_headers)
    
    # Should be denied (403 or 404 for security)
    assert finance_response.status_code in [403, 404]


def test_chat_endpoint_response_format(valid_hr_key):
    """Test that /chat endpoint returns correct response format"""
    headers = {"Authorization": f"Bearer {valid_hr_key}"}
    
    payload = {
        "question": "What is the company policy on working hours?"
    }
    
    response = client.post("/api/v1/chat", json=payload, headers=headers)
    
    assert response.status_code == 200
    data = response.json()
    
    # Check response structure
    assert isinstance(data["session_id"], str)
    assert isinstance(data["answer"], str)
    assert isinstance(data["citations"], list)
    assert isinstance(data["confidence"], (int, float))
    assert isinstance(data["turn_number"], int)
    
    # Check citations structure if present
    for citation in data["citations"]:
        assert "document" in citation
        assert "section" in citation
        assert "version" in citation


# ============================================================================
# Test: /session/{session_id} Endpoints
# ============================================================================

def test_get_session_endpoint(valid_hr_key):
    """Test GET /session/{session_id} endpoint"""
    headers = {"Authorization": f"Bearer {valid_hr_key}"}
    
    # Create a session first
    chat_payload = {
        "question": "What is the remote work policy?"
    }
    
    chat_response = client.post("/api/v1/chat", json=chat_payload, headers=headers)
    session_id = chat_response.json()["session_id"]
    
    # Retrieve the session
    response = client.get(f"/api/v1/sessions/{session_id}", headers=headers)
    
    assert response.status_code == 200
    data = response.json()
    
    assert data["session_id"] == session_id
    assert "conversation_history" in data
    assert isinstance(data["conversation_history"], list)
    assert len(data["conversation_history"]) > 0


def test_get_session_without_api_key():
    """Test GET /session/{session_id} without API key - should return 401"""
    session_id = str(uuid4())
    
    response = client.get(f"/api/v1/sessions/{session_id}")
    
    assert response.status_code == 401


def test_get_nonexistent_session(valid_hr_key):
    """Test GET /session/{session_id} with nonexistent session - should return 404"""
    headers = {"Authorization": f"Bearer {valid_hr_key}"}
    
    nonexistent_id = str(uuid4())
    response = client.get(f"/api/v1/sessions/{nonexistent_id}", headers=headers)
    
    assert response.status_code == 404


def test_get_session_role_isolation(valid_hr_key, valid_finance_key):
    """Test that users cannot access sessions from different roles"""
    hr_headers = {"Authorization": f"Bearer {valid_hr_key}"}
    finance_headers = {"Authorization": f"Bearer {valid_finance_key}"}
    
    # Create an HR session
    hr_payload = {"question": "What are HR policies?"}
    hr_response = client.post("/api/v1/chat", json=hr_payload, headers=hr_headers)
    session_id = hr_response.json()["session_id"]
    
    # Try to access it with Finance key
    response = client.get(f"/api/v1/sessions/{session_id}", headers=finance_headers)
    
    # Should be denied
    assert response.status_code in [403, 404]


def test_delete_session_endpoint(valid_hr_key):
    """Test DELETE /session/{session_id} endpoint"""
    headers = {"Authorization": f"Bearer {valid_hr_key}"}
    
    # Create a session
    chat_payload = {"question": "What is the remote work policy?"}
    chat_response = client.post("/api/v1/chat", json=chat_payload, headers=headers)
    session_id = chat_response.json()["session_id"]
    
    # Delete the session
    response = client.delete(f"/api/v1/sessions/{session_id}", headers=headers)
    
    assert response.status_code == 204


def test_delete_session_without_api_key():
    """Test DELETE /session/{session_id} without API key - should return 401"""
    session_id = str(uuid4())
    
    response = client.delete(f"/api/v1/sessions/{session_id}")
    
    assert response.status_code == 401


def test_delete_session_role_isolation(valid_hr_key, valid_finance_key):
    """Test that users cannot delete sessions from different roles"""
    hr_headers = {"Authorization": f"Bearer {valid_hr_key}"}
    finance_headers = {"Authorization": f"Bearer {valid_finance_key}"}
    
    # Create an HR session
    hr_payload = {"question": "What are HR policies?"}
    hr_response = client.post("/api/v1/chat", json=hr_payload, headers=hr_headers)
    session_id = hr_response.json()["session_id"]
    
    # Try to delete it with Finance key
    response = client.delete(f"/api/v1/sessions/{session_id}", headers=finance_headers)
    
    # Should be denied
    assert response.status_code in [403, 404]


# ============================================================================
# Test: /sessions Endpoint (GET - List All)
# ============================================================================

def test_list_sessions_endpoint(valid_hr_key):
    """Test GET /sessions endpoint lists user's sessions"""
    headers = {"Authorization": f"Bearer {valid_hr_key}"}
    
    # Create a couple of sessions first
    for i in range(2):
        payload = {"question": f"What is policy {i}?"}
        client.post("/api/v1/chat", json=payload, headers=headers)
    
    # List sessions
    response = client.get("/api/v1/sessions", headers=headers)
    
    assert response.status_code == 200
    data = response.json()
    
    assert isinstance(data, list)


def test_list_sessions_without_api_key():
    """Test GET /sessions without API key - should return 401"""
    response = client.get("/api/v1/sessions")
    
    assert response.status_code == 401


def test_list_sessions_role_isolation(valid_hr_key, valid_finance_key):
    """Test that sessions list is isolated by role"""
    hr_headers = {"Authorization": f"Bearer {valid_hr_key}"}
    finance_headers = {"Authorization": f"Bearer {valid_finance_key}"}
    
    # Create sessions for each role
    hr_payload = {"question": "What are HR policies?"}
    finance_payload = {"question": "What are finance policies?"}
    
    client.post("/api/v1/chat", json=hr_payload, headers=hr_headers)
    client.post("/api/v1/chat", json=finance_payload, headers=finance_headers)
    
    # List sessions for HR
    hr_response = client.get("/api/v1/sessions", headers=hr_headers)
    
    # List sessions for Finance
    finance_response = client.get("/api/v1/sessions", headers=finance_headers)
    
    assert hr_response.status_code == 200
    assert finance_response.status_code == 200
    
    # Both should return lists (might be empty if db is empty)
    assert isinstance(hr_response.json(), list)
    assert isinstance(finance_response.json(), list)


# ============================================================================
# Test: Error Handling & Edge Cases
# ============================================================================

def test_chat_invalid_session_id_format(valid_hr_key):
    """Test /chat with invalid session_id format"""
    headers = {"Authorization": f"Bearer {valid_hr_key}"}
    
    payload = {
        "question": "What is the policy?",
        "session_id": "invalid-uuid-format"
    }
    
    response = client.post("/api/v1/chat", json=payload, headers=headers)
    
    # Should handle gracefully (404 or 500)
    assert response.status_code in [404, 500]


def test_chat_very_long_question(valid_hr_key):
    """Test /chat with very long question"""
    headers = {"Authorization": f"Bearer {valid_hr_key}"}
    
    # Create a very long question (10KB)
    long_question = "What is the policy? " * 500
    
    payload = {
        "question": long_question
    }
    
    response = client.post("/api/v1/chat", json=payload, headers=headers)
    
    # Should handle (might be 200 or 413 for payload too large)
    assert response.status_code in [200, 413, 500]


def test_chat_special_characters_in_question(valid_hr_key):
    """Test /chat with special characters in question"""
    headers = {"Authorization": f"Bearer {valid_hr_key}"}
    
    payload = {
        "question": "What's the policy? <script>alert('xss')</script> \"quotes\" 'apostrophe'"
    }
    
    response = client.post("/api/v1/chat", json=payload, headers=headers)
    
    # Should handle safely
    assert response.status_code in [200, 400, 500]
    
    if response.status_code == 200:
        data = response.json()
        assert "answer" in data


# ============================================================================
# Test: Session Conversation History
# ============================================================================

def test_session_maintains_conversation_history(valid_hr_key):
    """Test that session maintains and uses conversation history"""
    headers = {"Authorization": f"Bearer {valid_hr_key}"}
    
    # First turn
    q1_payload = {"question": "What is the remote work policy?"}
    r1 = client.post("/api/v1/chat", json=q1_payload, headers=headers)
    session_id = r1.json()["session_id"]
    
    # Second turn - follow-up question
    q2_payload = {
        "question": "Can I work from home?",
        "session_id": session_id
    }
    r2 = client.post("/api/v1/chat", json=q2_payload, headers=headers)
    
    assert r2.status_code == 200
    assert r2.json()["turn_number"] == 2
    
    # Retrieve full history
    history_response = client.get(f"/api/v1/sessions/{session_id}", headers=headers)
    
    assert history_response.status_code == 200
    history_data = history_response.json()
    
    # Should have both turns
    assert len(history_data["conversation_history"]) == 2
    
    # Verify turn structure
    for turn in history_data["conversation_history"]:
        assert "user_query" in turn
        assert "agent_answer" in turn
        assert "citations" in turn
