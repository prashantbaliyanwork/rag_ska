"""
Tests for Session Management
Tests session creation, retrieval, role isolation, and turn appending
"""

import pytest
import logging
from datetime import datetime, timedelta
from uuid import uuid4

from src.db.session_store import SessionStore, SessionModel, TurnModel
from src.models.session import Session, Turn, Citation, AnswerResponse
from src.config.settings import settings

logger = logging.getLogger(__name__)


class TestSessionModel:
    """Tests for SessionModel and TurnModel"""
    
    def test_session_model_creation(self):
        """Test SessionModel instantiation"""
        session = SessionModel(
            session_id="sess-123",
            role="hr",
            is_active=True,
        )
        
        assert session.session_id == "sess-123"
        assert session.role == "hr"
        assert session.is_active is True
    
    def test_turn_model_creation(self):
        """Test TurnModel instantiation"""
        turn = TurnModel(
            turn_id="turn-1",
            session_id="sess-123",
            turn_number=1,
            query="What is the policy?",
            answer="The policy is...",
            citations=[{"document": "hr_policy", "section": "Overview"}],
            confidence=85,
        )
        
        assert turn.turn_id == "turn-1"
        assert turn.session_id == "sess-123"
        assert turn.turn_number == 1
        assert turn.query == "What is the policy?"


class TestSessionStore:
    """Tests for SessionStore operations"""
    
    def test_create_session(self, test_db_session):
        """Test creating a new session"""
        db = test_db_session
        
        session_id = str(uuid4())
        session = SessionStore.create_session(
            db=db,
            session_id=session_id,
            role="hr",
        )
        
        assert session.session_id == session_id
        assert session.role == "hr"
        assert session.is_active is True
        assert session.created_at is not None
    
    def test_get_session(self, test_db_session):
        """Test retrieving a session"""
        db = test_db_session
        
        session_id = str(uuid4())
        created = SessionStore.create_session(
            db=db,
            session_id=session_id,
            role="hr",
        )
        
        retrieved = SessionStore.get_session(db, session_id)
        
        assert retrieved is not None
        assert retrieved.session_id == session_id
        assert retrieved.role == "hr"
    
    def test_get_nonexistent_session(self, test_db_session):
        """Test retrieving a non-existent session"""
        db = test_db_session
        
        session = SessionStore.get_session(db, "nonexistent-session-id")
        
        assert session is None
    
    def test_get_sessions_for_role(self, test_db_session):
        """Test retrieving all sessions for a role"""
        db = test_db_session
        
        # Create multiple sessions
        for i in range(3):
            SessionStore.create_session(
                db=db,
                session_id=f"hr-sess-{i}",
                role="hr",
            )
        
        for i in range(2):
            SessionStore.create_session(
                db=db,
                session_id=f"finance-sess-{i}",
                role="finance",
            )
        
        # Retrieve HR sessions
        hr_sessions = SessionStore.get_sessions_for_role(db, "hr")
        
        assert len(hr_sessions) == 3
        assert all(s.role == "hr" for s in hr_sessions)
    
    def test_verify_role_access_allowed(self, test_db_session):
        """Test role access verification - allowed case"""
        db = test_db_session
        
        session_id = str(uuid4())
        SessionStore.create_session(
            db=db,
            session_id=session_id,
            role="hr",
        )
        
        # Same role can access
        assert SessionStore.verify_role_access(db, session_id, "hr") is True
    
    def test_verify_role_access_denied(self, test_db_session):
        """Test role access verification - denied case"""
        db = test_db_session
        
        session_id = str(uuid4())
        SessionStore.create_session(
            db=db,
            session_id=session_id,
            role="hr",
        )
        
        # Different role cannot access (role isolation)
        assert SessionStore.verify_role_access(db, session_id, "finance") is False
    
    def test_add_turn(self, test_db_session):
        """Test adding a turn to a session"""
        db = test_db_session
        
        session_id = str(uuid4())
        SessionStore.create_session(
            db=db,
            session_id=session_id,
            role="hr",
        )
        
        turn_id = str(uuid4())
        turn = SessionStore.add_turn(
            db=db,
            turn_id=turn_id,
            session_id=session_id,
            turn_number=1,
            query="What is remote work policy?",
            answer="Remote work is allowed 2 days per week.",
            citations=[
                {
                    "document_name": "hr_policy_v1",
                    "section_title": "Remote Work",
                    "version": "v1",
                }
            ],
            confidence=0.95,
        )
        
        assert turn.turn_id == turn_id
        assert turn.session_id == session_id
        assert turn.turn_number == 1
        assert turn.query == "What is remote work policy?"
    
    def test_get_session_turns(self, test_db_session):
        """Test retrieving all turns for a session"""
        db = test_db_session
        
        session_id = str(uuid4())
        SessionStore.create_session(
            db=db,
            session_id=session_id,
            role="hr",
        )
        
        # Add multiple turns
        for i in range(1, 4):
            SessionStore.add_turn(
                db=db,
                turn_id=str(uuid4()),
                session_id=session_id,
                turn_number=i,
                query=f"Question {i}?",
                answer=f"Answer {i}",
                citations=[],
                confidence=0.9,
            )
        
        turns = SessionStore.get_session_turns(db, session_id)
        
        assert len(turns) == 3
        assert turns[0].turn_number == 1
        assert turns[1].turn_number == 2
        assert turns[2].turn_number == 3
    
    def test_mark_session_inactive(self, test_db_session):
        """Test marking a session as inactive"""
        db = test_db_session
        
        session_id = str(uuid4())
        SessionStore.create_session(
            db=db,
            session_id=session_id,
            role="hr",
        )
        
        # Mark as inactive
        success = SessionStore.mark_session_inactive(db, session_id)
        assert success is True
        
        # Verify it's inactive
        session = SessionStore.get_session(db, session_id)
        assert session.is_active is False
    
    def test_expire_inactive_sessions(self, test_db_session):
        """Test expiring old inactive sessions"""
        db = test_db_session
        
        # Create session that should be expired
        old_session_id = str(uuid4())
        old_session = SessionStore.create_session(
            db=db,
            session_id=old_session_id,
            role="hr",
        )
        
        # Manually set last_accessed_at to 25 hours ago
        old_session.last_accessed_at = datetime.utcnow() - timedelta(hours=25)
        db.commit()
        
        # Create recent session that should NOT be expired
        recent_session_id = str(uuid4())
        SessionStore.create_session(
            db=db,
            session_id=recent_session_id,
            role="hr",
        )
        
        # Expire sessions (default: 24 hours)
        expired_count = SessionStore.expire_inactive_sessions(db, hours=24)
        
        assert expired_count >= 1
        
        # Verify old session is inactive
        old_session = SessionStore.get_session(db, old_session_id)
        assert old_session.is_active is False
        
        # Verify recent session is still active
        recent_session = SessionStore.get_session(db, recent_session_id)
        assert recent_session.is_active is True
    
    def test_get_session_stats(self, test_db_session):
        """Test getting session statistics"""
        db = test_db_session
        
        # Create sessions for HR role
        SessionStore.create_session(db=db, session_id=str(uuid4()), role="hr")
        SessionStore.create_session(db=db, session_id=str(uuid4()), role="hr")
        
        # Mark one as inactive
        active_session = SessionStore.create_session(
            db=db,
            session_id=str(uuid4()),
            role="hr"
        )
        SessionStore.mark_session_inactive(db, active_session.session_id)
        
        stats = SessionStore.get_session_stats(db, "hr")
        
        assert stats["role"] == "hr"
        assert stats["total_sessions"] >= 2
        assert stats["inactive_sessions"] >= 1


class TestSessionModel:
    """Tests for Session model from models/session.py"""
    
    def test_session_creation(self):
        """Test Session creation"""
        session = Session.create(role="hr")
        
        assert session.session_id is not None
        assert session.role == "hr"
        assert session.turns == []
        assert session.is_active is True
    
    def test_session_add_turn(self):
        """Test adding a turn to a session"""
        session = Session.create(role="hr")
        
        citations = [
            Citation(
                document_name="hr_policy_v1",
                section_title="Remote Work",
                version="v1",
                chunk_id="chunk-1",
            )
        ]
        
        turn = session.add_turn(
            query="What is remote work policy?",
            answer="Remote work allowed 2 days/week",
            citations=citations,
            confidence=0.95,
        )
        
        assert turn.turn_number == 1
        assert len(session.turns) == 1
        assert session.turns[0].query == "What is remote work policy?"
    
    def test_session_conversation_history(self):
        """Test getting conversation history"""
        session = Session.create(role="hr")
        
        citations = []
        session.add_turn(
            query="First question?",
            answer="First answer",
            citations=citations,
            confidence=0.9,
        )
        session.add_turn(
            query="Second question?",
            answer="Second answer",
            citations=citations,
            confidence=0.85,
        )
        
        history = session.get_conversation_history()
        
        assert len(history) == 4  # 2 turns * 2 (user + assistant)
        assert history[0]["role"] == "user"
        assert history[0]["content"] == "First question?"
        assert history[1]["role"] == "assistant"
        assert history[1]["content"] == "First answer"


class TestAnswerResponse:
    """Tests for AnswerResponse model"""
    
    def test_answer_response_creation(self):
        """Test AnswerResponse creation"""
        citations = [
            Citation(
                document_name="hr_policy_v1",
                section_title="Remote Work",
                version="v1",
                chunk_id="chunk-1",
            )
        ]
        
        response = AnswerResponse(
            answer="The policy allows remote work 2 days per week",
            citations=citations,
            confidence=0.95,
            turn_number=1,
            session_id="sess-123",
            model="llama2",
        )
        
        assert response.answer == "The policy allows remote work 2 days per week"
        assert len(response.citations) == 1
        assert response.confidence == 0.95
        assert response.turn_number == 1
        assert response.session_id == "sess-123"
    
    def test_answer_response_to_dict(self):
        """Test converting AnswerResponse to dictionary"""
        citations = [
            Citation(
                document_name="hr_policy_v1",
                section_title="Remote Work",
                version="v1",
                chunk_id="chunk-1",
            )
        ]
        
        response = AnswerResponse(
            answer="Test answer",
            citations=citations,
            confidence=0.95,
            turn_number=1,
            session_id="sess-123",
        )
        
        response_dict = response.to_dict()
        
        assert response_dict["answer"] == "Test answer"
        assert len(response_dict["citations"]) == 1
        assert response_dict["confidence"] == 0.95
        assert response_dict["turn_number"] == 1
        assert response_dict["session_id"] == "sess-123"
