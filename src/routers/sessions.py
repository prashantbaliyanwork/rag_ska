"""
Sessions Router - Conversation session management
"""

import logging
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from typing import Optional, List

from src.services.auth import verify_api_key
from src.db.database import get_db
from src.db.session_store import SessionStore

logger = logging.getLogger(__name__)
router = APIRouter()

class SessionInfo(BaseModel):
    """Session information"""
    session_id: str
    role: str
    created_at: Optional[str] = None
    last_activity: Optional[str] = None
    is_active: bool

class Turn(BaseModel):
    """Conversation turn"""
    user_query: str
    agent_answer: str
    citations: list = []

class SessionHistory(BaseModel):
    """Full session history"""
    session_id: str
    role: str
    created_at: Optional[str] = None
    conversation_history: List[Turn] = []

@router.get("/{session_id}", response_model=SessionHistory)
async def get_session(
    session_id: str,
    role: str = Depends(verify_api_key),
    db=Depends(get_db)
):
    """Get conversation history for a session"""
    try:
        logger.info(f"Getting session {session_id} for role: {role}")
        
        # Verify role access
        if not SessionStore.verify_role_access(db, session_id, role):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Session not found"
            )
        
        # Get session
        session_obj = SessionStore.get_session(db, session_id)
        if not session_obj:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Session not found"
            )
        
        # Get turns for this session
        turns = SessionStore.get_session_turns(db, session_id)
        
        # Build turn objects
        turn_objects = []
        for turn in turns:
            turn_objects.append(Turn(
                user_query=turn.user_query,
                agent_answer=turn.agent_answer,
                citations=turn.citations or []
            ))
        
        return SessionHistory(
            session_id=session_id,
            role=session_obj.role,
            created_at=session_obj.created_at.isoformat() if session_obj.created_at else None,
            conversation_history=turn_objects
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting session: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve session"
        )

@router.delete("/{session_id}", status_code=204)
async def delete_session(
    session_id: str,
    role: str = Depends(verify_api_key),
    db=Depends(get_db)
):
    """Delete/clear a session"""
    try:
        logger.info(f"Deleting session {session_id} for role: {role}")
        
        # Verify role access
        if not SessionStore.verify_role_access(db, session_id, role):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Session not found"
            )
        
        # Delete session
        success = SessionStore.delete_session(db, session_id)
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Session not found"
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting session: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete session"
        )

@router.get("/", response_model=List[SessionInfo])
async def list_sessions(
    role: str = Depends(verify_api_key),
    db=Depends(get_db)
):
    """List all sessions for authenticated role"""
    try:
        logger.info(f"Listing sessions for role: {role}")
        
        # Get all sessions for this role using the existing method
        sessions = SessionStore.list_sessions(db, role)
        
        # Convert to SessionInfo objects
        return [
            SessionInfo(
                session_id=s["session_id"],
                role=s["role"],
                created_at=s["created_at"].isoformat() if s.get("created_at") else None,
                last_activity=s["last_activity"].isoformat() if s.get("last_activity") else None,
                is_active=s.get("is_active", True)
            )
            for s in sessions
        ]
    except Exception as e:
        logger.error(f"Error listing sessions: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list sessions"
        )
