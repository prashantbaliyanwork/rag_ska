"""
Session and Turn data models for multi-turn conversations
Handles conversation state, role-based isolation, and turn tracking
"""

from dataclasses import dataclass, asdict
from typing import List, Optional, Dict, Any
from datetime import datetime
from uuid import uuid4


@dataclass
class Citation:
    """Citation for a document chunk"""
    
    document_name: str
    """Document filename (e.g., 'hr_policy_benefits_v1')"""
    
    section_title: str
    """Section title where the information comes from"""
    
    version: str
    """Document version (e.g., 'v1', 'v2')"""
    
    chunk_id: str
    """Chunk identifier for exact location"""
    
    relevance_score: float = 0.0
    """Relevance score of this chunk to the query"""
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return asdict(self)
    
    def format_citation(self) -> str:
        """Format citation as readable string"""
        return f"[Document: {self.document_name}, Section: {self.section_title}, Version: {self.version}]"


@dataclass
class Turn:
    """Single turn in a conversation (query + response)"""
    
    turn_number: int
    """Turn sequence number (1-indexed)"""
    
    query: str
    """User query"""
    
    answer: str
    """LLM-generated answer"""
    
    citations: List[Citation]
    """List of citations for the answer"""
    
    confidence: float
    """Confidence score (0.0-1.0) based on retrieved document relevance"""
    
    created_at: Optional[datetime] = None
    """Timestamp of turn"""
    
    metadata: Optional[Dict[str, Any]] = None
    """Additional metadata (processing time, model info, etc.)"""
    
    def __post_init__(self):
        """Initialize default values"""
        if self.created_at is None:
            self.created_at = datetime.utcnow()
        if self.metadata is None:
            self.metadata = {}
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "turn_number": self.turn_number,
            "query": self.query,
            "answer": self.answer,
            "citations": [c.to_dict() for c in self.citations],
            "confidence": self.confidence,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "metadata": self.metadata,
        }


@dataclass
class Session:
    """
    User conversation session with multi-turn support
    Sessions are role-isolated: HR users cannot access Finance sessions and vice versa
    """
    
    session_id: str
    """Unique session identifier"""
    
    role: str
    """Role of session user ('hr' or 'finance')"""
    
    turns: List[Turn]
    """List of conversation turns"""
    
    created_at: Optional[datetime] = None
    """Session creation timestamp"""
    
    last_accessed_at: Optional[datetime] = None
    """Last access timestamp (for expiration tracking)"""
    
    metadata: Optional[Dict[str, Any]] = None
    """Additional metadata (user_id, tags, etc.)"""
    
    is_active: bool = True
    """Whether session is active or archived"""
    
    def __post_init__(self):
        """Initialize default values"""
        if self.created_at is None:
            self.created_at = datetime.utcnow()
        if self.last_accessed_at is None:
            self.last_accessed_at = datetime.utcnow()
        if self.metadata is None:
            self.metadata = {}
    
    @staticmethod
    def create(role: str, session_id: Optional[str] = None) -> "Session":
        """
        Create a new session
        
        Args:
            role: User role ('hr' or 'finance')
            session_id: Optional custom session ID (default: auto-generate UUID)
            
        Returns:
            New Session instance
        """
        return Session(
            session_id=session_id or str(uuid4()),
            role=role,
            turns=[],
            created_at=datetime.utcnow(),
            last_accessed_at=datetime.utcnow(),
        )
    
    def add_turn(
        self,
        query: str,
        answer: str,
        citations: List[Citation],
        confidence: float,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Turn:
        """
        Add a turn to the session
        
        Args:
            query: User query
            answer: LLM answer
            citations: Document citations
            confidence: Confidence score
            metadata: Optional turn metadata
            
        Returns:
            Created Turn instance
        """
        turn_number = len(self.turns) + 1
        turn = Turn(
            turn_number=turn_number,
            query=query,
            answer=answer,
            citations=citations,
            confidence=confidence,
            metadata=metadata or {},
        )
        
        self.turns.append(turn)
        self.last_accessed_at = datetime.utcnow()
        
        return turn
    
    def get_conversation_history(self) -> List[Dict[str, str]]:
        """
        Get conversation history formatted for LLM context
        
        Returns:
            List of message dicts with 'role' and 'content' keys
        """
        history = []
        for turn in self.turns:
            history.append({
                "role": "user",
                "content": turn.query
            })
            history.append({
                "role": "assistant",
                "content": turn.answer
            })
        
        return history
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "session_id": self.session_id,
            "role": self.role,
            "turns": [turn.to_dict() for turn in self.turns],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "last_accessed_at": self.last_accessed_at.isoformat() if self.last_accessed_at else None,
            "metadata": self.metadata,
            "is_active": self.is_active,
            "turn_count": len(self.turns),
        }


@dataclass
class AnswerResponse:
    """Response from agent with answer, citations, and metadata"""
    
    answer: str
    """Generated answer"""
    
    citations: List[Citation]
    """Document citations"""
    
    confidence: float
    """Confidence score (0.0-1.0)"""
    
    turn_number: int
    """Turn number in session"""
    
    session_id: str
    """Session ID"""
    
    model: str = "llama2"
    """Model used for generation"""
    
    processing_time_ms: int = 0
    """Total processing time in milliseconds"""
    
    metadata: Optional[Dict[str, Any]] = None
    """Additional metadata"""
    
    def __post_init__(self):
        """Initialize defaults"""
        if self.metadata is None:
            self.metadata = {}
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "answer": self.answer,
            "citations": [c.to_dict() for c in self.citations],
            "confidence": self.confidence,
            "turn_number": self.turn_number,
            "session_id": self.session_id,
            "model": self.model,
            "processing_time_ms": self.processing_time_ms,
            "metadata": self.metadata,
        }
