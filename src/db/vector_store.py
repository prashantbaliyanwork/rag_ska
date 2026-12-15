"""
Vector Store Operations and Retrieval
Handles embedding storage and similarity search using PostgreSQL pgvector
"""

import logging
from typing import List, Optional, Tuple, Dict, Any
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.config.settings import settings
from src.services.embeddings import EmbeddingService

logger = logging.getLogger(__name__)

class VectorStore:
    """Service for storing and retrieving embeddings from PostgreSQL pgvector"""
    
    @staticmethod
    def insert_chunk_with_embedding(
        db: Session,
        chunk_id: str,
        document_id: int,
        section_title: str,
        content: str,
        embedding: List[float],
        document_prefix: str,
        allowed_roles: List[str],
        version: str,
        metadata: Dict[str, Any] = None
    ) -> bool:
        """
        Insert a document chunk with its embedding into the vector store
        
        Args:
            db: Database session
            chunk_id: Unique identifier for the chunk
            document_id: Foreign key to documents table
            section_title: Title of the section
            content: Text content of the chunk
            embedding: Embedding vector (list of floats)
            document_prefix: Document role prefix (e.g., "hr" or "finance")
            allowed_roles: List of roles allowed to access this chunk
            version: Document version
            metadata: Optional metadata dictionary
            
        Returns:
            True if insertion successful, False otherwise
            
        Raises:
            ValueError: If embedding dimension is invalid
        """
        try:
            # Validate embedding
            if not EmbeddingService.validate_embedding_dimension(embedding):
                raise ValueError(f"Invalid embedding dimension for chunk {chunk_id}")
            
            # Convert embedding to string format for pgvector
            embedding_str = "[" + ",".join(str(x) for x in embedding) + "]"
            
            # Prepare insert query
            insert_query = text("""
                INSERT INTO document_chunks 
                (chunk_id, document_id, section_title, content, embedding, 
                 document_prefix, allowed_roles, version, is_active, metadata)
                VALUES 
                (:chunk_id, :document_id, :section_title, :content, CAST(:embedding AS vector),
                 :document_prefix, :allowed_roles, :version, TRUE, CAST(:metadata AS jsonb))
                ON CONFLICT (chunk_id) DO UPDATE SET
                    section_title = EXCLUDED.section_title,
                    content = EXCLUDED.content,
                    embedding = EXCLUDED.embedding,
                    version = EXCLUDED.version,
                    metadata = EXCLUDED.metadata,
                    is_active = TRUE
            """)
            
            db.execute(
                insert_query,
                {
                    "chunk_id": chunk_id,
                    "document_id": document_id,
                    "section_title": section_title,
                    "content": content,
                    "embedding": embedding_str,
                    "document_prefix": document_prefix,
                    "allowed_roles": allowed_roles,
                    "version": version,
                    "metadata": str(metadata or {})
                }
            )
            
            db.commit()
            logger.debug(f"Inserted chunk {chunk_id} with embedding")
            return True
        
        except Exception as e:
            logger.error(f"✗ Failed to insert chunk {chunk_id}: {e}", exc_info=True)
            db.rollback()
            raise
    
    @staticmethod
    def insert_chunks_batch(
        db: Session,
        chunks: List[Dict[str, Any]]
    ) -> int:
        """
        Insert multiple chunks with embeddings in batch
        
        Args:
            db: Database session
            chunks: List of chunk dictionaries with keys:
                - chunk_id
                - document_id
                - section_title
                - content
                - embedding
                - document_prefix
                - allowed_roles
                - version
                - metadata (optional)
                
        Returns:
            Number of chunks successfully inserted
            
        Raises:
            ValueError: If any chunk has invalid embedding dimension
        """
        if not chunks:
            raise ValueError("Cannot insert empty chunk list")
        
        try:
            inserted_count = 0
            
            for chunk in chunks:
                try:
                    VectorStore.insert_chunk_with_embedding(
                        db=db,
                        chunk_id=chunk["chunk_id"],
                        document_id=chunk["document_id"],
                        section_title=chunk.get("section_title", ""),
                        content=chunk["content"],
                        embedding=chunk["embedding"],
                        document_prefix=chunk["document_prefix"],
                        allowed_roles=chunk.get("allowed_roles", []),
                        version=chunk.get("version", "1"),
                        metadata=chunk.get("metadata", {})
                    )
                    inserted_count += 1
                except Exception as e:
                    logger.error(f"Failed to insert chunk {chunk.get('chunk_id')}: {e}")
                    db.rollback()
                    continue
            
            logger.info(f"✓ Inserted {inserted_count}/{len(chunks)} chunks")
            return inserted_count
        
        except Exception as e:
            logger.error(f"✗ Batch insertion failed: {e}", exc_info=True)
            raise
    
    @staticmethod
    def search_by_similarity(
        db: Session,
        query_embedding: List[float],
        top_k: int = None,
        document_prefix: Optional[str] = None,
        allowed_roles: Optional[List[str]] = None
    ) -> List[Tuple]:
        """
        Search for similar document chunks using pgvector similarity operator
        
        Args:
            db: Database session
            query_embedding: Query embedding vector
            top_k: Number of top results to return (default: from settings)
            document_prefix: Filter by document prefix (e.g., "hr" or "finance")
            allowed_roles: Filter by allowed roles (optional)
            
        Returns:
            List of tuples: (chunk_id, document_id, section_title, content, version, 
                            document_prefix, distance, similarity_score)
                            
        Raises:
            ValueError: If query embedding dimension is invalid
        """
        if not EmbeddingService.validate_embedding_dimension(query_embedding):
            raise ValueError("Invalid query embedding dimension")
        
        top_k = top_k or settings.RETRIEVAL_TOP_K
        
        try:
            # Convert embedding to string format for pgvector
            embedding_str = "[" + ",".join(str(x) for x in query_embedding) + "]"
            
            # Build dynamic query with proper SQLAlchemy parameter binding
            query_text = """
                SELECT 
                    chunk_id,
                    document_id,
                    section_title,
                    content,
                    version,
                    document_prefix,
                    embedding <-> CAST(:embedding AS vector) AS distance,
                    1 - (embedding <-> CAST(:embedding AS vector)) / 2 AS similarity_score
                FROM document_chunks
                WHERE is_active = TRUE
            """
            
            params = {
                "embedding": embedding_str,
                "top_k": top_k
            }
            
            # Add document_prefix filter if provided
            if document_prefix:
                query_text += " AND document_prefix = :document_prefix"
                params["document_prefix"] = document_prefix
            
            # Add allowed_roles filter if provided
            if allowed_roles:
                query_text += " AND allowed_roles && :allowed_roles"
                params["allowed_roles"] = allowed_roles
            
            # Order by distance and limit
            query_text += """
                ORDER BY distance ASC
                LIMIT :top_k
            """
            
            result = db.execute(text(query_text), params).fetchall()
            
            logger.debug(
                f"Found {len(result)} similar chunks "
                f"(prefix: {document_prefix}, roles: {allowed_roles})"
            )
            
            return result
        
        except Exception as e:
            logger.error(f"✗ Similarity search failed: {e}", exc_info=True)
            raise
    
    @staticmethod
    def search_by_similarity_with_role(
        db: Session,
        query_embedding: List[float],
        role: str,
        top_k: int = None
    ) -> List[Dict[str, Any]]:
        """
        Search for similar documents with automatic role-based filtering
        
        Args:
            db: Database session
            query_embedding: Query embedding vector
            role: User role (e.g., "hr" or "finance")
            top_k: Number of results to return
            
        Returns:
            List of dictionaries with chunk information and scores
        """
        # Get document prefix for the role (stored without trailing underscore, e.g. "hr")
        document_prefix = settings.get_document_prefix(role)
        
        if not document_prefix:
            raise ValueError(f"Unknown role: {role}")
        
        document_prefix = document_prefix.rstrip("_")
        
        # Search with role-based filtering
        results = VectorStore.search_by_similarity(
            db=db,
            query_embedding=query_embedding,
            top_k=top_k,
            document_prefix=document_prefix,
            allowed_roles=[role]
        )
        
        # Convert to dictionaries
        result_dicts = [
            {
                "chunk_id": r[0],
                "document_id": r[1],
                "section_title": r[2],
                "content": r[3],
                "version": r[4],
                "document_prefix": r[5],
                "distance": float(r[6]),
                "similarity_score": float(r[7])
            }
            for r in results
        ]
        
        return result_dicts
    
    @staticmethod
    def get_chunk_by_id(db: Session, chunk_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a specific chunk by ID
        
        Args:
            db: Database session
            chunk_id: Chunk identifier
            
        Returns:
            Chunk dictionary if found, None otherwise
        """
        try:
            query = text("""
                SELECT 
                    chunk_id,
                    document_id,
                    section_title,
                    content,
                    version,
                    document_prefix,
                    allowed_roles,
                    is_active,
                    metadata
                FROM document_chunks
                WHERE chunk_id = :chunk_id
            """)
            
            result = db.execute(query, {"chunk_id": chunk_id}).fetchone()
            
            if result:
                return {
                    "chunk_id": result[0],
                    "document_id": result[1],
                    "section_title": result[2],
                    "content": result[3],
                    "version": result[4],
                    "document_prefix": result[5],
                    "allowed_roles": result[6],
                    "is_active": result[7],
                    "metadata": result[8]
                }
            
            return None
        
        except Exception as e:
            logger.error(f"✗ Failed to retrieve chunk {chunk_id}: {e}", exc_info=True)
            raise
    
    @staticmethod
    def get_chunks_for_document(
        db: Session,
        document_id: int,
        is_active_only: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Retrieve all chunks for a document
        
        Args:
            db: Database session
            document_id: Document identifier
            is_active_only: If True, return only active chunks
            
        Returns:
            List of chunk dictionaries
        """
        try:
            query = text("""
                SELECT 
                    chunk_id,
                    document_id,
                    section_title,
                    content,
                    version,
                    document_prefix,
                    allowed_roles,
                    is_active,
                    metadata
                FROM document_chunks
                WHERE document_id = :document_id
            """)
            
            if is_active_only:
                query = text("""
                    SELECT 
                        chunk_id,
                        document_id,
                        section_title,
                        content,
                        version,
                        document_prefix,
                        allowed_roles,
                        is_active,
                        metadata
                    FROM document_chunks
                    WHERE document_id = :document_id AND is_active = TRUE
                """)
            
            results = db.execute(query, {"document_id": document_id}).fetchall()
            
            return [
                {
                    "chunk_id": r[0],
                    "document_id": r[1],
                    "section_title": r[2],
                    "content": r[3],
                    "version": r[4],
                    "document_prefix": r[5],
                    "allowed_roles": r[6],
                    "is_active": r[7],
                    "metadata": r[8]
                }
                for r in results
            ]
        
        except Exception as e:
            logger.error(
                f"✗ Failed to retrieve chunks for document {document_id}: {e}",
                exc_info=True
            )
            raise
    
    @staticmethod
    def delete_chunks_for_document(db: Session, document_id: int) -> int:
        """
        Delete all chunks for a document (hard delete)
        
        Args:
            db: Database session
            document_id: Document identifier
            
        Returns:
            Number of chunks deleted
        """
        try:
            query = text("""
                DELETE FROM document_chunks
                WHERE document_id = :document_id
            """)
            
            result = db.execute(query, {"document_id": document_id})
            db.commit()
            
            deleted_count = result.rowcount
            logger.info(f"Deleted {deleted_count} chunks for document {document_id}")
            
            return deleted_count
        
        except Exception as e:
            logger.error(f"✗ Failed to delete chunks for document {document_id}: {e}")
            db.rollback()
            raise
    
    @staticmethod
    def mark_chunks_inactive_for_document(db: Session, document_id: int) -> int:
        """
        Mark all chunks for a document as inactive (soft delete)
        
        Args:
            db: Database session
            document_id: Document identifier
            
        Returns:
            Number of chunks marked inactive
        """
        try:
            query = text("""
                UPDATE document_chunks
                SET is_active = FALSE
                WHERE document_id = :document_id AND is_active = TRUE
            """)
            
            result = db.execute(query, {"document_id": document_id})
            db.commit()
            
            updated_count = result.rowcount
            logger.info(f"Marked {updated_count} chunks inactive for document {document_id}")
            
            return updated_count
        
        except Exception as e:
            logger.error(
                f"✗ Failed to mark chunks inactive for document {document_id}: {e}"
            )
            db.rollback()
            raise
    
    @staticmethod
    def get_chunks_for_role(
        db: Session,
        role: str,
        is_active_only: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Retrieve all chunks accessible by a specific role
        
        Args:
            db: Database session
            role: User role (e.g., "hr" or "finance")
            is_active_only: If True, return only active chunks
            
        Returns:
            List of chunk dictionaries with full metadata
        """
        try:
            # Get document prefix for the role (stored without trailing underscore, e.g. "hr")
            document_prefix = settings.get_document_prefix(role)
            
            if not document_prefix:
                raise ValueError(f"Unknown role: {role}")
            
            document_prefix = document_prefix.rstrip("_")
            
            query = text("""
                SELECT 
                    chunk_id,
                    document_id,
                    section_title,
                    content,
                    version,
                    document_prefix,
                    allowed_roles,
                    is_active,
                    metadata
                FROM document_chunks
                WHERE document_prefix = :document_prefix
            """)
            
            if is_active_only:
                query = text("""
                    SELECT 
                        chunk_id,
                        document_id,
                        section_title,
                        content,
                        version,
                        document_prefix,
                        allowed_roles,
                        is_active,
                        metadata
                    FROM document_chunks
                    WHERE document_prefix = :document_prefix AND is_active = TRUE
                """)
            
            results = db.execute(query, {"document_prefix": document_prefix}).fetchall()
            
            return [
                {
                    "chunk_id": r[0],
                    "document_id": r[1],
                    "section_title": r[2],
                    "content": r[3],
                    "version": r[4],
                    "document_prefix": r[5],
                    "allowed_roles": r[6],
                    "is_active": r[7],
                    "metadata": r[8],
                    "document_name": r[0].rsplit("_", 1)[0] if "_" in r[0] else r[0]  # Extract document name from chunk_id
                }
                for r in results
            ]
        
        except Exception as e:
            logger.error(f"✗ Failed to retrieve chunks for role {role}: {e}", exc_info=True)
            raise
    
    @staticmethod
    def get_chunk_statistics(db: Session) -> Dict[str, Any]:
        """
        Get statistics about chunks in the vector store
        
        Args:
            db: Database session
            
        Returns:
            Dictionary with statistics
        """
        try:
            query = text("""
                SELECT 
                    COUNT(*) as total_chunks,
                    COUNT(CASE WHEN is_active THEN 1 END) as active_chunks,
                    COUNT(DISTINCT document_prefix) as unique_prefixes,
                    COUNT(DISTINCT version) as unique_versions,
                    AVG(LENGTH(content)) as avg_content_length,
                    MIN(LENGTH(content)) as min_content_length,
                    MAX(LENGTH(content)) as max_content_length
                FROM document_chunks
            """)
            
            result = db.execute(query).fetchone()
            
            if result:
                return {
                    "total_chunks": result[0],
                    "active_chunks": result[1],
                    "unique_prefixes": result[2],
                    "unique_versions": result[3],
                    "avg_content_length": float(result[4]) if result[4] else 0,
                    "min_content_length": result[5] or 0,
                    "max_content_length": result[6] or 0
                }
            
            return {
                "total_chunks": 0,
                "active_chunks": 0,
                "unique_prefixes": 0,
                "unique_versions": 0,
                "avg_content_length": 0,
                "min_content_length": 0,
                "max_content_length": 0
            }
        
        except Exception as e:
            logger.error(f"✗ Failed to get chunk statistics: {e}", exc_info=True)
            raise
