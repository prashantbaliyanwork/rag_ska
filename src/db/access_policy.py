"""
Access Policy Database Layer
Handles persistent storage and retrieval of access policies and audit logs
"""

import logging
from datetime import datetime, timedelta
from typing import Optional, List, Dict
from sqlalchemy import text

logger = logging.getLogger(__name__)


class AccessPolicyDB:
    """
    Database operations for access policies and audit logging
    """
    
    @staticmethod
    def create_audit_log_table(engine):
        """Create audit logs table if it doesn't exist"""
        with engine.begin() as connection:
            query = text("""
                CREATE TABLE IF NOT EXISTS audit_logs (
                    id SERIAL PRIMARY KEY,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    role VARCHAR(50) NOT NULL,
                    operation VARCHAR(100) NOT NULL,
                    document_id VARCHAR(255),
                    decision VARCHAR(50),
                    query_summary TEXT,
                    details JSONB,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                
                CREATE INDEX IF NOT EXISTS idx_audit_logs_timestamp 
                    ON audit_logs(timestamp DESC);
                CREATE INDEX IF NOT EXISTS idx_audit_logs_role 
                    ON audit_logs(role);
                CREATE INDEX IF NOT EXISTS idx_audit_logs_decision 
                    ON audit_logs(decision);
            """)
            
            try:
                connection.execute(query)
                logger.info("✓ Audit logs table initialized")
            except Exception as e:
                if "already exists" not in str(e):
                    logger.error(f"Error creating audit logs table: {e}")
                    raise
    
    @staticmethod
    def insert_audit_log(
        db,
        role: str,
        operation: str,
        document_id: Optional[str] = None,
        decision: Optional[str] = None,
        query_summary: Optional[str] = None,
        details: Optional[Dict] = None
    ) -> bool:
        """
        Insert audit log entry
        
        Args:
            db: Database session
            role: User role
            operation: Operation type (read, search, etc.)
            document_id: Document being accessed (if applicable)
            decision: Access decision (allowed, denied)
            query_summary: Truncated query for audit trail
            details: Additional context as JSON
            
        Returns:
            True if successful, False otherwise
        """
        try:
            query = text("""
                INSERT INTO audit_logs 
                (role, operation, document_id, decision, query_summary, details, created_at)
                VALUES 
                (:role, :operation, :document_id, :decision, :query_summary, 
                 :details::JSONB, :created_at)
            """)
            
            db.execute(
                query,
                {
                    "role": role,
                    "operation": operation,
                    "document_id": document_id,
                    "decision": decision,
                    "query_summary": query_summary,
                    "details": details,
                    "created_at": datetime.utcnow()
                }
            )
            db.commit()
            
            return True
        
        except Exception as e:
            logger.error(f"Error inserting audit log: {e}")
            db.rollback()
            return False
    
    @staticmethod
    def get_audit_logs(
        db,
        role: Optional[str] = None,
        days: int = 7,
        limit: int = 100
    ) -> List[Dict]:
        """
        Retrieve audit logs
        
        Args:
            db: Database session
            role: Filter by role (optional)
            days: Number of days to retrieve (default 7)
            limit: Maximum number of logs to return
            
        Returns:
            List of audit log entries
        """
        try:
            since = datetime.utcnow() - timedelta(days=days)
            
            if role:
                query = text("""
                    SELECT 
                        id, timestamp, role, operation, document_id, 
                        decision, query_summary, details
                    FROM audit_logs
                    WHERE role = :role AND timestamp >= :since
                    ORDER BY timestamp DESC
                    LIMIT :limit
                """)
                
                result = db.execute(
                    query,
                    {
                        "role": role,
                        "since": since,
                        "limit": limit
                    }
                ).fetchall()
            else:
                query = text("""
                    SELECT 
                        id, timestamp, role, operation, document_id, 
                        decision, query_summary, details
                    FROM audit_logs
                    WHERE timestamp >= :since
                    ORDER BY timestamp DESC
                    LIMIT :limit
                """)
                
                result = db.execute(
                    query,
                    {
                        "since": since,
                        "limit": limit
                    }
                ).fetchall()
            
            # Convert to list of dicts
            logs = []
            for row in result:
                logs.append({
                    "id": row[0],
                    "timestamp": row[1],
                    "role": row[2],
                    "operation": row[3],
                    "document_id": row[4],
                    "decision": row[5],
                    "query_summary": row[6],
                    "details": row[7]
                })
            
            return logs
        
        except Exception as e:
            logger.error(f"Error retrieving audit logs: {e}")
            return []
    
    @staticmethod
    def get_access_denied_count(
        db,
        role: Optional[str] = None,
        days: int = 1
    ) -> int:
        """
        Get count of denied access attempts
        
        Args:
            db: Database session
            role: Filter by role (optional)
            days: Number of days to check
            
        Returns:
            Number of denied access attempts
        """
        try:
            since = datetime.utcnow() - timedelta(days=days)
            
            if role:
                query = text("""
                    SELECT COUNT(*) FROM audit_logs
                    WHERE decision = 'denied' 
                    AND role = :role 
                    AND timestamp >= :since
                """)
                
                result = db.execute(
                    query,
                    {
                        "role": role,
                        "since": since
                    }
                ).scalar()
            else:
                query = text("""
                    SELECT COUNT(*) FROM audit_logs
                    WHERE decision = 'denied' 
                    AND timestamp >= :since
                """)
                
                result = db.execute(
                    query,
                    {
                        "since": since
                    }
                ).scalar()
            
            return result or 0
        
        except Exception as e:
            logger.error(f"Error counting denied accesses: {e}")
            return 0
    
    @staticmethod
    def cleanup_old_audit_logs(
        db,
        retention_days: int = 30
    ) -> int:
        """
        Delete audit logs older than retention period
        
        Args:
            db: Database session
            retention_days: Number of days to retain
            
        Returns:
            Number of logs deleted
        """
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=retention_days)
            
            query = text("""
                DELETE FROM audit_logs
                WHERE created_at < :cutoff_date
            """)
            
            result = db.execute(
                query,
                {"cutoff_date": cutoff_date}
            )
            
            db.commit()
            
            deleted_count = result.rowcount
            logger.info(f"Deleted {deleted_count} audit logs older than {retention_days} days")
            
            return deleted_count
        
        except Exception as e:
            logger.error(f"Error cleaning up audit logs: {e}")
            db.rollback()
            return 0


class APIKeyDB:
    """
    Database operations for API key management
    """
    
    @staticmethod
    def create_api_keys_table(engine):
        """Create API keys table if it doesn't exist"""
        with engine.begin() as connection:
            query = text("""
                CREATE TABLE IF NOT EXISTS api_keys (
                    id SERIAL PRIMARY KEY,
                    api_key_hash VARCHAR(255) NOT NULL UNIQUE,
                    role VARCHAR(50) NOT NULL,
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_used TIMESTAMP,
                    revoked_at TIMESTAMP
                );
                
                CREATE INDEX IF NOT EXISTS idx_api_keys_hash 
                    ON api_keys(api_key_hash);
                CREATE INDEX IF NOT EXISTS idx_api_keys_role 
                    ON api_keys(role);
                CREATE INDEX IF NOT EXISTS idx_api_keys_active 
                    ON api_keys(is_active);
            """)
            
            try:
                connection.execute(query)
                logger.info("✓ API keys table initialized")
            except Exception as e:
                if "already exists" not in str(e):
                    logger.error(f"Error creating API keys table: {e}")
                    raise
    
    @staticmethod
    def get_api_key_role(
        db,
        api_key_hash: str
    ) -> Optional[str]:
        """
        Get role for an API key hash
        
        Args:
            db: Database session
            api_key_hash: Hashed API key
            
        Returns:
            Role name or None if not found/inactive
        """
        try:
            query = text("""
                SELECT role FROM api_keys
                WHERE api_key_hash = :hash AND is_active = TRUE
                AND (revoked_at IS NULL OR revoked_at > CURRENT_TIMESTAMP)
            """)
            
            result = db.execute(
                query,
                {"hash": api_key_hash}
            ).scalar()
            
            return result
        
        except Exception as e:
            logger.error(f"Error getting API key role: {e}")
            return None
    
    @staticmethod
    def update_api_key_last_used(
        db,
        api_key_hash: str
    ) -> bool:
        """
        Update last_used timestamp for an API key
        
        Args:
            db: Database session
            api_key_hash: Hashed API key
            
        Returns:
            True if successful
        """
        try:
            query = text("""
                UPDATE api_keys
                SET last_used = CURRENT_TIMESTAMP
                WHERE api_key_hash = :hash AND is_active = TRUE
            """)
            
            db.execute(query, {"hash": api_key_hash})
            db.commit()
            
            return True
        
        except Exception as e:
            logger.error(f"Error updating API key last_used: {e}")
            db.rollback()
            return False
    
    @staticmethod
    def revoke_api_key(
        db,
        api_key_hash: str
    ) -> bool:
        """
        Revoke an API key
        
        Args:
            db: Database session
            api_key_hash: Hashed API key
            
        Returns:
            True if successful
        """
        try:
            query = text("""
                UPDATE api_keys
                SET is_active = FALSE, revoked_at = CURRENT_TIMESTAMP
                WHERE api_key_hash = :hash
            """)
            
            db.execute(query, {"hash": api_key_hash})
            db.commit()
            
            logger.info(f"Revoked API key: {api_key_hash[:16]}...")
            
            return True
        
        except Exception as e:
            logger.error(f"Error revoking API key: {e}")
            db.rollback()
            return False
