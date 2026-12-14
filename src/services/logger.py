"""
Structured Logging Service
Provides audit logging with sanitization and JSON formatting
"""

import logging
import json
import hashlib
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List
from logging.handlers import RotatingFileHandler


class AuditLogger:
    """
    Structured audit logger for security and compliance
    
    Logs all operations with:
    - Timestamp (ISO 8601)
    - Team identifier (from API key)
    - Operation type
    - Query summary (never full content or PII)
    - Results count
    - Latency
    - Status (success, access_denied, error)
    
    Sanitizes logs to exclude:
    - Raw API keys (hashed only)
    - Full restricted document content
    - PII
    """
    
    def __init__(
        self,
        log_dir: str = "logs",
        log_file: str = "audit.log",
        max_bytes: int = 10485760,  # 10MB
        backup_count: int = 30,  # 30 days at daily rotation
        log_level: str = "INFO"
    ):
        """
        Initialize audit logger
        
        Args:
            log_dir: Directory for log files
            log_file: Name of log file
            max_bytes: Max size per log file before rotation
            backup_count: Number of backup files to keep
            log_level: Logging level (INFO, DEBUG, WARNING, ERROR)
        """
        self.log_dir = Path(log_dir)
        self.log_file = log_file
        self.logger = logging.getLogger("audit")
        self.logger.setLevel(getattr(logging, log_level))
        
        # Create log directory if it doesn't exist
        self.log_dir.mkdir(parents=True, exist_ok=True)
        
        # Remove existing handlers
        self.logger.handlers.clear()
        
        # Create rotating file handler
        log_path = self.log_dir / self.log_file
        handler = RotatingFileHandler(
            str(log_path),
            maxBytes=max_bytes,
            backupCount=backup_count
        )
        
        # Use JSON formatter
        formatter = logging.Formatter(
            '%(message)s'  # We'll format as JSON in the log method
        )
        handler.setFormatter(formatter)
        
        self.logger.addHandler(handler)
    
    @staticmethod
    def _hash_api_key(api_key: Optional[str]) -> Optional[str]:
        """Hash API key for logging (never log raw key)"""
        if not api_key:
            return None
        return hashlib.sha256(api_key.encode()).hexdigest()[:16]
    
    @staticmethod
    def _sanitize_query(query: str, max_length: int = 100) -> str:
        """Truncate query for logging (avoid logging full restricted content)"""
        if not query:
            return ""
        return query[:max_length] + ("..." if len(query) > max_length else "")
    
    @staticmethod
    def _sanitize_dict(data: Dict[str, Any]) -> Dict[str, Any]:
        """Remove sensitive fields from dictionaries"""
        if not isinstance(data, dict):
            return data
        
        sanitized = {}
        sensitive_keys = {
            "api_key", "password", "token", "secret", "content", 
            "document_content", "restricted_content", "pii"
        }
        
        for key, value in data.items():
            # Skip sensitive keys
            if any(sensitive in key.lower() for sensitive in sensitive_keys):
                continue
            
            # Recursively sanitize nested dicts
            if isinstance(value, dict):
                sanitized[key] = AuditLogger._sanitize_dict(value)
            elif isinstance(value, list):
                sanitized[key] = [
                    AuditLogger._sanitize_dict(v) if isinstance(v, dict) else v
                    for v in value
                ]
            else:
                sanitized[key] = value
        
        return sanitized
    
    def log_operation(
        self,
        event_type: str,
        role: Optional[str],
        query_summary: str = "",
        results_count: int = 0,
        latency_ms: int = 0,
        status: str = "success",
        api_key: Optional[str] = None,
        additional_data: Optional[Dict[str, Any]] = None,
    ):
        """
        Log an operation with structured JSON
        
        Args:
            event_type: Operation type (search_knowledge, get_document_section, list_sources, /chat, etc.)
            role: User role (from API key) - e.g., "hr" or "finance"
            query_summary: Query summary (truncated)
            results_count: Number of results returned
            latency_ms: Operation latency in milliseconds
            status: Operation status (success, access_denied, error, not_found)
            api_key: User's API key (will be hashed)
            additional_data: Additional metadata to log
        """
        try:
            log_entry = {
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "event_type": event_type,
                "role": role,
                "query_summary": self._sanitize_query(query_summary),
                "results_count": results_count,
                "latency_ms": latency_ms,
                "status": status,
                "api_key_hash": self._hash_api_key(api_key) if api_key else None,
            }
            
            # Add additional data (sanitized)
            if additional_data:
                sanitized_data = self._sanitize_dict(additional_data)
                log_entry.update(sanitized_data)
            
            # Write as JSON
            self.logger.info(json.dumps(log_entry))
        
        except Exception as e:
            # Fallback to error logging
            self.logger.error(f"Failed to log operation: {e}")
    
    def log_access_denied(
        self,
        event_type: str,
        role: Optional[str],
        query_summary: str = "",
        reason: str = "access_denied",
        api_key: Optional[str] = None,
    ):
        """
        Log access denied attempt (security event)
        
        Never reveal why access was denied (generic message)
        
        Args:
            event_type: Operation type
            role: User role (or unknown if key was invalid)
            query_summary: Query summary
            reason: Technical reason for denial (not logged to user, only in logs)
            api_key: API key (will be hashed)
        """
        self.log_operation(
            event_type=event_type,
            role=role or "unknown",
            query_summary=query_summary,
            results_count=0,
            status="access_denied",
            api_key=api_key,
            additional_data={
                "denial_reason": reason  # Technical reason, not shown to user
            }
        )
    
    def log_error(
        self,
        event_type: str,
        role: Optional[str],
        query_summary: str = "",
        error_message: str = "",
        api_key: Optional[str] = None,
    ):
        """
        Log operation error
        
        Args:
            event_type: Operation type
            role: User role
            query_summary: Query summary
            error_message: Error message (sanitized)
            api_key: API key (will be hashed)
        """
        # Sanitize error message to avoid leaking sensitive data
        sanitized_error = error_message[:200]  # Truncate long errors
        
        self.log_operation(
            event_type=event_type,
            role=role,
            query_summary=query_summary,
            status="error",
            api_key=api_key,
            additional_data={
                "error_message": sanitized_error
            }
        )
    
    def get_logs(
        self,
        limit: int = 100,
        status_filter: Optional[str] = None,
        role_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve logs from file
        
        Args:
            limit: Maximum number of logs to retrieve
            status_filter: Filter by status (success, access_denied, error)
            role_filter: Filter by role
            
        Returns:
            List of log entries (most recent first)
        """
        logs = []
        log_path = self.log_dir / self.log_file
        
        if not log_path.exists():
            return logs
        
        try:
            with open(log_path, 'r') as f:
                for line in f:
                    try:
                        entry = json.loads(line.strip())
                        
                        # Apply filters
                        if status_filter and entry.get("status") != status_filter:
                            continue
                        if role_filter and entry.get("role") != role_filter:
                            continue
                        
                        logs.append(entry)
                    except json.JSONDecodeError:
                        continue  # Skip malformed lines
            
            # Return most recent first (reverse order), limited
            return list(reversed(logs))[-limit:]
        
        except Exception as e:
            self.logger.error(f"Failed to retrieve logs: {e}")
            return []


# Singleton instance
_audit_logger = None


def get_audit_logger() -> AuditLogger:
    """Get or create the audit logger singleton"""
    global _audit_logger
    if _audit_logger is None:
        _audit_logger = AuditLogger(
            log_dir=os.getenv("LOG_DIR", "logs"),
            log_level=os.getenv("LOG_LEVEL", "INFO")
        )
    return _audit_logger
