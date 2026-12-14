"""
Tests for Audit Logging System
Tests structured logging, sanitization, and log retrieval
"""

import pytest
import json
import os
import tempfile
from pathlib import Path

from src.services.logger import AuditLogger, get_audit_logger


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def temp_log_dir():
    """Create a temporary directory for test logs"""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir

@pytest.fixture
def test_logger(temp_log_dir):
    """Create a test logger instance with temporary directory"""
    return AuditLogger(
        log_dir=temp_log_dir,
        log_file="test_audit.log",
        log_level="DEBUG"
    )


# ============================================================================
# Test: Log Operation Structure
# ============================================================================

def test_log_operation_basic_structure(test_logger, temp_log_dir):
    """Test that logged operations have correct JSON structure"""
    test_logger.log_operation(
        event_type="search_knowledge",
        role="hr",
        query_summary="What is the remote work policy?",
        results_count=5,
        latency_ms=850,
        status="success"
    )
    
    # Read the log file
    log_path = Path(temp_log_dir) / "test_audit.log"
    assert log_path.exists()
    
    with open(log_path, 'r') as f:
        log_line = f.readline().strip()
    
    log_entry = json.loads(log_line)
    
    # Verify structure
    assert log_entry["event_type"] == "search_knowledge"
    assert log_entry["role"] == "hr"
    assert log_entry["query_summary"] == "What is the remote work policy?"
    assert log_entry["results_count"] == 5
    assert log_entry["latency_ms"] == 850
    assert log_entry["status"] == "success"
    assert "timestamp" in log_entry


def test_log_operation_with_additional_data(test_logger, temp_log_dir):
    """Test that additional data is logged correctly"""
    additional_data = {
        "model": "llama2",
        "confidence_threshold": 0.5
    }
    
    test_logger.log_operation(
        event_type="/chat",
        role="finance",
        query_summary="Expense policy",
        results_count=3,
        latency_ms=500,
        status="success",
        additional_data=additional_data
    )
    
    log_path = Path(temp_log_dir) / "test_audit.log"
    
    with open(log_path, 'r') as f:
        log_line = f.readline().strip()
    
    log_entry = json.loads(log_line)
    
    # Verify additional data is included
    assert log_entry.get("model") == "llama2"
    assert log_entry.get("confidence_threshold") == 0.5


# ============================================================================
# Test: Sanitization
# ============================================================================

def test_sanitize_query_truncation(test_logger):
    """Test that long queries are truncated"""
    long_query = "What is the policy? " * 10  # Very long query
    
    sanitized = test_logger._sanitize_query(long_query, max_length=50)
    
    # Should be truncated to max_length + "..."
    assert len(sanitized) <= 53
    assert sanitized.endswith("...")


def test_sanitize_api_key_hashing(test_logger):
    """Test that API keys are hashed, not stored raw"""
    api_key = "hr_key_12345"
    
    hashed = test_logger._hash_api_key(api_key)
    
    # Should be hashed (not equal to original)
    assert hashed != api_key
    # Should be truncated hash (16 chars)
    assert len(hashed) == 16
    # Should be deterministic (same input = same hash)
    assert hashed == test_logger._hash_api_key(api_key)


def test_no_raw_api_key_in_logs(test_logger, temp_log_dir):
    """Test that raw API keys are never logged"""
    api_key = "hr_key_12345"
    
    test_logger.log_operation(
        event_type="search_knowledge",
        role="hr",
        api_key=api_key,
        status="success"
    )
    
    log_path = Path(temp_log_dir) / "test_audit.log"
    
    with open(log_path, 'r') as f:
        log_content = f.read()
    
    # Raw API key should NOT be in the log
    assert api_key not in log_content
    # But hashed version should be
    assert "api_key_hash" in log_content


def test_no_sensitive_fields_in_additional_data(test_logger, temp_log_dir):
    """Test that sensitive fields are removed from additional data"""
    test_logger.log_operation(
        event_type="search_knowledge",
        role="hr",
        status="success",
        additional_data={
            "model": "llama2",
            "api_key": "should_not_appear",
            "password": "should_not_appear",
            "document_content": "sensitive content",
            "pii": "should_not_appear"
        }
    )
    
    log_path = Path(temp_log_dir) / "test_audit.log"
    
    with open(log_path, 'r') as f:
        log_line = f.readline().strip()
    
    log_entry = json.loads(log_line)
    
    # Safe field should be there
    assert log_entry.get("model") == "llama2"
    # Sensitive fields should NOT be there
    assert "api_key" not in log_entry
    assert "password" not in log_entry
    assert "document_content" not in log_entry
    assert "pii" not in log_entry


# ============================================================================
# Test: Access Denied Logging
# ============================================================================

def test_log_access_denied(test_logger, temp_log_dir):
    """Test that access denied is logged correctly"""
    test_logger.log_access_denied(
        event_type="get_document_section",
        role="hr",
        query_summary="Finance document ID",
        reason="access_denied_by_role"
    )
    
    log_path = Path(temp_log_dir) / "test_audit.log"
    
    with open(log_path, 'r') as f:
        log_line = f.readline().strip()
    
    log_entry = json.loads(log_line)
    
    assert log_entry["event_type"] == "get_document_section"
    assert log_entry["status"] == "access_denied"
    assert log_entry["denial_reason"] == "access_denied_by_role"
    assert log_entry["results_count"] == 0


# ============================================================================
# Test: Error Logging
# ============================================================================

def test_log_error(test_logger, temp_log_dir):
    """Test that errors are logged correctly"""
    test_logger.log_error(
        event_type="search_knowledge",
        role="hr",
        query_summary="Some query",
        error_message="Connection timeout after 30s"
    )
    
    log_path = Path(temp_log_dir) / "test_audit.log"
    
    with open(log_path, 'r') as f:
        log_line = f.readline().strip()
    
    log_entry = json.loads(log_line)
    
    assert log_entry["status"] == "error"
    assert "error_message" in log_entry
    assert "Connection timeout" in log_entry["error_message"]


def test_error_message_truncation(test_logger, temp_log_dir):
    """Test that long error messages are truncated"""
    long_error = "Error: " * 100  # Very long error
    
    test_logger.log_error(
        event_type="search_knowledge",
        role="hr",
        error_message=long_error
    )
    
    log_path = Path(temp_log_dir) / "test_audit.log"
    
    with open(log_path, 'r') as f:
        log_line = f.readline().strip()
    
    log_entry = json.loads(log_line)
    
    # Error message should be truncated
    assert len(log_entry["error_message"]) <= 200


# ============================================================================
# Test: Log Retrieval
# ============================================================================

def test_get_logs_basic(test_logger, temp_log_dir):
    """Test retrieving logs"""
    # Log some operations
    for i in range(3):
        test_logger.log_operation(
            event_type="search_knowledge",
            role="hr",
            query_summary=f"Query {i}",
            status="success"
        )
    
    # Retrieve logs
    logs = test_logger.get_logs(limit=10)
    
    assert len(logs) == 3
    # Most recent first
    assert logs[0]["query_summary"] == "Query 2"


def test_get_logs_status_filter(test_logger, temp_log_dir):
    """Test retrieving logs with status filter"""
    # Log different statuses
    test_logger.log_operation(
        event_type="search_knowledge",
        role="hr",
        status="success"
    )
    
    test_logger.log_access_denied(
        event_type="search_knowledge",
        role="hr",
        reason="invalid_role"
    )
    
    test_logger.log_error(
        event_type="search_knowledge",
        role="hr",
        error_message="Error"
    )
    
    # Retrieve only success logs
    success_logs = test_logger.get_logs(status_filter="success")
    assert all(log["status"] == "success" for log in success_logs)
    
    # Retrieve only access_denied logs
    denied_logs = test_logger.get_logs(status_filter="access_denied")
    assert all(log["status"] == "access_denied" for log in denied_logs)


def test_get_logs_role_filter(test_logger, temp_log_dir):
    """Test retrieving logs with role filter"""
    # Log with different roles
    test_logger.log_operation(
        event_type="search_knowledge",
        role="hr",
        status="success"
    )
    
    test_logger.log_operation(
        event_type="search_knowledge",
        role="finance",
        status="success"
    )
    
    # Retrieve only HR logs
    hr_logs = test_logger.get_logs(role_filter="hr")
    assert all(log["role"] == "hr" for log in hr_logs)


def test_get_logs_limit(test_logger, temp_log_dir):
    """Test that log retrieval respects limit"""
    # Log many operations
    for i in range(20):
        test_logger.log_operation(
            event_type="search_knowledge",
            role="hr",
            query_summary=f"Query {i}",
            status="success"
        )
    
    # Retrieve with limit
    logs = test_logger.get_logs(limit=5)
    
    # Should return only 5 or less (most recent)
    assert len(logs) <= 5
    # Most recent should be "Query 19"
    if len(logs) > 0:
        assert logs[-1]["query_summary"] == "Query 19"


# ============================================================================
# Test: Singleton Pattern
# ============================================================================

def test_audit_logger_singleton():
    """Test that AuditLogger maintains singleton pattern"""
    logger1 = get_audit_logger()
    logger2 = get_audit_logger()
    
    # Should be the same instance
    assert logger1 is logger2


# ============================================================================
# Test: Timestamp Format
# ============================================================================

def test_log_timestamp_format(test_logger, temp_log_dir):
    """Test that timestamps are in ISO 8601 format"""
    test_logger.log_operation(
        event_type="search_knowledge",
        role="hr",
        status="success"
    )
    
    log_path = Path(temp_log_dir) / "test_audit.log"
    
    with open(log_path, 'r') as f:
        log_line = f.readline().strip()
    
    log_entry = json.loads(log_line)
    
    # Timestamp should end with Z (UTC)
    assert log_entry["timestamp"].endswith("Z")
    # Should contain T (ISO 8601 format)
    assert "T" in log_entry["timestamp"]


# ============================================================================
# Test: Multiple Roles Logging
# ============================================================================

def test_log_operations_multiple_roles(test_logger, temp_log_dir):
    """Test logging operations from multiple roles"""
    # Log from HR
    test_logger.log_operation(
        event_type="search_knowledge",
        role="hr",
        query_summary="HR query",
        status="success"
    )
    
    # Log from Finance
    test_logger.log_operation(
        event_type="search_knowledge",
        role="finance",
        query_summary="Finance query",
        status="success"
    )
    
    # Log from both
    logs = test_logger.get_logs(limit=10)
    
    roles = [log["role"] for log in logs]
    assert "hr" in roles
    assert "finance" in roles
