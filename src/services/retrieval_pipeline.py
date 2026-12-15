"""
Retrieval Pipeline with Reranking and Role-Based Filtering
Orchestrates semantic search, role-based filtering, and cross-encoder reranking
for improved document retrieval and relevance ranking
"""

import logging
import time
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session

from src.config.settings import settings
from src.services.embeddings import EmbeddingService
from src.services.retrieval import RetrievalService
from src.services.reranker import RerankerService
from src.db.vector_store import VectorStore

logger = logging.getLogger(__name__)


class RetrieverPipeline:
    """
    Orchestrates multi-stage retrieval pipeline with semantic search, filtering, and reranking
    
    Pipeline stages:
    1. Query embedding generation
    2. Semantic search (top-20 candidates)
    3. Role-based filtering
    4. Cross-encoder reranking
    5. Final result formatting with metadata
    """
    
    # Latency target: 1 second
    LATENCY_TARGET_MS = 1000
    
    def __init__(self, semantic_top_k: int = None, rerank_top_k: int = None):
        """
        Initialize retrieval pipeline
        
        Args:
            semantic_top_k: Number of candidates to retrieve from semantic search (default: 20)
            rerank_top_k: Number of final results to return (default: 5)
        """
        self.semantic_top_k = semantic_top_k or 20
        self.rerank_top_k = rerank_top_k or settings.RERANK_TOP_K
        
        logger.info(
            f"Initialized RetrieverPipeline "
            f"(semantic_top_k={self.semantic_top_k}, rerank_top_k={self.rerank_top_k})"
        )
    
    def retrieve(
        self,
        db: Session,
        query: str,
        role: str,
        use_reranking: bool = True
    ) -> Dict[str, Any]:
        """
        Execute full retrieval pipeline: semantic search + role filtering + reranking
        
        Args:
            db: Database session
            query: User query string
            role: User role for access control (e.g., "hr" or "finance")
            use_reranking: Whether to apply cross-encoder reranking (default: True)
            
        Returns:
            Dictionary with:
            - results: List of final ranked documents with metadata and scores
            - metadata: Pipeline execution metadata (timings, counts, etc.)
            - status: Pipeline execution status ("success" or "error")
            - error: Error message if status is "error"
            
        Example return:
            {
                "results": [
                    {
                        "chunk_id": "hr_policy_benefits_v1_0",
                        "content": "...",
                        "section_title": "Benefits",
                        "document_name": "hr_policy_benefits_v1",
                        "version": "1",
                        "relevance_score": 0.95,
                        "rank": 1,
                        "source": "semantic_search"
                    },
                    ...
                ],
                "metadata": {
                    "total_latency_ms": 850,
                    "stage_latencies": {
                        "query_embedding": 50,
                        "semantic_search": 200,
                        "filtering": 10,
                        "reranking": 500,
                        "formatting": 90
                    },
                    "counts": {
                        "semantic_candidates": 20,
                        "after_filtering": 20,
                        "final_results": 5
                    },
                    "query_length": 42,
                    "role": "hr"
                },
                "status": "success"
            }
        """
        start_time = time.time()
        stage_timings = {}
        counts = {
            "semantic_candidates": 0,
            "after_filtering": 0,
            "final_results": 0
        }
        
        try:
            # Stage 1: Query Embedding
            logger.debug(f"Stage 1: Generating query embedding for role '{role}'")
            embedding_start = time.time()
            
            if not query or not query.strip():
                raise ValueError("Query cannot be empty")
            
            query_embedding = EmbeddingService.generate_embedding(query)
            stage_timings["query_embedding"] = int((time.time() - embedding_start) * 1000)
            
            # Stage 2: Semantic Search (top-20 candidates)
            logger.debug(f"Stage 2: Semantic search for top {self.semantic_top_k} candidates")
            search_start = time.time()
            
            semantic_results = RetrievalService.search_by_embedding(
                db=db,
                embedding=query_embedding,
                role=role,
                top_k=self.semantic_top_k
            )
            
            stage_timings["semantic_search"] = int((time.time() - search_start) * 1000)
            counts["semantic_candidates"] = len(semantic_results)
            
            logger.info(f"Retrieved {len(semantic_results)} semantic candidates")
            
            # Stage 3: Role-Based Filtering (already done in search_by_embedding)
            logger.debug("Stage 3: Role-based filtering (already applied during search)")
            filter_start = time.time()
            
            # Verify role filtering is applied (double-check)
            expected_prefix = (settings.get_document_prefix(role) or "").rstrip("_")
            filtered_results = [
                result for result in semantic_results
                if (result.get("document_prefix") or "").rstrip("_") == expected_prefix
            ]
            
            stage_timings["filtering"] = int((time.time() - filter_start) * 1000)
            counts["after_filtering"] = len(filtered_results)
            
            logger.info(f"After role filtering: {len(filtered_results)} candidates")
            
            # Stage 4: Cross-Encoder Reranking
            logger.debug("Stage 4: Cross-encoder reranking")
            rerank_start = time.time()
            
            final_results = []
            if filtered_results:
                if use_reranking:
                    # Prepare documents for reranking
                    docs_for_reranking = [
                        {
                            "chunk_id": r["chunk_id"],
                            "content": r["content"],
                            "section_title": r.get("section_title", ""),
                            "document_prefix": r.get("document_prefix"),
                            "version": r.get("version"),
                            "original_similarity_score": r.get("similarity_score", 0),
                        }
                        for r in filtered_results
                    ]
                    
                    # Rerank documents
                    reranked = RerankerService.rerank_documents(
                        query=query,
                        documents=docs_for_reranking,
                        top_k=self.rerank_top_k
                    )
                    
                    final_results = reranked
                else:
                    # Without reranking, use semantic search scores
                    final_results = filtered_results[:self.rerank_top_k]
                    for idx, result in enumerate(final_results):
                        result["relevance_score"] = result.get("similarity_score", 0)
                        result["rank"] = idx + 1
            
            stage_timings["reranking"] = int((time.time() - rerank_start) * 1000)
            counts["final_results"] = len(final_results)
            
            top_score = f"{final_results[0]['relevance_score']:.3f}" if final_results else "N/A"
            logger.info(
                f"Final reranked results: {len(final_results)} "
                f"(top score: {top_score})"
            )
            
            # Stage 5: Format Results with Metadata
            logger.debug("Stage 5: Formatting results with metadata")
            format_start = time.time()
            
            formatted_results = self._format_results(final_results, role)
            
            stage_timings["formatting"] = int((time.time() - format_start) * 1000)
            
            # Calculate total latency
            total_latency_ms = int((time.time() - start_time) * 1000)
            
            # Log latency metrics
            logger.info(
                f"Pipeline latency: {total_latency_ms}ms "
                f"(target: {self.LATENCY_TARGET_MS}ms, "
                f"status: {'✓ OK' if total_latency_ms < self.LATENCY_TARGET_MS else '✗ EXCEEDED'})"
            )
            
            return {
                "results": formatted_results,
                "metadata": {
                    "total_latency_ms": total_latency_ms,
                    "stage_latencies": stage_timings,
                    "counts": counts,
                    "query_length": len(query),
                    "role": role,
                    "use_reranking": use_reranking,
                    "latency_target_ms": self.LATENCY_TARGET_MS,
                    "latency_ok": total_latency_ms < self.LATENCY_TARGET_MS
                },
                "status": "success"
            }
        
        except Exception as e:
            total_latency_ms = int((time.time() - start_time) * 1000)
            logger.error(f"✗ Pipeline retrieval failed: {e}", exc_info=True)
            
            return {
                "results": [],
                "metadata": {
                    "total_latency_ms": total_latency_ms,
                    "stage_latencies": stage_timings,
                    "counts": counts,
                    "query_length": len(query) if query else 0,
                    "role": role
                },
                "status": "error",
                "error": str(e)
            }
    
    def retrieve_and_filter(
        self,
        db: Session,
        query: str,
        role: str,
        confidence_threshold: float = None
    ) -> Dict[str, Any]:
        """
        Execute retrieval pipeline with confidence filtering
        
        Args:
            db: Database session
            query: User query string
            role: User role for access control
            confidence_threshold: Minimum relevance score threshold
            
        Returns:
            Same as retrieve() but with filtered results based on confidence threshold
        """
        result = self.retrieve(db=db, query=query, role=role, use_reranking=True)
        
        if result["status"] != "success":
            return result
        
        confidence_threshold = confidence_threshold or settings.CONFIDENCE_THRESHOLD
        
        # Filter results by confidence
        passed = [r for r in result["results"] if r["relevance_score"] >= confidence_threshold]
        filtered = [r for r in result["results"] if r["relevance_score"] < confidence_threshold]
        
        result["results"] = passed
        result["metadata"]["confidence_threshold"] = confidence_threshold
        result["metadata"]["confidence_filtered_count"] = len(filtered)
        
        return result
    
    @staticmethod
    def _format_results(
        results: List[Dict[str, Any]],
        role: str
    ) -> List[Dict[str, Any]]:
        """
        Format pipeline results with consistent metadata
        
        Args:
            results: Reranked results from pipeline
            role: User role
            
        Returns:
            Formatted results with standard metadata fields
        """
        formatted = []
        
        for result in results:
            formatted_result = {
                "chunk_id": result.get("chunk_id"),
                "content": result.get("content"),
                "section_title": result.get("section_title", ""),
                "document_prefix": result.get("document_prefix"),
                "version": result.get("version"),
                "relevance_score": float(result.get("relevance_score", 0)),
                "rank": result.get("rank", 0),
            }
            
            # Add any additional metadata fields
            for key, value in result.items():
                if key not in formatted_result:
                    formatted_result[key] = value
            
            formatted.append(formatted_result)
        
        return formatted
    
    def get_pipeline_config(self) -> Dict[str, Any]:
        """
        Get current pipeline configuration
        
        Returns:
            Dictionary with pipeline settings
        """
        return {
            "semantic_top_k": self.semantic_top_k,
            "rerank_top_k": self.rerank_top_k,
            "latency_target_ms": self.LATENCY_TARGET_MS,
            "confidence_threshold": settings.CONFIDENCE_THRESHOLD,
            "embedding_model": settings.EMBEDDING_MODEL,
            "reranker_model": RerankerService.DEFAULT_RERANKER_MODEL
        }


def create_retriever_pipeline(
    semantic_top_k: int = None,
    rerank_top_k: int = None
) -> RetrieverPipeline:
    """
    Factory function to create a configured RetrieverPipeline instance
    
    Args:
        semantic_top_k: Number of semantic search candidates (default: 20)
        rerank_top_k: Number of final results (default: 5)
        
    Returns:
        Configured RetrieverPipeline instance
    """
    return RetrieverPipeline(
        semantic_top_k=semantic_top_k,
        rerank_top_k=rerank_top_k
    )
