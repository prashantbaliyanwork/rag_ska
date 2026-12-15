"""
LangGraph Agent Workflow
Multi-state workflow: Retrieve → Evaluate → Rewrite → Generate → Refuse
Handles conversation history and citation-based answers
"""

import logging
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field

from src.services.retrieval_pipeline import RetrieverPipeline
from src.services.llm import get_llm_manager, OllamaUnavailableError
from src.services.auth import sanitize_input, validate_system_prompt_integrity
from src.models.session import Citation, AnswerResponse
from src.config.settings import settings

logger = logging.getLogger(__name__)


@dataclass
class AgentState:
    """State container for agent workflow"""
    
    query: str
    """Original user query"""
    
    sanitized_query: str = ""
    """Sanitized query without injection patterns"""
    
    role: str = ""
    """User role (hr or finance)"""
    
    retrieved_chunks: List[Dict[str, Any]] = field(default_factory=list)
    """Retrieved document chunks"""
    
    relevance_scores: List[float] = field(default_factory=list)
    """Relevance scores for each chunk"""
    
    is_confident: bool = False
    """Whether retrieved content is confident"""
    
    rewritten_query: str = ""
    """Rewritten query if low confidence"""
    
    answer: str = ""
    """Generated answer"""
    
    citations: List[Citation] = field(default_factory=list)
    """Document citations for the answer"""
    
    confidence: float = 0.0
    """Confidence score (0.0-1.0)"""
    
    turn_number: int = 1
    """Turn number in session"""
    
    conversation_history: List[Dict[str, str]] = field(default_factory=list)
    """Previous conversation turns for context"""


class LangGraphAgent:
    """
    Multi-turn conversational agent using LangGraph-style workflow
    States: Retrieve → Evaluate → Rewrite → Generate → Refuse
    """
    
    def __init__(self, role: str, session_id: str = None, db=None):
        """
        Initialize agent
        
        Args:
            role: User role (hr or finance)
            session_id: Optional session identifier for logging
            db: Database session for retrieval
        """
        self.role = role
        self.session_id = session_id or "unknown"
        self.db = db
        self.retriever = RetrieverPipeline()
        self.llm = get_llm_manager()
        
        logger.info(f"Initialized LangGraphAgent for role={role}, session={self.session_id}")
    
    async def run(
        self,
        query: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        turn_number: int = 1,
    ) -> AnswerResponse:
        """
        Run the multi-turn agent workflow
        
        Args:
            query: User query
            conversation_history: Optional previous turns
            turn_number: Current turn number in session
            
        Returns:
            AnswerResponse with answer, citations, and metadata
            
        Raises:
            OllamaUnavailableError: If LLM is unavailable
        """
        # Validate system prompt before processing
        validate_system_prompt_integrity()
        
        # Initialize state
        state = AgentState(
            query=query,
            role=self.role,
            conversation_history=conversation_history or [],
            turn_number=turn_number,
        )
        
        # Execute workflow states
        logger.debug(f"Starting agent workflow: query='{query[:50]}...', role={self.role}")
        
        # State 1: Retrieve
        self._state_retrieve(state)
        
        # State 2: Evaluate
        self._state_evaluate(state)
        
        # State 3: Rewrite (optional)
        if not state.is_confident:
            self._state_rewrite(state)
            # Retrieve again with rewritten query
            self._state_retrieve(state, query_override=state.rewritten_query)
            self._state_evaluate(state)
        
        # State 4: Generate only if we have confident relevant chunks
        if state.retrieved_chunks and state.is_confident:
            self._state_generate(state)
        else:
            # State 5: Refuse
            self._state_refuse(state)
        
        # Build and return response
        response = AnswerResponse(
            answer=state.answer,
            citations=state.citations,
            confidence=state.confidence,
            turn_number=turn_number,
            session_id=self.session_id,
            model=self.llm.client.model,
        )
        
        logger.info(
            f"Agent workflow complete: answer_len={len(state.answer)}, "
            f"citations={len(state.citations)}, confidence={state.confidence:.2f}"
        )
        
        return response
    
    def _state_retrieve(self, state: AgentState, query_override: Optional[str] = None) -> None:
        """
        Retrieve relevant document sections
        
        Args:
            state: Current agent state (modified in-place)
            query_override: Optional rewritten query to use instead of state.query
        """
        active_query = query_override or state.query
        logger.debug(f"[State: Retrieve] query='{active_query[:50]}...'")
        
        # Sanitize query
        state.sanitized_query = sanitize_input(active_query)
        
        try:
            # Call retrieval pipeline with db session
            result = self.retriever.retrieve(
                db=self.db,
                query=state.sanitized_query,
                role=self.role,
                use_reranking=True,
            )
            
            if result.get("status") == "success":
                state.retrieved_chunks = result.get("results", [])
                state.relevance_scores = [r.get("relevance_score", 0.0) for r in state.retrieved_chunks]
                logger.debug(f"Retrieved {len(state.retrieved_chunks)} chunks")
            else:
                state.retrieved_chunks = []
                state.relevance_scores = []
                logger.warning(f"Retrieval failed: {result.get('error')}")
        
        except Exception as e:
            logger.error(f"Retrieval failed: {e}")
            if self.db is not None:
                self.db.rollback()
            state.retrieved_chunks = []
            state.relevance_scores = []
    
    def _state_evaluate(self, state: AgentState) -> None:
        """
        Evaluate relevance of retrieved chunks
        
        Args:
            state: Current agent state (modified in-place)
        """
        logger.debug(f"[State: Evaluate] chunks={len(state.retrieved_chunks)}")
        
        if not state.retrieved_chunks:
            state.is_confident = False
            state.confidence = 0.0
            return
        
        # Simple heuristic: if top chunk relevance > threshold, we're confident
        # In a real implementation, use LLM to score relevance
        threshold = settings.CONFIDENCE_THRESHOLD
        top_score = state.relevance_scores[0] if state.relevance_scores else 0.0
        
        state.is_confident = top_score >= threshold
        state.confidence = top_score
        
        logger.debug(f"Confidence: {state.confidence:.2f} (threshold: {threshold})")
    
    def _state_rewrite(self, state: AgentState) -> None:
        """
        Rewrite query if confidence is low
        
        Args:
            state: Current agent state (modified in-place)
        """
        logger.debug(f"[State: Rewrite] confidence={state.confidence:.2f}")
        
        try:
            # Use LLM to rewrite query
            prompt = f"""Given the user's query, suggest a rephrased version that might retrieve more relevant documents.

Original query: {state.query}

Rephrased query:"""
            
            result = self.llm.client.generate(prompt=prompt, temperature=0.7)
            state.rewritten_query = result["response"].strip()
            
            logger.debug(f"Rewritten query: '{state.rewritten_query[:50]}...'")
        
        except Exception as e:
            logger.error(f"Query rewrite failed: {e}")
            state.rewritten_query = state.query
    
    def _state_generate(self, state: AgentState) -> None:
        """
        Generate answer with citations
        
        Args:
            state: Current agent state (modified in-place)
        """
        logger.debug(f"[State: Generate] chunks={len(state.retrieved_chunks)}")
        
        try:
            # Build context from retrieved chunks
            context_parts = ["Retrieved documents:"]
            for i, chunk in enumerate(state.retrieved_chunks, 1):
                content = chunk.get("content", "")[:200]  # Truncate for context
                doc_name = chunk.get("document_name", chunk.get("chunk_id", "unknown"))
                section = chunk.get("section_title", "")
                
                context_parts.append(f"{i}. [{doc_name}] {section}: {content}...")
            
            context = "\n".join(context_parts)
            
            # Build prompt with conversation history
            history_text = ""
            if state.conversation_history:
                history_parts = []
                for msg in state.conversation_history[-4:]:  # Last 2 turns for context
                    role = msg.get("role", "").capitalize()
                    content = msg.get("content", "")
                    history_parts.append(f"{role}: {content}")
                
                history_text = "Previous conversation:\n" + "\n".join(history_parts) + "\n\n"
            
            # Build generation prompt
            prompt = f"""{history_text}Retrieved documents to answer the query:

{context}

Query: {state.query}

Answer (cite sources using [Document: X, Section: Y, Version: Z] format):"""
            
            # Generate answer
            result = self.llm.client.generate(
                prompt=prompt,
                system=self.llm.system_prompt,
                temperature=0.7
            )
            
            state.answer = result["response"].strip()
            
            # Extract citations from retrieved chunks
            state.citations = [
                Citation(
                    document_name=chunk.get("document_name", chunk.get("chunk_id", "unknown")),
                    section_title=chunk.get("section_title", "unknown"),
                    version=chunk.get("version", "v1"),
                    chunk_id=chunk.get("chunk_id", ""),
                    relevance_score=chunk.get("relevance_score", 0.0),
                )
                for chunk in state.retrieved_chunks
            ]
            
            logger.debug(f"Generated answer ({len(state.answer)} chars) with {len(state.citations)} citations")
        
        except Exception as e:
            logger.error(f"Answer generation failed: {e}")
            self._state_refuse(state)
    
    def _state_refuse(self, state: AgentState) -> None:
        """
        Refuse to answer if no relevant documents are found, distinguishing
        cross-capability (other role's domain) vs missing information.
        """
        logger.debug("[State: Refuse] No relevant content found")

        q = (state.query or "").lower()
        finance_keywords = ("expense", "budget", "reimbursement", "finance", "invoice", "receipt", "travel cost")
        hr_keywords = ("remote work", "vacation", "pto", "leave", "benefit", "health insurance", "hr ", "onboarding")

        is_cross_capability = (
            (self.role == "hr" and any(k in q for k in finance_keywords))
            or (self.role == "finance" and any(k in q for k in hr_keywords))
        )

        if is_cross_capability:
            state.answer = (
                "I don't know, as this appears to be a cross-capability question "
                "outside your role's accessible documents."
            )
        else:
            state.answer = (
                "I don't know, as the requested information is not present in "
                "the accessible documents."
            )
        state.citations = []
        state.confidence = 0.0


class AgentExecutor:
    """High-level executor for agent workflows"""
    
    def __init__(self):
        """Initialize executor"""
        self.agents: Dict[str, LangGraphAgent] = {}
    
    def get_agent(self, role: str, session_id: str = None, db=None) -> LangGraphAgent:
        """
        Get or create agent for role/session
        
        Args:
            role: User role
            session_id: Optional session ID
            db: Database session
            
        Returns:
            LangGraphAgent instance
        """
        # For now, create a new agent per request
        # In production, could cache per session
        return LangGraphAgent(role=role, session_id=session_id, db=db)
    
    async def execute(
        self,
        query: str,
        role: str,
        session_id: str,
        db=None,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        turn_number: int = 1,
    ) -> AnswerResponse:
        """
        Execute agent workflow
        
        Args:
            query: User query
            role: User role
            session_id: Session ID for logging
            db: Database session for retrieval
            conversation_history: Optional previous turns
            turn_number: Current turn number
            
        Returns:
            AnswerResponse with answer and citations
        """
        agent = self.get_agent(role, session_id, db)
        
        return await agent.run(
            query=query,
            conversation_history=conversation_history,
            turn_number=turn_number,
        )


# Global executor instance
_executor = None


def get_agent_executor() -> AgentExecutor:
    """Get or create global agent executor"""
    global _executor
    if _executor is None:
        _executor = AgentExecutor()
    return _executor
