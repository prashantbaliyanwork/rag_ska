"""
Role-Based Access Control (RBAC) Service
Handles policy management, access control filtering, and audit logging
"""

import logging
import json
from typing import Optional, Dict, List, Tuple
from datetime import datetime
from enum import Enum
from src.config.settings import settings

logger = logging.getLogger(__name__)


class AccessDecision(str, Enum):
    """Access control decision outcomes"""
    ALLOWED = "allowed"
    DENIED = "denied"
    NOT_FOUND = "not_found"  # Generic response for both missing and restricted


class AccessControlService:
    """
    Service for managing role-based access control
    Enforces document access policies based on roles
    """
    
    # Role-to-document prefix mapping (can be extended from database in future)
    ROLE_DOCUMENT_PREFIXES = {
        "hr": "hr_",
        "finance": "finance_"
    }
    
    @classmethod
    def get_role_from_api_key(cls, api_key: str) -> Optional[str]:
        """
        Extract role from API key
        
        Args:
            api_key: The API key to validate
            
        Returns:
            Role name (hr, finance) or None if invalid
        """
        return settings.get_role_from_api_key(api_key)
    
    @classmethod
    def get_allowed_document_prefix(cls, role: str) -> Optional[str]:
        """
        Get document prefix allowed for a given role
        
        Args:
            role: User role (hr, finance)
            
        Returns:
            Document prefix (e.g., "hr_", "finance_") or None if role unknown
        """
        if role not in cls.ROLE_DOCUMENT_PREFIXES:
            logger.warning(f"Unknown role: {role}")
            return None
        
        return cls.ROLE_DOCUMENT_PREFIXES[role]
    
    @classmethod
    def can_access_document(cls, role: str, document_prefix: str) -> AccessDecision:
        """
        Check if a role can access documents with the given prefix
        
        Args:
            role: User role (hr, finance)
            document_prefix: Document prefix (e.g., "hr_", "finance_")
            
        Returns:
            AccessDecision (ALLOWED or DENIED)
        """
        if not role:
            logger.warning("Cannot check access for empty role")
            return AccessDecision.DENIED
        
        allowed_prefix = cls.get_allowed_document_prefix(role)
        
        if not allowed_prefix:
            logger.warning(f"Cannot determine allowed prefix for role: {role}")
            return AccessDecision.DENIED
        
        if document_prefix == allowed_prefix:
            return AccessDecision.ALLOWED
        
        return AccessDecision.DENIED
    
    @classmethod
    def check_document_access(
        cls,
        role: str,
        document_id: str,
        document_prefix: str
    ) -> Tuple[AccessDecision, bool]:
        """
        Check if role can access a specific document
        Returns decision and whether document was found (for audit purposes)
        
        Args:
            role: User role
            document_id: Document identifier
            document_prefix: Document prefix from metadata
            
        Returns:
            Tuple of (AccessDecision, was_found)
            - AccessDecision: ALLOWED or DENIED
            - was_found: True if document exists, False if not found
        """
        allowed_prefix = cls.get_allowed_document_prefix(role)
        
        if not allowed_prefix:
            logger.warning(f"Cannot determine allowed prefix for role: {role}")
            return AccessDecision.DENIED, False
        
        # Check if prefix matches
        if document_prefix == allowed_prefix:
            return AccessDecision.ALLOWED, True
        
        # Prefix doesn't match - access denied
        # We return DENIED but indicate document was found (for audit log context)
        return AccessDecision.DENIED, True
    
    @classmethod
    def filter_documents_by_role(
        cls,
        role: str,
        documents: List[Dict]
    ) -> List[Dict]:
        """
        Filter list of documents to only include those accessible by role
        
        Args:
            role: User role
            documents: List of documents (each should have document_prefix)
            
        Returns:
            Filtered list of accessible documents
        """
        allowed_prefix = cls.get_allowed_document_prefix(role)
        
        if not allowed_prefix:
            logger.warning(f"Cannot determine allowed prefix for role: {role}")
            return []
        
        filtered = [
            doc for doc in documents
            if doc.get("document_prefix") == allowed_prefix
        ]
        
        logger.debug(f"Filtered {len(documents)} documents to {len(filtered)} for role {role}")
        
        return filtered
    
    @classmethod
    def get_generic_not_found_response(cls) -> Dict:
        """
        Return generic "not found" response
        This response is identical whether document doesn't exist or access is denied
        Prevents information leakage about existence of restricted documents
        
        Returns:
            Generic not found response dictionary
        """
        return {
            "error": "Not found",
            "message": "The requested document or section was not found.",
            "status": 404
        }


class AccessPolicyManager:
    """
    Manages access control policies
    Can load from configuration, environment, or database
    """
    
    def __init__(self):
        """Initialize policy manager"""
        self._policies = {}
        self._load_policies_from_settings()
    
    def _load_policies_from_settings(self):
        """Load policies from application settings"""
        # Build policy map from settings
        self._policies = {
            "hr": {
                "role": "hr",
                "allowed_prefixes": ["hr_"],
                "api_keys": [settings.HR_API_KEY],
                "description": "HR role - can only access hr_* documents"
            },
            "finance": {
                "role": "finance",
                "allowed_prefixes": ["finance_"],
                "api_keys": [settings.FINANCE_API_KEY],
                "description": "Finance role - can only access finance_* documents"
            }
        }
        
        logger.info(f"✓ Loaded access policies for {len(self._policies)} roles")
    
    def get_policy(self, role: str) -> Optional[Dict]:
        """
        Get access policy for a role
        
        Args:
            role: Role name
            
        Returns:
            Policy dictionary or None if role not found
        """
        return self._policies.get(role)
    
    def get_all_policies(self) -> Dict:
        """Get all access policies"""
        return self._policies.copy()
    
    def validate_policy(self, role: str) -> bool:
        """
        Validate that a role has a valid policy
        
        Args:
            role: Role name
            
        Returns:
            True if policy exists and is valid
        """
        policy = self.get_policy(role)
        
        if not policy:
            return False
        
        # Validate required fields
        required_fields = ["role", "allowed_prefixes"]
        for field in required_fields:
            if field not in policy:
                logger.warning(f"Policy for role {role} missing field: {field}")
                return False
        
        return True


class AuditLogger:
    """
    Audit logging for access control events
    Logs both allowed and denied access attempts
    """
    
    def __init__(self):
        """Initialize audit logger"""
        self.logger = logging.getLogger("audit")
    
    def log_access_attempt(
        self,
        role: str,
        document_id: str,
        decision: AccessDecision,
        operation: str = "read",
        details: Optional[Dict] = None
    ):
        """
        Log an access control decision
        
        Args:
            role: User role
            document_id: Document identifier being accessed
            decision: AccessDecision (ALLOWED or DENIED)
            operation: Type of operation (read, search, etc.)
            details: Optional additional context
        """
        timestamp = datetime.utcnow().isoformat()
        
        audit_entry = {
            "timestamp": timestamp,
            "role": role,
            "operation": operation,
            "document_id": document_id,
            "decision": decision.value,
        }
        
        if details:
            audit_entry["details"] = details
        
        # Log based on decision type
        if decision == AccessDecision.ALLOWED:
            self.logger.info(json.dumps(audit_entry))
        elif decision == AccessDecision.DENIED:
            self.logger.warning(json.dumps(audit_entry))
        
        return audit_entry
    
    def log_retrieval_attempt(
        self,
        role: str,
        query: str,
        documents_retrieved: int,
        documents_allowed: int,
        documents_denied: int,
        latency_ms: float
    ):
        """
        Log a retrieval operation with role-based filtering
        
        Args:
            role: User role
            query: Search query (summarized for audit)
            documents_retrieved: Total documents retrieved from database
            documents_allowed: Documents allowed for this role
            documents_denied: Documents filtered out due to role restriction
            latency_ms: Operation latency in milliseconds
        """
        timestamp = datetime.utcnow().isoformat()
        
        audit_entry = {
            "timestamp": timestamp,
            "operation": "retrieval",
            "role": role,
            "query_summary": query[:100] if query else "",  # Truncate for privacy
            "total_retrieved": documents_retrieved,
            "allowed_to_role": documents_allowed,
            "denied_by_role": documents_denied,
            "latency_ms": latency_ms
        }
        
        self.logger.info(json.dumps(audit_entry))
        
        return audit_entry
    
    def log_access_denied_no_documents(self, role: str, query: str):
        """
        Log when user queries but gets no documents due to access restrictions
        
        Args:
            role: User role
            query: Search query
        """
        timestamp = datetime.utcnow().isoformat()
        
        audit_entry = {
            "timestamp": timestamp,
            "operation": "retrieval",
            "role": role,
            "query_summary": query[:100] if query else "",
            "result": "no_documents_allowed",
            "reason": "No documents match user's role"
        }
        
        self.logger.warning(json.dumps(audit_entry))
        
        return audit_entry


# Global instances
policy_manager = AccessPolicyManager()
audit_logger = AuditLogger()
