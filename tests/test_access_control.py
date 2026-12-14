"""
Unit tests for RBAC (Role-Based Access Control) layer
Verifies role isolation, policy enforcement, and access control logic
"""

import pytest
import logging
from datetime import datetime, timedelta
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from src.services.access_control import (
    AccessControlService,
    AccessDecision,
    AccessPolicyManager,
    AuditLogger,
    policy_manager,
    audit_logger
)
from src.db.access_policy import AccessPolicyDB, APIKeyDB
from src.config.settings import settings

logger = logging.getLogger(__name__)


class TestAccessControlService:
    """Test core access control logic"""
    
    def test_get_role_from_api_key_hr(self):
        """Test extracting HR role from HR API key"""
        role = AccessControlService.get_role_from_api_key(settings.HR_API_KEY)
        assert role == "hr"
    
    def test_get_role_from_api_key_finance(self):
        """Test extracting Finance role from Finance API key"""
        role = AccessControlService.get_role_from_api_key(settings.FINANCE_API_KEY)
        assert role == "finance"
    
    def test_get_role_from_api_key_invalid(self):
        """Test that invalid API key returns None"""
        role = AccessControlService.get_role_from_api_key("invalid_key_12345")
        assert role is None
    
    def test_get_role_from_api_key_empty(self):
        """Test that empty API key returns None"""
        role = AccessControlService.get_role_from_api_key("")
        assert role is None
    
    def test_get_allowed_document_prefix_hr(self):
        """Test getting allowed document prefix for HR role"""
        prefix = AccessControlService.get_allowed_document_prefix("hr")
        assert prefix == "hr_"
    
    def test_get_allowed_document_prefix_finance(self):
        """Test getting allowed document prefix for Finance role"""
        prefix = AccessControlService.get_allowed_document_prefix("finance")
        assert prefix == "finance_"
    
    def test_get_allowed_document_prefix_unknown_role(self):
        """Test that unknown role returns None"""
        prefix = AccessControlService.get_allowed_document_prefix("unknown_role")
        assert prefix is None
    
    def test_hr_can_access_hr_documents(self):
        """Test that HR role can access hr_* documents"""
        decision = AccessControlService.can_access_document("hr", "hr_")
        assert decision == AccessDecision.ALLOWED
    
    def test_hr_cannot_access_finance_documents(self):
        """Test that HR role cannot access finance_* documents"""
        decision = AccessControlService.can_access_document("hr", "finance_")
        assert decision == AccessDecision.DENIED
    
    def test_finance_can_access_finance_documents(self):
        """Test that Finance role can access finance_* documents"""
        decision = AccessControlService.can_access_document("finance", "finance_")
        assert decision == AccessDecision.ALLOWED
    
    def test_finance_cannot_access_hr_documents(self):
        """Test that Finance role cannot access hr_* documents"""
        decision = AccessControlService.can_access_document("finance", "hr_")
        assert decision == AccessDecision.DENIED
    
    def test_invalid_role_cannot_access_any_documents(self):
        """Test that invalid role cannot access any documents"""
        decision = AccessControlService.can_access_document("invalid_role", "hr_")
        assert decision == AccessDecision.DENIED
        
        decision = AccessControlService.can_access_document("invalid_role", "finance_")
        assert decision == AccessDecision.DENIED
    
    def test_check_document_access_allowed(self):
        """Test checking document access when allowed"""
        decision, was_found = AccessControlService.check_document_access(
            role="hr",
            document_id="hr_policy_001",
            document_prefix="hr_"
        )
        assert decision == AccessDecision.ALLOWED
        assert was_found is True
    
    def test_check_document_access_denied(self):
        """Test checking document access when denied"""
        decision, was_found = AccessControlService.check_document_access(
            role="hr",
            document_id="finance_policy_001",
            document_prefix="finance_"
        )
        assert decision == AccessDecision.DENIED
        assert was_found is True
    
    def test_check_document_access_unknown_role(self):
        """Test checking document access with unknown role"""
        decision, was_found = AccessControlService.check_document_access(
            role="unknown",
            document_id="hr_policy_001",
            document_prefix="hr_"
        )
        assert decision == AccessDecision.DENIED
        assert was_found is False
    
    def test_filter_documents_by_role_hr(self):
        """Test filtering documents for HR role"""
        documents = [
            {"document_prefix": "hr_", "id": "hr_1", "name": "HR Policy"},
            {"document_prefix": "hr_", "id": "hr_2", "name": "HR Benefits"},
            {"document_prefix": "finance_", "id": "fin_1", "name": "Finance Policy"},
        ]
        
        filtered = AccessControlService.filter_documents_by_role("hr", documents)
        
        assert len(filtered) == 2
        assert all(doc["document_prefix"] == "hr_" for doc in filtered)
    
    def test_filter_documents_by_role_finance(self):
        """Test filtering documents for Finance role"""
        documents = [
            {"document_prefix": "hr_", "id": "hr_1", "name": "HR Policy"},
            {"document_prefix": "finance_", "id": "fin_1", "name": "Finance Policy"},
            {"document_prefix": "finance_", "id": "fin_2", "name": "Finance Expense"},
        ]
        
        filtered = AccessControlService.filter_documents_by_role("finance", documents)
        
        assert len(filtered) == 2
        assert all(doc["document_prefix"] == "finance_" for doc in filtered)
    
    def test_filter_documents_by_role_unknown(self):
        """Test filtering documents for unknown role returns empty list"""
        documents = [
            {"document_prefix": "hr_", "id": "hr_1", "name": "HR Policy"},
            {"document_prefix": "finance_", "id": "fin_1", "name": "Finance Policy"},
        ]
        
        filtered = AccessControlService.filter_documents_by_role("unknown", documents)
        
        assert len(filtered) == 0
    
    def test_get_generic_not_found_response(self):
        """Test that generic not found response has correct structure"""
        response = AccessControlService.get_generic_not_found_response()
        
        assert response["error"] == "Not found"
        assert response["status"] == 404
        assert "message" in response
        
        # Verify response is identical regardless of access reason
        response2 = AccessControlService.get_generic_not_found_response()
        assert response == response2


class TestAccessPolicyManager:
    """Test policy management"""
    
    def test_policy_manager_loads_policies(self):
        """Test that policy manager loads policies on initialization"""
        manager = AccessPolicyManager()
        
        policies = manager.get_all_policies()
        assert "hr" in policies
        assert "finance" in policies
    
    def test_policy_manager_get_hr_policy(self):
        """Test getting HR policy"""
        policy = policy_manager.get_policy("hr")
        
        assert policy is not None
        assert policy["role"] == "hr"
        assert "hr_" in policy["allowed_prefixes"]
        assert settings.HR_API_KEY in policy["api_keys"]
    
    def test_policy_manager_get_finance_policy(self):
        """Test getting Finance policy"""
        policy = policy_manager.get_policy("finance")
        
        assert policy is not None
        assert policy["role"] == "finance"
        assert "finance_" in policy["allowed_prefixes"]
        assert settings.FINANCE_API_KEY in policy["api_keys"]
    
    def test_policy_manager_get_unknown_policy(self):
        """Test getting policy for unknown role returns None"""
        policy = policy_manager.get_policy("unknown")
        assert policy is None
    
    def test_policy_manager_validate_policy_hr(self):
        """Test validating HR policy"""
        is_valid = policy_manager.validate_policy("hr")
        assert is_valid is True
    
    def test_policy_manager_validate_policy_finance(self):
        """Test validating Finance policy"""
        is_valid = policy_manager.validate_policy("finance")
        assert is_valid is True
    
    def test_policy_manager_validate_policy_unknown(self):
        """Test validating unknown policy returns False"""
        is_valid = policy_manager.validate_policy("unknown")
        assert is_valid is False


class TestAuditLogger:
    """Test audit logging functionality"""
    
    def test_audit_logger_log_access_allowed(self):
        """Test logging allowed access"""
        logger_instance = AuditLogger()
        
        entry = logger_instance.log_access_attempt(
            role="hr",
            document_id="hr_policy_001",
            decision=AccessDecision.ALLOWED,
            operation="read"
        )
        
        assert entry["role"] == "hr"
        assert entry["document_id"] == "hr_policy_001"
        assert entry["decision"] == "allowed"
        assert entry["operation"] == "read"
        assert "timestamp" in entry
    
    def test_audit_logger_log_access_denied(self):
        """Test logging denied access"""
        logger_instance = AuditLogger()
        
        entry = logger_instance.log_access_attempt(
            role="hr",
            document_id="finance_policy_001",
            decision=AccessDecision.DENIED,
            operation="read"
        )
        
        assert entry["role"] == "hr"
        assert entry["document_id"] == "finance_policy_001"
        assert entry["decision"] == "denied"
        assert entry["operation"] == "read"
    
    def test_audit_logger_log_retrieval_attempt(self):
        """Test logging retrieval operation"""
        logger_instance = AuditLogger()
        
        entry = logger_instance.log_retrieval_attempt(
            role="hr",
            query="What is the HR policy?",
            documents_retrieved=50,
            documents_allowed=20,
            documents_denied=30,
            latency_ms=250.5
        )
        
        assert entry["role"] == "hr"
        assert entry["operation"] == "retrieval"
        assert entry["total_retrieved"] == 50
        assert entry["allowed_to_role"] == 20
        assert entry["denied_by_role"] == 30
        assert entry["latency_ms"] == 250.5
    
    def test_audit_logger_log_access_denied_no_documents(self):
        """Test logging when no documents available to role"""
        logger_instance = AuditLogger()
        
        entry = logger_instance.log_access_denied_no_documents(
            role="hr",
            query="What is the finance policy?"
        )
        
        assert entry["operation"] == "retrieval"
        assert entry["role"] == "hr"
        assert entry["result"] == "no_documents_allowed"


class TestRoleIsolation:
    """Integration tests for role isolation"""
    
    def test_hr_role_isolation(self):
        """Test that HR role is completely isolated from Finance documents"""
        # HR can access HR documents
        hr_access = AccessControlService.can_access_document("hr", "hr_")
        assert hr_access == AccessDecision.ALLOWED
        
        # HR cannot access Finance documents
        finance_access = AccessControlService.can_access_document("hr", "finance_")
        assert finance_access == AccessDecision.DENIED
    
    def test_finance_role_isolation(self):
        """Test that Finance role is completely isolated from HR documents"""
        # Finance can access Finance documents
        finance_access = AccessControlService.can_access_document("finance", "finance_")
        assert finance_access == AccessDecision.ALLOWED
        
        # Finance cannot access HR documents
        hr_access = AccessControlService.can_access_document("finance", "hr_")
        assert hr_access == AccessDecision.DENIED
    
    def test_cross_role_access_completely_denied(self):
        """Test that cross-role access is completely denied"""
        test_cases = [
            ("hr", "finance_", AccessDecision.DENIED),
            ("finance", "hr_", AccessDecision.DENIED),
            ("hr", "hr_", AccessDecision.ALLOWED),
            ("finance", "finance_", AccessDecision.ALLOWED),
        ]
        
        for role, prefix, expected_decision in test_cases:
            decision = AccessControlService.can_access_document(role, prefix)
            assert decision == expected_decision, \
                f"Role {role} accessing {prefix} should be {expected_decision}"
    
    def test_multiple_users_same_role_access_same_documents(self):
        """Test that multiple users with same role can access same documents"""
        # Simulate multiple HR users
        hr_access_1 = AccessControlService.can_access_document("hr", "hr_")
        hr_access_2 = AccessControlService.can_access_document("hr", "hr_")
        
        assert hr_access_1 == AccessDecision.ALLOWED
        assert hr_access_2 == AccessDecision.ALLOWED
        
        # Both get the same access level
        assert hr_access_1 == hr_access_2


class TestAccessDecisionIndistinguishability:
    """Test that denied and not found responses are indistinguishable"""
    
    def test_generic_not_found_response_identical(self):
        """Test that generic not found response is identical each time"""
        response1 = AccessControlService.get_generic_not_found_response()
        response2 = AccessControlService.get_generic_not_found_response()
        
        assert response1 == response2
    
    def test_generic_not_found_response_structure(self):
        """Test that generic not found response has expected structure"""
        response = AccessControlService.get_generic_not_found_response()
        
        # Should have these fields
        assert "error" in response
        assert "message" in response
        assert "status" in response
        
        # Status should be 404
        assert response["status"] == 404
        
        # Should not reveal internal decision
        assert "denied" not in str(response).lower()
        assert "restricted" not in str(response).lower()


class TestEdgeCases:
    """Test edge cases and error conditions"""
    
    def test_empty_role_cannot_access_documents(self):
        """Test that empty role cannot access any documents"""
        decision = AccessControlService.can_access_document("", "hr_")
        assert decision == AccessDecision.DENIED
    
    def test_none_role_cannot_access_documents(self):
        """Test that None role cannot access documents"""
        decision = AccessControlService.can_access_document(None, "hr_")
        assert decision == AccessDecision.DENIED
    
    def test_empty_document_prefix(self):
        """Test access check with empty document prefix"""
        decision = AccessControlService.can_access_document("hr", "")
        assert decision == AccessDecision.DENIED
    
    def test_case_sensitivity(self):
        """Test that role and prefix checks are case-sensitive"""
        # "HR" (uppercase) should not match "hr" (lowercase)
        decision = AccessControlService.can_access_document("HR", "hr_")
        assert decision == AccessDecision.DENIED
        
        # "HR_" (uppercase) should not match "hr_" (lowercase)
        decision = AccessControlService.can_access_document("hr", "HR_")
        assert decision == AccessDecision.DENIED
    
    def test_invalid_api_key_variations(self):
        """Test various invalid API key formats"""
        invalid_keys = [
            "",
            "hr_key",  # Partial key
            "FINANCE_KEY_12345",  # Wrong case
            "hr_key_12345_extra",  # Extra content
            None
        ]
        
        for key in invalid_keys:
            if key is not None:  # Skip None for now
                role = AccessControlService.get_role_from_api_key(key)
                assert role is None, f"Invalid key '{key}' should not map to a role"


class TestPolicyEnforcement:
    """Test that policies are properly enforced"""
    
    def test_policy_enforcement_at_access_check(self):
        """Test that policies are enforced during access checks"""
        # HR policy should enforce hr_ prefix
        policy = policy_manager.get_policy("hr")
        assert "hr_" in policy["allowed_prefixes"]
        
        # Verify enforcement
        decision = AccessControlService.can_access_document("hr", "hr_")
        assert decision == AccessDecision.ALLOWED
        
        decision = AccessControlService.can_access_document("hr", "finance_")
        assert decision == AccessDecision.DENIED
    
    def test_all_policies_have_required_fields(self):
        """Test that all policies have required fields"""
        for role, policy in policy_manager.get_all_policies().items():
            assert "role" in policy
            assert "allowed_prefixes" in policy
            assert isinstance(policy["allowed_prefixes"], list)
            assert len(policy["allowed_prefixes"]) > 0
            
            # Validate each policy
            assert policy_manager.validate_policy(role)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
