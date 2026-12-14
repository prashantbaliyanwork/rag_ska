"""
Manual test script for RBAC implementation
Can be run directly: python tests/test_rbac_manual.py
"""

import sys
sys.path.insert(0, '/Users/prashant/Documents/ska/rag_ska')

from src.services.access_control import (
    AccessControlService,
    AccessDecision,
    AccessPolicyManager,
    policy_manager,
    audit_logger
)
from src.config.settings import settings


def test_role_extraction():
    """Test role extraction from API keys"""
    print("\n=== Testing Role Extraction ===")
    
    # Test HR API key
    role = AccessControlService.get_role_from_api_key(settings.HR_API_KEY)
    assert role == "hr", f"Expected 'hr', got '{role}'"
    print(f"✓ HR API key extracts to role: {role}")
    
    # Test Finance API key
    role = AccessControlService.get_role_from_api_key(settings.FINANCE_API_KEY)
    assert role == "finance", f"Expected 'finance', got '{role}'"
    print(f"✓ Finance API key extracts to role: {role}")
    
    # Test invalid API key
    role = AccessControlService.get_role_from_api_key("invalid_key_12345")
    assert role is None, f"Expected None, got '{role}'"
    print(f"✓ Invalid API key returns None")


def test_document_prefix_mapping():
    """Test document prefix mapping for roles"""
    print("\n=== Testing Document Prefix Mapping ===")
    
    prefix = AccessControlService.get_allowed_document_prefix("hr")
    assert prefix == "hr_", f"Expected 'hr_', got '{prefix}'"
    print(f"✓ HR role prefix: {prefix}")
    
    prefix = AccessControlService.get_allowed_document_prefix("finance")
    assert prefix == "finance_", f"Expected 'finance_', got '{prefix}'"
    print(f"✓ Finance role prefix: {prefix}")
    
    prefix = AccessControlService.get_allowed_document_prefix("unknown")
    assert prefix is None, f"Expected None, got '{prefix}'"
    print(f"✓ Unknown role returns None")


def test_access_decisions():
    """Test access control decisions"""
    print("\n=== Testing Access Control Decisions ===")
    
    # HR accessing HR documents
    decision = AccessControlService.can_access_document("hr", "hr_")
    assert decision == AccessDecision.ALLOWED, f"Expected ALLOWED, got {decision}"
    print(f"✓ HR can access hr_* documents: {decision}")
    
    # HR trying to access Finance documents
    decision = AccessControlService.can_access_document("hr", "finance_")
    assert decision == AccessDecision.DENIED, f"Expected DENIED, got {decision}"
    print(f"✓ HR cannot access finance_* documents: {decision}")
    
    # Finance accessing Finance documents
    decision = AccessControlService.can_access_document("finance", "finance_")
    assert decision == AccessDecision.ALLOWED, f"Expected ALLOWED, got {decision}"
    print(f"✓ Finance can access finance_* documents: {decision}")
    
    # Finance trying to access HR documents
    decision = AccessControlService.can_access_document("finance", "hr_")
    assert decision == AccessDecision.DENIED, f"Expected DENIED, got {decision}"
    print(f"✓ Finance cannot access hr_* documents: {decision}")


def test_role_isolation():
    """Test that roles are properly isolated"""
    print("\n=== Testing Role Isolation ===")
    
    # HR should only access HR docs
    test_cases = [
        ("hr", "hr_", AccessDecision.ALLOWED),
        ("hr", "finance_", AccessDecision.DENIED),
        ("finance", "finance_", AccessDecision.ALLOWED),
        ("finance", "hr_", AccessDecision.DENIED),
    ]
    
    for role, prefix, expected in test_cases:
        decision = AccessControlService.can_access_document(role, prefix)
        assert decision == expected, f"Role {role} with prefix {prefix}: expected {expected}, got {decision}"
        status = "✓" if decision == AccessDecision.ALLOWED else "✓"
        print(f"{status} Role '{role}' + prefix '{prefix}' = {decision.value}")


def test_document_filtering():
    """Test filtering documents by role"""
    print("\n=== Testing Document Filtering ===")
    
    documents = [
        {"document_prefix": "hr_", "id": "hr_1", "name": "HR Policy"},
        {"document_prefix": "hr_", "id": "hr_2", "name": "HR Benefits"},
        {"document_prefix": "finance_", "id": "fin_1", "name": "Finance Policy"},
        {"document_prefix": "finance_", "id": "fin_2", "name": "Finance Expense"},
    ]
    
    # Filter for HR
    hr_docs = AccessControlService.filter_documents_by_role("hr", documents)
    assert len(hr_docs) == 2, f"Expected 2 HR docs, got {len(hr_docs)}"
    assert all(doc["document_prefix"] == "hr_" for doc in hr_docs)
    print(f"✓ HR role filtered to {len(hr_docs)} documents")
    
    # Filter for Finance
    fin_docs = AccessControlService.filter_documents_by_role("finance", documents)
    assert len(fin_docs) == 2, f"Expected 2 Finance docs, got {len(fin_docs)}"
    assert all(doc["document_prefix"] == "finance_" for doc in fin_docs)
    print(f"✓ Finance role filtered to {len(fin_docs)} documents")


def test_generic_not_found_response():
    """Test that generic not found response is indistinguishable"""
    print("\n=== Testing Generic Not Found Response ===")
    
    response1 = AccessControlService.get_generic_not_found_response()
    response2 = AccessControlService.get_generic_not_found_response()
    
    assert response1 == response2, "Responses should be identical"
    assert response1["status"] == 404, "Status should be 404"
    assert "error" in response1, "Response should have error field"
    assert "message" in response1, "Response should have message field"
    
    print(f"✓ Generic response is consistent: {response1['error']}")
    print(f"  Status: {response1['status']}")


def test_policy_manager():
    """Test policy manager functionality"""
    print("\n=== Testing Policy Manager ===")
    
    policies = policy_manager.get_all_policies()
    assert "hr" in policies, "Should have HR policy"
    assert "finance" in policies, "Should have Finance policy"
    print(f"✓ Loaded {len(policies)} policies")
    
    # Validate HR policy
    is_valid = policy_manager.validate_policy("hr")
    assert is_valid, "HR policy should be valid"
    print(f"✓ HR policy is valid")
    
    # Validate Finance policy
    is_valid = policy_manager.validate_policy("finance")
    assert is_valid, "Finance policy should be valid"
    print(f"✓ Finance policy is valid")
    
    # Invalid role
    is_valid = policy_manager.validate_policy("unknown")
    assert not is_valid, "Unknown policy should be invalid"
    print(f"✓ Unknown policy is invalid")


def test_audit_logging():
    """Test audit logger functionality"""
    print("\n=== Testing Audit Logging ===")
    
    # Log allowed access
    entry = audit_logger.log_access_attempt(
        role="hr",
        document_id="hr_policy_001",
        decision=AccessDecision.ALLOWED,
        operation="read"
    )
    assert entry["decision"] == "allowed", "Entry should show allowed"
    print(f"✓ Logged allowed access for HR user")
    
    # Log denied access
    entry = audit_logger.log_access_attempt(
        role="hr",
        document_id="finance_policy_001",
        decision=AccessDecision.DENIED,
        operation="read"
    )
    assert entry["decision"] == "denied", "Entry should show denied"
    print(f"✓ Logged denied access attempt")
    
    # Log retrieval
    entry = audit_logger.log_retrieval_attempt(
        role="hr",
        query="What is the HR policy?",
        documents_retrieved=50,
        documents_allowed=20,
        documents_denied=30,
        latency_ms=250.5
    )
    assert entry["operation"] == "retrieval", "Entry should be retrieval operation"
    print(f"✓ Logged retrieval operation")


def test_edge_cases():
    """Test edge cases"""
    print("\n=== Testing Edge Cases ===")
    
    # Empty role
    decision = AccessControlService.can_access_document("", "hr_")
    assert decision == AccessDecision.DENIED
    print(f"✓ Empty role cannot access documents")
    
    # None role
    decision = AccessControlService.can_access_document(None, "hr_")
    assert decision == AccessDecision.DENIED
    print(f"✓ None role cannot access documents")
    
    # Empty prefix
    decision = AccessControlService.can_access_document("hr", "")
    assert decision == AccessDecision.DENIED
    print(f"✓ Empty prefix causes denial")
    
    # Case sensitivity
    decision = AccessControlService.can_access_document("HR", "hr_")
    assert decision == AccessDecision.DENIED
    print(f"✓ Role matching is case-sensitive")
    
    decision = AccessControlService.can_access_document("hr", "HR_")
    assert decision == AccessDecision.DENIED
    print(f"✓ Prefix matching is case-sensitive")


def run_all_tests():
    """Run all manual tests"""
    print("=" * 60)
    print("RBAC Implementation Manual Tests")
    print("=" * 60)
    
    try:
        test_role_extraction()
        test_document_prefix_mapping()
        test_access_decisions()
        test_role_isolation()
        test_document_filtering()
        test_generic_not_found_response()
        test_policy_manager()
        test_audit_logging()
        test_edge_cases()
        
        print("\n" + "=" * 60)
        print("✓ ALL TESTS PASSED")
        print("=" * 60)
        return True
        
    except AssertionError as e:
        print(f"\n✗ TEST FAILED: {e}")
        return False
    except Exception as e:
        print(f"\n✗ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
