"""
RBAC Security Tests
Comprehensive tests for role-based access control security enforcement
Verifies document isolation, API key to role mapping, and access denial patterns
"""

import pytest
import logging
from sqlalchemy.orm import Session
from uuid import uuid4

from src.services.access_control import (
    AccessControlService,
    AccessDecision,
)
from src.config.settings import settings

logger = logging.getLogger(__name__)


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def hr_key():
    """HR API key for testing"""
    return settings.HR_API_KEY


@pytest.fixture
def finance_key():
    """Finance API key for testing"""
    return settings.FINANCE_API_KEY


@pytest.fixture
def invalid_key():
    """Invalid API key for testing"""
    return "invalid_key_xyz_12345"


# ============================================================================
# Test 1: API Key to Role Mapping - HR Key
# ============================================================================

def test_api_key_hr_maps_to_role(hr_key):
    """
    Test that HR API key correctly maps to HR role
    
    This is test 1 (partial) - API key validation
    """
    role = AccessControlService.get_role_from_api_key(hr_key)
    assert role == "hr", f"Expected 'hr' role from HR API key, got {role}"


# ============================================================================
# Test 2: API Key to Role Mapping - Finance Key
# ============================================================================

def test_api_key_finance_maps_to_role(finance_key):
    """
    Test that Finance API key correctly maps to Finance role
    
    This is test 2 (partial) - API key validation
    """
    role = AccessControlService.get_role_from_api_key(finance_key)
    assert role == "finance", f"Expected 'finance' role from Finance API key, got {role}"


# ============================================================================
# Test 3: API Key to Role Mapping - Invalid Key
# ============================================================================

def test_invalid_api_key_returns_none(invalid_key):
    """
    Test that invalid API key returns None
    
    This is test 3 (partial) - Invalid key handling
    """
    role = AccessControlService.get_role_from_api_key(invalid_key)
    assert role is None, f"Expected None for invalid API key, got {role}"


# ============================================================================
# Test 4: API Key to Role Mapping - Empty Key
# ============================================================================

def test_empty_api_key_returns_none():
    """
    Test that empty API key returns None
    
    This is test 4 (partial) - Empty key handling
    """
    role = AccessControlService.get_role_from_api_key("")
    assert role is None, f"Expected None for empty API key, got {role}"


# ============================================================================
# Test 5: Document Chunks Tagged with Role Prefix - HR
# ============================================================================

def test_document_chunks_tagged_with_hr_prefix():
    """
    Test that HR documents are tagged with "hr_" prefix
    
    This verifies the core RBAC enforcement mechanism
    """
    # HR role should allow "hr_" prefixed documents
    hr_prefix = AccessControlService.get_allowed_document_prefix("hr")
    assert hr_prefix == "hr_", f"Expected 'hr_' prefix for hr role, got {hr_prefix}"


# ============================================================================
# Test 6: Document Chunks Tagged with Role Prefix - Finance
# ============================================================================

def test_document_chunks_tagged_with_finance_prefix():
    """
    Test that Finance documents are tagged with "finance_" prefix
    
    This verifies the core RBAC enforcement mechanism
    """
    # Finance role should allow "finance_" prefixed documents
    finance_prefix = AccessControlService.get_allowed_document_prefix("finance")
    assert finance_prefix == "finance_", \
        f"Expected 'finance_' prefix for finance role, got {finance_prefix}"


# ============================================================================
# Test 7: Document Filtering by Role - HR Can Only See HR Docs
# ============================================================================

def test_document_filtering_hr_role():
    """
    Test that documents are properly filtered for HR role
    
    This verifies that HR users only see HR documents
    """
    # Create test documents with different prefixes
    test_docs = [
        {"document_prefix": "hr_", "document_id": "hr_policy_001"},
        {"document_prefix": "hr_", "document_id": "hr_benefits_001"},
        {"document_prefix": "finance_", "document_id": "finance_policy_001"},
        {"document_prefix": "finance_", "document_id": "finance_expenses_001"},
    ]
    
    # Filter for HR role
    hr_filtered = AccessControlService.filter_documents_by_role("hr", test_docs)
    assert len(hr_filtered) == 2, f"Expected 2 HR documents, got {len(hr_filtered)}"
    assert all(doc["document_prefix"] == "hr_" for doc in hr_filtered), \
        "HR filtered documents should all have hr_ prefix"


# ============================================================================
# Test 8: Document Filtering by Role - Finance Can Only See Finance Docs
# ============================================================================

def test_document_filtering_finance_role():
    """
    Test that documents are properly filtered for Finance role
    
    This verifies that Finance users only see Finance documents
    """
    # Create test documents with different prefixes
    test_docs = [
        {"document_prefix": "hr_", "document_id": "hr_policy_001"},
        {"document_prefix": "hr_", "document_id": "hr_benefits_001"},
        {"document_prefix": "finance_", "document_id": "finance_policy_001"},
        {"document_prefix": "finance_", "document_id": "finance_expenses_001"},
    ]
    
    # Filter for Finance role
    finance_filtered = AccessControlService.filter_documents_by_role("finance", test_docs)
    assert len(finance_filtered) == 2, f"Expected 2 Finance documents, got {len(finance_filtered)}"
    assert all(doc["document_prefix"] == "finance_" for doc in finance_filtered), \
        "Finance filtered documents should all have finance_ prefix"


# ============================================================================
# Test 9: Document Filtering by Role - Unknown Role Gets No Docs
# ============================================================================

def test_document_filtering_unknown_role():
    """
    Test that unknown roles get no documents
    
    This verifies access denial for unknown roles
    """
    # Create test documents
    test_docs = [
        {"document_prefix": "hr_", "document_id": "hr_policy_001"},
        {"document_prefix": "finance_", "document_id": "finance_policy_001"},
    ]
    
    # Unknown role should get no documents
    unknown_filtered = AccessControlService.filter_documents_by_role("unknown", test_docs)
    assert len(unknown_filtered) == 0, \
        f"Expected 0 documents for unknown role, got {len(unknown_filtered)}"


# ============================================================================
# Test 10: Access Control Decision - HR Can Access HR Documents
# ============================================================================

def test_access_control_hr_to_hr_allowed():
    """
    Test that HR role can access HR documents
    
    This verifies ALLOWED decision for matching role and prefix
    """
    decision = AccessControlService.can_access_document("hr", "hr_")
    assert decision == AccessDecision.ALLOWED, \
        f"HR should access hr_ documents, got {decision}"


# ============================================================================
# Test 11: Access Control Decision - HR Cannot Access Finance Documents
# ============================================================================

def test_access_control_hr_to_finance_denied():
    """
    Test that HR role cannot access Finance documents
    
    This verifies DENIED decision for mismatched role and prefix
    """
    decision = AccessControlService.can_access_document("hr", "finance_")
    assert decision == AccessDecision.DENIED, \
        f"HR should not access finance_ documents, got {decision}"


# ============================================================================
# Test 12: Access Control Decision - Finance Can Access Finance Documents
# ============================================================================

def test_access_control_finance_to_finance_allowed():
    """
    Test that Finance role can access Finance documents
    
    This verifies ALLOWED decision for matching role and prefix
    """
    decision = AccessControlService.can_access_document("finance", "finance_")
    assert decision == AccessDecision.ALLOWED, \
        f"Finance should access finance_ documents, got {decision}"


# ============================================================================
# Test 13: Access Control Decision - Finance Cannot Access HR Documents
# ============================================================================

def test_access_control_finance_to_hr_denied():
    """
    Test that Finance role cannot access HR documents
    
    This verifies DENIED decision for mismatched role and prefix
    """
    decision = AccessControlService.can_access_document("finance", "hr_")
    assert decision == AccessDecision.DENIED, \
        f"Finance should not access hr_ documents, got {decision}"


# ============================================================================
# Test 14: Access Control Decision - Unknown Role Denied Everywhere
# ============================================================================

def test_access_control_unknown_role_denied():
    """
    Test that unknown role cannot access any documents
    
    This verifies that invalid roles are denied all access
    """
    # Unknown role cannot access HR documents
    decision = AccessControlService.can_access_document("unknown_role", "hr_")
    assert decision == AccessDecision.DENIED, \
        f"Unknown role should not access hr_ documents, got {decision}"
    
    # Unknown role cannot access Finance documents
    decision = AccessControlService.can_access_document("unknown_role", "finance_")
    assert decision == AccessDecision.DENIED, \
        f"Unknown role should not access finance_ documents, got {decision}"


# ============================================================================
# Test 15: Document Access Check Returns Decision and Found Status
# ============================================================================

def test_document_access_check_allowed():
    """
    Test that check_document_access returns (ALLOWED, True) for accessible doc
    
    This is used for audit logging and tracking what was actually checked
    """
    decision, found = AccessControlService.check_document_access(
        role="hr",
        document_id="hr_policy_001",
        document_prefix="hr_"
    )
    assert decision == AccessDecision.ALLOWED
    assert found is True


# ============================================================================
# Test 16: Document Access Check Returns Decision and Found Status - Denied
# ============================================================================

def test_document_access_check_denied():
    """
    Test that check_document_access returns (DENIED, True) for restricted doc
    
    The document exists but access is denied
    """
    decision, found = AccessControlService.check_document_access(
        role="hr",
        document_id="finance_policy_001",
        document_prefix="finance_"
    )
    assert decision == AccessDecision.DENIED
    assert found is True  # Document exists but access denied


# ============================================================================
# Test 17: Document Access Check Returns Decision for Unknown Role
# ============================================================================

def test_document_access_check_unknown_role():
    """
    Test that check_document_access rejects unknown roles
    """
    decision, found = AccessControlService.check_document_access(
        role="invalid_role",
        document_id="hr_policy_001",
        document_prefix="hr_"
    )
    assert decision == AccessDecision.DENIED
    assert found is False


# ============================================================================
# Test 18: Generic Not Found Response Prevents Information Leakage
# ============================================================================

def test_generic_not_found_response():
    """
    Test that generic not found response doesn't leak information
    
    This prevents attackers from determining what documents exist
    """
    response = AccessControlService.get_generic_not_found_response()
    
    # Verify response structure
    assert "error" in response or "message" in response or "status" in response
    
    # Response should be generic
    response_str = str(response).lower()
    
    # Should NOT contain these terms that reveal access control
    should_not_contain = [
        "access denied",
        "forbidden",
        "unauthorized",
        "role",
        "restricted",
        "permission",
    ]
    
    for term in should_not_contain:
        assert term not in response_str, \
            f"Generic response should not contain '{term}': {response}"
    
    # Should indicate not found or be generic
    assert "not found" in response_str or "unknown" in response_str.lower() or \
           "unable" in response_str.lower(), \
        f"Generic response should indicate not found: {response}"


# ============================================================================
# Test 19: Allowed Document Prefix for Unknown Role Returns None
# ============================================================================

def test_allowed_document_prefix_unknown_role():
    """
    Test that unknown role returns None for allowed prefix
    
    This prevents information leakage about valid prefixes
    """
    prefix = AccessControlService.get_allowed_document_prefix("unknown_role")
    assert prefix is None, f"Expected None for unknown role, got {prefix}"


# ============================================================================
# Test 20: Cross-Role Isolation at RBAC Level
# ============================================================================

def test_rbac_cross_role_isolation():
    """
    Test that RBAC layer properly isolates HR and Finance roles
    
    This comprehensive test verifies the core security property
    """
    # HR can access HR, but not Finance
    assert AccessControlService.can_access_document("hr", "hr_") == AccessDecision.ALLOWED
    assert AccessControlService.can_access_document("hr", "finance_") == AccessDecision.DENIED
    
    # Finance can access Finance, but not HR
    assert AccessControlService.can_access_document("finance", "finance_") == AccessDecision.ALLOWED
    assert AccessControlService.can_access_document("finance", "hr_") == AccessDecision.DENIED
    
    # Neither can access the other's documents
    test_docs = [
        {"document_prefix": "hr_", "document_id": "hr_policy"},
        {"document_prefix": "finance_", "document_id": "finance_policy"},
    ]
    
    hr_docs = AccessControlService.filter_documents_by_role("hr", test_docs)
    finance_docs = AccessControlService.filter_documents_by_role("finance", test_docs)
    
    # HR gets only HR docs
    assert len(hr_docs) == 1
    assert hr_docs[0]["document_prefix"] == "hr_"
    
    # Finance gets only Finance docs
    assert len(finance_docs) == 1
    assert finance_docs[0]["document_prefix"] == "finance_"
    
    # They are disjoint sets
    assert hr_docs[0]["document_id"] != finance_docs[0]["document_id"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
