"""
Document Retrieval Service
Handles semantic search with version management and role-based filtering using pgvector
Integrates with retrieval pipeline for multi-stage retrieval with reranking
"""

import logging
from typing import List, Optional, Dict, Any
from sqlalchemy import text

from src.config.settings import settings
from src.db.vector_store import VectorStore
from src.services.embeddings import EmbeddingService

logger = logging.getLogger(__name__)

class RetrievalService:
    """Service for retrieving documents with versioning, semantic search, and access control"""
    
    @staticmethod
    def get_active_chunks_for_role(db, role: str, limit: int = None) -> List:
        """Get all active chunks accessible by role (latest versions only)"""
        limit = limit or settings.RETRIEVAL_TOP_K
        
        query = text("""
            SELECT 
                chunk_id,
                document_id,
                section_title,
                content,
                version,
                document_prefix
            FROM document_chunks
            WHERE 
                is_active = TRUE
                AND document_prefix = :role_prefix
                AND :role = ANY(allowed_roles)
            LIMIT :limit
        """)
        
        role_prefix = settings.get_document_prefix(role)
        
        result = db.execute(
            query,
            {
                "role_prefix": role_prefix,
                "role": role,
                "limit": limit
            }
        ).fetchall()
        
        return result
    
    @staticmethod
    def search_by_query(
        db,
        query: str,
        role: str,
        top_k: int = None
    ) -> List[Dict[str, Any]]:
        """
        Search for similar documents using semantic similarity via embedding
        
        Args:
            db: Database session
            query: User query string
            role: User role for access control
            top_k: Number of results to return
            
        Returns:
            List of relevant chunks with metadata and similarity scores
        """
        try:
            # Generate embedding for query
            query_embedding = EmbeddingService.generate_embedding(query)
            
            # Search using vector similarity with role-based filtering
            results = VectorStore.search_by_similarity_with_role(
                db=db,
                query_embedding=query_embedding,
                role=role,
                top_k=top_k
            )
            
            logger.info(f"Retrieved {len(results)} results for query from role '{role}'")
            
            return results
        
        except Exception as e:
            logger.error(f"✗ Query search failed: {e}", exc_info=True)
            raise
    
    @staticmethod
    def search_by_embedding(
        db,
        embedding: List[float],
        role: str,
        top_k: int = None
    ) -> List[Dict[str, Any]]:
        """
        Search for similar documents using pgvector with embedding vector
        Returns only active chunks from latest versions accessible by role
        
        Args:
            db: Database session
            embedding: Pre-computed embedding vector
            role: User role for access control
            top_k: Number of results to return
            
        Returns:
            List of relevant chunks with metadata and similarity scores
        """
        try:
            # Validate embedding dimension
            if not EmbeddingService.validate_embedding_dimension(embedding):
                raise ValueError("Invalid embedding dimension")
            
            # Search using vector similarity with role-based filtering
            results = VectorStore.search_by_similarity_with_role(
                db=db,
                query_embedding=embedding,
                role=role,
                top_k=top_k
            )
            
            logger.debug(f"Retrieved {len(results)} results using embedding")
            
            return results
        
        except Exception as e:
            logger.error(f"✗ Embedding search failed: {e}", exc_info=True)
            raise
    
    @staticmethod
    def get_latest_version_of_document(db, base_name: str, role: str) -> Optional:
        """Get highest version number for a document base name"""
        query = text("""
            SELECT 
                chunk_id,
                version,
                is_active
            FROM document_chunks
            WHERE 
                document_prefix = :role_prefix
                AND :role = ANY(allowed_roles)
                AND chunk_id LIKE :pattern
            ORDER BY version DESC
            LIMIT 1
        """)
        
        role_prefix = settings.get_document_prefix(role)
        
        result = db.execute(
            query,
            {
                "role_prefix": role_prefix,
                "role": role,
                "pattern": f"{base_name}_%"
            }
        ).fetchone()
        
        return result
    
    @staticmethod
    def mark_old_versions_inactive(db, base_name: str):
        """Mark all old versions of a document as inactive (keep only latest active)"""
        # This is called when ingesting a new version
        query = text("""
            UPDATE document_chunks
            SET is_active = FALSE
            WHERE 
                chunk_id LIKE :pattern
                AND is_active = TRUE
        """)
        
        db.execute(
            query,
            {"pattern": f"{base_name}_%"}
        )
        db.commit()
        
        logger.info(f"Marked old versions of {base_name} as inactive")
    
    @staticmethod
    def get_retrievable_chunks_count(db, role: str) -> int:
        """Get count of retrievable chunks for a role"""
        try:
            role_prefix = settings.get_document_prefix(role)
            
            query = text("""
                SELECT COUNT(*) FROM document_chunks
                WHERE 
                    is_active = TRUE
                    AND document_prefix = :role_prefix
                    AND :role = ANY(allowed_roles)
            """)
            
            result = db.execute(
                query,
                {
                    "role_prefix": role_prefix,
                    "role": role
                }
            ).scalar()
            
            return result or 0
        
        except Exception as e:
            logger.error(f"✗ Failed to count chunks for role {role}: {e}")
            return 0


class RetrieverPipelineIntegration:
    """
    Integration layer for the retrieval pipeline
    Provides convenient methods to access the full retrieval pipeline with reranking
    """
    
    @staticmethod
    def retrieve_with_pipeline(
        db,
        query: str,
        role: str,
        use_reranking: bool = True,
        confidence_threshold: float = None
    ) -> Dict[str, Any]:
        """
        Execute full retrieval pipeline with semantic search, role filtering, and reranking
        
        Args:
            db: Database session
            query: User query string
            role: User role for access control
            use_reranking: Whether to apply cross-encoder reranking
            confidence_threshold: Optional confidence threshold for filtering
            
        Returns:
            Dictionary with results, metadata, and status
        """
        from src.services.retrieval_pipeline import RetrieverPipeline
        
        try:
            pipeline = RetrieverPipeline()
            
            if confidence_threshold:
                return pipeline.retrieve_and_filter(
                    db=db,
                    query=query,
                    role=role,
                    confidence_threshold=confidence_threshold
                )
            else:
                return pipeline.retrieve(
                    db=db,
                    query=query,
                    role=role,
                    use_reranking=use_reranking
                )
        
        except Exception as e:
            logger.error(f"✗ Pipeline retrieval failed: {e}", exc_info=True)
            return {
                "results": [],
                "metadata": {
                    "query_length": len(query) if query else 0,
                    "role": role
                },
                "status": "error",
                "error": str(e)
            }
    
    @staticmethod
    def retrieve_semantic_only(
        db,
        query: str,
        role: str,
        top_k: int = None
    ) -> Dict[str, Any]:
        """
        Execute semantic search without reranking
        
        Args:
            db: Database session
            query: User query string
            role: User role for access control
            top_k: Number of results to return
            
        Returns:
            Dictionary with semantic search results
        """
        from src.services.retrieval_pipeline import RetrieverPipeline
        
        try:
            pipeline = RetrieverPipeline(semantic_top_k=top_k or 20)
            
            return pipeline.retrieve(
                db=db,
                query=query,
                role=role,
                use_reranking=False
            )
        
        except Exception as e:
            logger.error(f"✗ Semantic retrieval failed: {e}", exc_info=True)
            return {
                "results": [],
                "status": "error",
                "error": str(e)
            }
