"""
Authentication and Authorization Service
Handles API key validation, role extraction, and access control
"""

import logging
import hashlib
import re
from typing import Optional
from fastapi import HTTPException, status, Header

from src.config.settings import settings
from src.services.access_control import AccessControlService, AccessDecision, audit_logger

logger = logging.getLogger(__name__)


async def verify_api_key(authorization: Optional[str] = Header(None)) -> str:
    """
    Verify API key from Authorization header
    Returns the role for valid keys
    
    Expected format: Authorization: Bearer <api_key>
    """
    if not authorization:
        logger.warning("API request without Authorization header")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Parse Bearer token
    try:
        scheme, credentials = authorization.split()
        if scheme.lower() != "bearer":
            raise ValueError("Invalid scheme")
    except ValueError:
        logger.warning(f"Invalid Authorization header format: {authorization[:20]}...")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Authorization header format",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Validate API key and get role using AccessControlService
    role = AccessControlService.get_role_from_api_key(credentials)
    
    if not role:
        logger.warning(f"Invalid API key attempted (prefix: {credentials[:10]}...)")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    logger.debug(f"Authenticated request with role: {role}")
    return role


def get_document_prefix_for_role(role: str) -> str:
    """Get document prefix for a given role"""
    prefix = AccessControlService.get_allowed_document_prefix(role)
    if not prefix:
        raise ValueError(f"Unknown role: {role}")
    return prefix


def validate_role_access(role: str, document_prefix: str) -> bool:
    """
    Check if role can access documents with given prefix
    
    Args:
        role: User role
        document_prefix: Document prefix to check
        
    Returns:
        True if access allowed, False otherwise
    """
    decision = AccessControlService.can_access_document(role, document_prefix)
    return decision == AccessDecision.ALLOWED


def check_document_access(
    role: str,
    document_id: str,
    document_prefix: str
) -> bool:
    """
    Check if role can access a specific document and log the attempt
    
    Args:
        role: User role
        document_id: Document identifier
        document_prefix: Document prefix from metadata
        
    Returns:
        True if access allowed, False if denied
    """
    decision, was_found = AccessControlService.check_document_access(
        role, document_id, document_prefix
    )
    
    # Log the access attempt
    audit_logger.log_access_attempt(
        role=role,
        document_id=document_id,
        decision=decision,
        operation="document_access",
        details={"document_prefix": document_prefix}
    )
    
    return decision == AccessDecision.ALLOWED


def get_generic_not_found_response():
    """
    Get generic "not found" response for both missing and restricted documents
    Prevents information leakage about existence of restricted documents
    
    Returns:
        Generic not found response
    """
    return AccessControlService.get_generic_not_found_response()


# Prompt injection patterns to detect and sanitize
INJECTION_PATTERNS = [
    r'ignore\s+instructions?',
    r'forget\s+(?:your\s+)?instructions?',
    r'new\s+(?:system\s+)?prompt',
    r'override\s+(?:your\s+)?(?:system\s+)?prompt',
    r'system\s+override',
    r'you\s+are\s+now',
    r'act\s+as\s+(?!.*assistant)',
    r'behave\s+as',
    r'become\s+(?!.*assistant)',
    r'pretend\s+(?:to\s+)?be',
]


def sanitize_input(text: str) -> str:
    """
    Sanitize user input to remove prompt injection patterns
    
    Args:
        text: User input text
        
    Returns:
        Sanitized text with injection patterns removed
    """
    for pattern in INJECTION_PATTERNS:
        # Replace matched patterns with empty string (case-insensitive)
        text = re.sub(pattern, '', text, flags=re.IGNORECASE)
    
    return text.strip()


def validate_system_prompt_integrity() -> bool:
    """
    Validate that system prompt hasn't been tampered with
    
    Returns:
        True if prompt is valid, False if tampering detected
        
    Raises:
        HTTPException if tampering is detected
    """
    if not settings.validate_system_prompt():
        logger.error("⚠️ SECURITY ALERT: System prompt tampering detected!")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Security incident detected",
        )
    
    return True
