"""
Chat Router - Main conversation endpoint
Handles /chat endpoint with session management
"""

import logging
import time
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from datetime import datetime
from uuid import uuid4

from src.services.auth import verify_api_key
from src.db.database import get_db
from src.db.session_store import SessionStore, SessionModel
from src.db.access_policy import AccessPolicyDB
from src.services.agent import LangGraphAgent
from src.services.logger import get_audit_logger
from src.models.session import AnswerResponse, Citation as SessionCitation

logger = logging.getLogger(__name__)
audit_logger = get_audit_logger()
router = APIRouter()

class ChatRequest(BaseModel):
    """Chat request payload"""
    question: str
    session_id: Optional[str] = None
    is_eval: bool = False

class Citation(BaseModel):
    """Citation reference"""
    document: str
    section: str
    version: str

class ChatResponse(BaseModel):
    """Chat response payload"""
    session_id: str
    answer: str
    citations: list[Citation]
    confidence: float
    turn_number: int

@router.post("/", response_model=ChatResponse, status_code=200)
async def chat(
    request: ChatRequest,
    role: str = Depends(verify_api_key),
    db=Depends(get_db)
):
    """
    Chat endpoint with session management
    
    - **question**: User query
    - **session_id** (optional): Existing session ID, creates new if not provided
    - **role**: Extracted from API key (HR or Finance)
    
    Returns answer with citations and session ID
    """
    start_time = time.time()
    
    try:
        if not request.question or not request.question.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Question cannot be empty"
            )
        
        logger.info(f"Chat request from {role}: {request.question[:50]}...")
        
        # Handle session creation/retrieval
        session_id = request.session_id
        session_obj = None
        turn_number = 1
        conversation_history = []
        
        if session_id:
            # Retrieve existing session with role validation
            session_obj = SessionStore.get_session(db, session_id)
            
            if not session_obj:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Session not found"
                )
            
            # Verify role access to session
            if not SessionStore.verify_role_access(db, session_id, role):
                audit_logger.log_access_denied(
                    event_type="/chat",
                    role=role,
                    query_summary=request.question,
                    reason="session_access_denied"
                )
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Unauthorized access to session"
                )
            
            # Get conversation history from turns
            turns = SessionStore.get_session_turns(db, session_id)
            conversation_history = []
            for turn in turns:
                conversation_history.append({
                    "role": "user",
                    "content": getattr(turn, "user_query", None) or getattr(turn, "query", "")
                })
                conversation_history.append({
                    "role": "assistant",
                    "content": getattr(turn, "agent_answer", None) or getattr(turn, "answer", "")
                })
            
            turn_number = len(turns) + 1
        
        else:
            # Create new session
            session_id = str(uuid4())
            session_obj = SessionStore.create_session(
                db=db,
                session_id=session_id,
                role=role,
                metadata={"created_via": "eval" if request.is_eval else "chat_endpoint"}
            )
            turn_number = 1
        
        # Execute agent
        try:
            agent = LangGraphAgent(role=role, session_id=session_id, db=db)
            answer_response = await agent.run(
                query=request.question,
                conversation_history=conversation_history,
                turn_number=turn_number,
            )
            
            # Store turn in database
            turn_id = str(uuid4())
            citations_data = [
                {
                    "document_name": c.document_name,
                    "section_title": c.section_title,
                    "version": c.version,
                }
                for c in answer_response.citations
            ]
            
            SessionStore.add_turn(
                db=db,
                turn_id=turn_id,
                session_id=session_id,
                turn_number=turn_number,
                query=request.question,
                answer=answer_response.answer,
                citations=citations_data,
                confidence=answer_response.confidence,
                metadata={
                    "model": answer_response.model,
                    "processing_time_ms": int((time.time() - start_time) * 1000),
                }
            )
            
            # Log success
            latency_ms = int((time.time() - start_time) * 1000)
            audit_logger.log_operation(
                event_type="/chat",
                role=role,
                query_summary=request.question,
                results_count=len(answer_response.citations),
                latency_ms=latency_ms,
                status="success"
            )
            
            # Build response
            return ChatResponse(
                session_id=session_id,
                answer=answer_response.answer,
                citations=[
                    Citation(
                        document=c.document_name,
                        section=c.section_title,
                        version=c.version
                    )
                    for c in answer_response.citations
                ],
                confidence=answer_response.confidence,
                turn_number=turn_number
            )
        
        except Exception as e:
            logger.error(f"Chat processing failed: {e}", exc_info=True)
            
            latency_ms = int((time.time() - start_time) * 1000)
            audit_logger.log_error(
                event_type="/chat",
                role=role,
                query_summary=request.question,
                error_message=str(e)
            )
            
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to process query"
            )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in chat endpoint: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error"
        )
