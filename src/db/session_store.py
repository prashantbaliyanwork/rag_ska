"""
Session Storage Layer - Maps to PostgreSQL schema
"""
import logging
import json
from datetime import datetime
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session as SQLSession
from sqlalchemy import Column, String, DateTime, Integer, Boolean, JSON, ForeignKey, func
from sqlalchemy.ext.declarative import declarative_base

logger = logging.getLogger(__name__)
Base = declarative_base()

class SessionModel(Base):
    """Session table model - maps to actual database schema"""
    __tablename__ = "sessions"
    
    id = Column(Integer, primary_key=True)
    session_id = Column(String(36), unique=True, index=True)
    api_key_id = Column(Integer, nullable=True)
    role = Column(String(50), index=True)
    created_at = Column(DateTime, default=func.now())
    last_activity = Column(DateTime, default=func.now())
    is_active = Column(Boolean, default=True)
    conversation_history = Column(JSON, default=list)
    session_meta = Column("metadata", JSON, default=dict)

class ConversationTurnModel(Base):
    """Conversation turn model"""
    __tablename__ = "conversation_turns"
    
    id = Column(Integer, primary_key=True)
    session_id = Column(String(36), index=True)
    turn_number = Column(Integer)
    user_query = Column(String)
    agent_answer = Column(String)
    citations = Column(JSON, default=list)
    confidence = Column(Integer)  # Actually it's FLOAT in DB
    model_used = Column(String(100), nullable=True)
    latency_ms = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=func.now())

class SessionStore:
    """Session CRUD operations"""
    
    @staticmethod
    def create_session(db: SQLSession, session_id: str, role: str, metadata: Optional[Dict] = None):
        """Create a new session"""
        try:
            session = SessionModel(
                session_id=session_id,
                role=role,
                api_key_id=None,
                created_at=datetime.utcnow(),
                last_activity=datetime.utcnow(),
                is_active=True,
                session_meta=metadata or {"created_via": "api"}
            )
            db.add(session)
            db.commit()
            db.refresh(session)
            logger.info(f"✓ Created session {session_id} for role {role}")
            return session
        except Exception as e:
            db.rollback()
            logger.error(f"✗ Error creating session: {e}", exc_info=True)
            raise
    
    @staticmethod
    def get_session(db: SQLSession, session_id: str) -> Optional[SessionModel]:
        """Retrieve a session by ID"""
        try:
            return db.query(SessionModel).filter(
                SessionModel.session_id == session_id
            ).first()
        except Exception as e:
            logger.error(f"✗ Error getting session: {e}", exc_info=True)
            return None
    
    @staticmethod
    def verify_role_access(db: SQLSession, session_id: str, role: str) -> bool:
        """Verify if a role can access this session"""
        try:
            session = SessionStore.get_session(db, session_id)
            if not session:
                return False
            return session.role == role
        except Exception as e:
            logger.error(f"✗ Error verifying role access: {e}", exc_info=True)
            return False
    
    @staticmethod
    def get_session_turns(db: SQLSession, session_id: str) -> List[Any]:
        """Get all turns in a session"""
        try:
            turns = db.query(ConversationTurnModel).filter(
                ConversationTurnModel.session_id == session_id
            ).order_by(ConversationTurnModel.turn_number.asc()).all()
            return turns if turns else []
        except Exception as e:
            logger.error(f"✗ Error getting session turns: {e}", exc_info=True)
            return []
    
    @staticmethod
    def add_turn(db: SQLSession, turn_id: str, session_id: str, turn_number: int, 
                 query: str, answer: str, citations: list, confidence: float, metadata: Optional[Dict] = None):
        """Add a turn to the conversation history"""
        try:
            turn = ConversationTurnModel(
                session_id=session_id,
                turn_number=turn_number,
                user_query=query,
                agent_answer=answer,
                citations=citations,
                confidence=confidence,
                latency_ms=metadata.get("processing_time_ms", 0) if metadata else 0,
                created_at=datetime.utcnow()
            )
            db.add(turn)
            
            # Update session's last_activity
            session = db.query(SessionModel).filter(
                SessionModel.session_id == session_id
            ).first()
            if session:
                session.last_activity = datetime.utcnow()
            
            db.commit()
            logger.info(f"✓ Added turn {turn_number} to session {session_id}")
        except Exception as e:
            db.rollback()
            logger.error(f"✗ Error adding turn: {e}", exc_info=True)
            raise
    
    @staticmethod
    def list_sessions(db: SQLSession, role: str) -> List[Dict]:
        """List all sessions for a role"""
        try:
            sessions = db.query(SessionModel).filter(
                SessionModel.role == role,
                SessionModel.is_active == True
            ).order_by(SessionModel.last_activity.desc()).all()
            results = []
            for s in sessions:
                meta = getattr(s, "session_metadata", None) or getattr(s, "metadata", None) or {}
                if isinstance(meta, dict) and meta.get("created_via") == "eval":
                    continue
                history = s.conversation_history or []
                first_query = history[0].get("query") if history and isinstance(history[0], dict) else None
                results.append({
                    "session_id": s.session_id,
                    "role": s.role,
                    "created_at": s.created_at,
                    "last_activity": s.last_activity,
                    "is_active": s.is_active,
                    "title": first_query[:60] if first_query else None,
                    "turn_count": len(history),
                })
            return results
        except Exception as e:
            logger.error(f"✗ Error listing sessions: {e}", exc_info=True)
            return []
    
    @staticmethod
    def delete_session(db: SQLSession, session_id: str) -> bool:
        """Delete a session"""
        try:
            db.query(SessionModel).filter(
                SessionModel.session_id == session_id
            ).delete()
            db.commit()
            logger.info(f"✓ Deleted session {session_id}")
            return True
        except Exception as e:
            db.rollback()
            logger.error(f"✗ Error deleting session: {e}", exc_info=True)
            return False
