"""
MCP Server Implementation
Exposes three tools for integration with LLMs and downstream applications:
1. search_knowledge: Semantic search with role-based filtering
2. get_document_section: Retrieve full section content by ID
3. list_sources: List all accessible documents for a role
"""

import logging
import json
import time
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from src.config.settings import settings
from src.services.auth import verify_api_key
from src.db.database import get_db
from src.services.retrieval_pipeline import RetrieverPipeline
from src.services.logger import get_audit_logger
from src.db.vector_store import VectorStore

logger = logging.getLogger(__name__)
audit_logger = get_audit_logger()


# ============================================================================
# Data Models for MCP Tools
# ============================================================================

class Section(BaseModel):
    """Document section with metadata"""
    chunk_id: str
    section_title: str
    document_name: str
    version: str
    preview: str  # First 200 chars of content
    relevance_score: Optional[float] = None


class Document(BaseModel):
    """Document with sections"""
    document_id: str
    document_name: str
    version: str
    sections: List[Section]


class SearchKnowledgeRequest(BaseModel):
    """Request for search_knowledge tool"""
    query: str
    top_k: int = 5


class SearchKnowledgeResponse(BaseModel):
    """Response from search_knowledge tool"""
    sections: List[Section]
    query: str
    count: int


class GetDocumentSectionRequest(BaseModel):
    """Request for get_document_section tool"""
    document_id: str
    section_id: str


class GetDocumentSectionResponse(BaseModel):
    """Response from get_document_section tool"""
    chunk_id: str
    section_title: str
    document_name: str
    version: str
    content: str
    metadata: Dict[str, Any] = {}


class ListSourcesResponse(BaseModel):
    """Response from list_sources tool"""
    documents: List[Document]
    count: int


# ============================================================================
# MCP Tool Implementations
# ============================================================================

class MCPTools:
    """MCP tool implementations with role-based access control"""
    
    def __init__(self):
        """Initialize MCP tools"""
        self.retriever = RetrieverPipeline()
    
    async def search_knowledge(
        self,
        query: str,
        role: str,
        top_k: int = 5,
        db: Session = None
    ) -> Dict[str, Any]:
        """
        Tool: search_knowledge
        Semantic search with role-based filtering and reranking
        """
        start_time = time.time()
        
        try:
            logger.info(f"MCP tool: search_knowledge, query={query[:50]}, role={role}")
            
            # Validate role
            if role not in settings.ROLES:
                audit_logger.log_access_denied(
                    event_type="search_knowledge",
                    role=role,
                    query_summary=query,
                    reason="invalid_role"
                )
                raise ValueError(f"Invalid role: {role}")
            
            # Execute retrieval pipeline
            result = self.retriever.retrieve(
                db=db,
                query=query,
                role=role,
                use_reranking=True
            )
            
            if result["status"] != "success":
                audit_logger.log_error(
                    event_type="search_knowledge",
                    role=role,
                    query_summary=query,
                    error_message=result.get("error", "Unknown error")
                )
                raise ValueError(f"Retrieval failed: {result.get('error')}")
            
            # Format results
            sections = []
            for doc in result["results"]:
                sections.append(Section(
                    chunk_id=doc["chunk_id"],
                    section_title=doc.get("section_title", ""),
                    document_name=doc.get("document_name", ""),
                    version=doc.get("version", ""),
                    preview=doc["content"][:200],
                    relevance_score=doc.get("relevance_score")
                ))
            
            # Log success
            latency_ms = int((time.time() - start_time) * 1000)
            audit_logger.log_operation(
                event_type="search_knowledge",
                role=role,
                query_summary=query,
                results_count=len(sections),
                latency_ms=latency_ms,
                status="success"
            )
            
            return {
                "sections": sections,
                "query": query,
                "count": len(sections)
            }
        
        except Exception as e:
            latency_ms = int((time.time() - start_time) * 1000)
            audit_logger.log_error(
                event_type="search_knowledge",
                role=role,
                query_summary=query,
                error_message=str(e)
            )
            logger.error(f"search_knowledge error: {e}", exc_info=True)
            raise
    
    async def get_document_section(
        self,
        document_id: str,
        section_id: str,
        role: str,
        db: Session = None
    ) -> Dict[str, Any]:
        """Tool: get_document_section - Retrieve full section content by ID"""
        start_time = time.time()
        
        try:
            logger.info(f"MCP tool: get_document_section, doc={document_id}, section={section_id}, role={role}")
            
            # Get section from database
            chunk = VectorStore.get_chunk_by_id(db, section_id)
            
            if not chunk:
                audit_logger.log_access_denied(
                    event_type="get_document_section",
                    role=role,
                    query_summary=f"doc={document_id}",
                    reason="section_not_found"
                )
                raise ValueError("Section not found")
            
            # Verify role-based access
            doc_prefix = chunk.get("document_prefix", "")
            allowed_prefix = settings.get_document_prefix(role)
            
            if doc_prefix != allowed_prefix:
                audit_logger.log_access_denied(
                    event_type="get_document_section",
                    role=role,
                    query_summary=f"doc={document_id}",
                    reason="access_denied_by_role"
                )
                raise ValueError("Section not found")
            
            # Return full section
            latency_ms = int((time.time() - start_time) * 1000)
            audit_logger.log_operation(
                event_type="get_document_section",
                role=role,
                query_summary=f"doc={document_id}",
                results_count=1,
                latency_ms=latency_ms,
                status="success"
            )
            
            return {
                "chunk_id": chunk.get("chunk_id"),
                "section_title": chunk.get("section_title", ""),
                "document_name": chunk.get("document_name", ""),
                "version": chunk.get("version", ""),
                "content": chunk.get("content", ""),
                "metadata": {
                    "document_prefix": chunk.get("document_prefix")
                }
            }
        
        except Exception as e:
            logger.error(f"get_document_section error: {e}", exc_info=True)
            raise
    
    async def list_sources(
        self,
        role: str,
        db: Session = None
    ) -> Dict[str, Any]:
        """Tool: list_sources - List all accessible documents for a role"""
        start_time = time.time()
        
        try:
            logger.info(f"MCP tool: list_sources, role={role}")
            
            # Get all chunks for this role
            chunks = VectorStore.get_chunks_for_role(db, role)
            
            # Group by document
            documents_map = {}
            for chunk in chunks:
                doc_name = chunk.get("document_name", chunk.get("chunk_id", ""))
                if doc_name not in documents_map:
                    documents_map[doc_name] = {
                        "document_id": chunk.get("document_id", doc_name),
                        "document_name": doc_name,
                        "version": chunk.get("version", ""),
                        "sections": []
                    }
                
                documents_map[doc_name]["sections"].append(Section(
                    chunk_id=chunk.get("chunk_id"),
                    section_title=chunk.get("section_title", ""),
                    document_name=doc_name,
                    version=chunk.get("version", ""),
                    preview=chunk.get("content", "")[:200]
                ))
            
            # Convert to list
            documents = [Document(**doc) for doc in documents_map.values()]
            
            # Log success
            latency_ms = int((time.time() - start_time) * 1000)
            audit_logger.log_operation(
                event_type="list_sources",
                role=role,
                results_count=len(documents),
                latency_ms=latency_ms,
                status="success"
            )
            
            return {
                "documents": documents,
                "count": len(documents)
            }
        
        except Exception as e:
            logger.error(f"list_sources error: {e}", exc_info=True)
            raise


# ============================================================================
# FastAPI Endpoints for MCP Tools
# ============================================================================

mcp_tools = MCPTools()
router = APIRouter()


@router.post("/tools/search_knowledge", response_model=SearchKnowledgeResponse)
async def api_search_knowledge(
    request: SearchKnowledgeRequest,
    role: str = Depends(verify_api_key),
    db: Session = Depends(get_db)
):
    """MCP Tool: search_knowledge endpoint"""
    try:
        result = await mcp_tools.search_knowledge(
            query=request.query,
            role=role,
            top_k=request.top_k,
            db=db
        )
        return SearchKnowledgeResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post("/tools/get_document_section", response_model=GetDocumentSectionResponse)
async def api_get_document_section(
    request: GetDocumentSectionRequest,
    role: str = Depends(verify_api_key),
    db: Session = Depends(get_db)
):
    """MCP Tool: get_document_section endpoint"""
    try:
        result = await mcp_tools.get_document_section(
            document_id=request.document_id,
            section_id=request.section_id,
            role=role,
            db=db
        )
        return GetDocumentSectionResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/tools/list_sources", response_model=ListSourcesResponse)
async def api_list_sources(
    role: str = Depends(verify_api_key),
    db: Session = Depends(get_db)
):
    """MCP Tool: list_sources endpoint"""
    try:
        result = await mcp_tools.list_sources(role=role, db=db)
        return ListSourcesResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))
