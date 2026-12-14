"""
Cross-Encoder Based Document Reranking Service
Implements reranking of retrieved documents using cross-encoder models for improved relevance
"""

import logging
from typing import List, Dict, Any, Tuple
import numpy as np
from sentence_transformers import CrossEncoder
from src.config.settings import settings

logger = logging.getLogger(__name__)


class RerankerService:
    """Service for reranking documents using cross-encoder models"""
    
    # Class-level cache for reranker model (singleton pattern)
    _model = None
    _model_name = None
    
    # Default reranker model for cross-encoding
    DEFAULT_RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    
    @classmethod
    def _get_model(cls, model_name: str = None) -> CrossEncoder:
        """
        Get or initialize the cross-encoder reranker model (singleton)
        
        Args:
            model_name: Optional model name to override default
            
        Returns:
            CrossEncoder model instance
        """
        model_to_use = model_name or cls.DEFAULT_RERANKER_MODEL
        
        if cls._model is None or cls._model_name != model_to_use:
            logger.info(f"Loading reranker model: {model_to_use}")
            try:
                cls._model = CrossEncoder(model_to_use)
                cls._model_name = model_to_use
                logger.info(f"✓ Reranker model loaded: {model_to_use}")
            except Exception as e:
                logger.error(f"✗ Failed to load reranker model: {e}", exc_info=True)
                raise
        
        return cls._model
    
    @staticmethod
    def rerank_documents(
        query: str,
        documents: List[Dict[str, Any]],
        top_k: int = None,
        model_name: str = None
    ) -> List[Dict[str, Any]]:
        """
        Rerank retrieved documents using cross-encoder model
        
        Args:
            query: Original user query
            documents: List of document chunks to rerank, each should contain:
                - chunk_id
                - content
                - section_title
                - document_prefix
                - version
                - Any other metadata fields
            top_k: Number of top results to return (default from settings)
            model_name: Optional custom reranker model name
            
        Returns:
            List of reranked documents with updated similarity scores, sorted by relevance
            Format: [
                {
                    "chunk_id": str,
                    "content": str,
                    "section_title": str,
                    "document_prefix": str,
                    "version": str,
                    "relevance_score": float (0-1),
                    "rank": int,
                    ... (other metadata fields)
                },
                ...
            ]
            
        Raises:
            ValueError: If documents or query is invalid
            Exception: If reranking fails
        """
        if not query or not query.strip():
            raise ValueError("Query cannot be empty")
        
        if not documents:
            logger.debug("No documents to rerank")
            return []
        
        top_k = top_k or settings.RERANK_TOP_K
        
        try:
            # Get reranker model
            model = RerankerService._get_model(model_name)
            
            # Prepare document pairs (query, document_content)
            doc_contents = [doc["content"] for doc in documents]
            
            # Create pairs: (query, document_content)
            pairs = [[query, doc_content] for doc_content in doc_contents]
            
            logger.debug(f"Reranking {len(documents)} documents for query: {query[:50]}...")
            
            # Get reranker scores
            scores = model.predict(pairs)
            
            # Normalize scores to 0-1 range if needed
            # CrossEncoder scores are typically already in a reasonable range
            # We'll convert to sigmoid-like scores for consistency
            relevance_scores = RerankerService._normalize_scores(scores)
            
            # Create result list with scores
            ranked_results = []
            for idx, (doc, score) in enumerate(zip(documents, relevance_scores)):
                result = doc.copy()
                result["relevance_score"] = float(score)
                result["rank"] = idx + 1
                ranked_results.append(result)
            
            # Sort by relevance score (descending)
            ranked_results.sort(key=lambda x: x["relevance_score"], reverse=True)
            
            # Update ranks after sorting
            for idx, result in enumerate(ranked_results):
                result["rank"] = idx + 1
            
            # Return top-k
            final_results = ranked_results[:top_k]
            
            logger.info(
                f"Reranked {len(documents)} documents to top {len(final_results)} "
                f"(avg score: {np.mean([r['relevance_score'] for r in final_results]):.3f})"
            )
            
            return final_results
        
        except Exception as e:
            logger.error(f"✗ Reranking failed: {e}", exc_info=True)
            raise
    
    @staticmethod
    def _normalize_scores(scores: np.ndarray) -> np.ndarray:
        """
        Normalize cross-encoder scores to 0-1 range
        
        Args:
            scores: Raw scores from cross-encoder model
            
        Returns:
            Normalized scores in 0-1 range
        """
        # Apply sigmoid function to convert scores to 0-1 range
        # CrossEncoder scores are typically in range [-∞, +∞]
        # Using sigmoid: 1 / (1 + e^(-x))
        normalized = 1 / (1 + np.exp(-scores))
        
        return normalized
    
    @staticmethod
    def rerank_with_filtering(
        query: str,
        documents: List[Dict[str, Any]],
        top_k: int = None,
        confidence_threshold: float = None,
        model_name: str = None
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Rerank documents and filter by confidence threshold
        
        Args:
            query: Original user query
            documents: List of document chunks to rerank
            top_k: Number of top results to return
            confidence_threshold: Minimum relevance score to include (default from settings)
            model_name: Optional custom reranker model name
            
        Returns:
            Tuple of (passed_documents, filtered_documents)
            - passed_documents: Documents above threshold, sorted by relevance
            - filtered_documents: Documents below threshold
        """
        confidence_threshold = confidence_threshold or settings.CONFIDENCE_THRESHOLD
        
        # Rerank all documents
        ranked = RerankerService.rerank_documents(
            query=query,
            documents=documents,
            top_k=len(documents),  # Get all for filtering
            model_name=model_name
        )
        
        # Filter by threshold
        passed = []
        filtered_out = []
        
        for doc in ranked:
            if doc["relevance_score"] >= confidence_threshold:
                passed.append(doc)
            else:
                filtered_out.append(doc)
        
        # Apply top_k to passed documents
        top_k = top_k or settings.RERANK_TOP_K
        passed = passed[:top_k]
        
        logger.info(
            f"Reranking with filtering: {len(passed)} passed threshold "
            f"({confidence_threshold}), {len(filtered_out)} filtered out"
        )
        
        return passed, filtered_out
    
    @staticmethod
    def batch_rerank_documents(
        query: str,
        documents_batches: List[List[Dict[str, Any]]],
        top_k: int = None,
        model_name: str = None
    ) -> List[Dict[str, Any]]:
        """
        Rerank documents from multiple batches (useful for processing large result sets)
        
        Args:
            query: Original user query
            documents_batches: List of document batches to rerank
            top_k: Number of top results to return
            model_name: Optional custom reranker model name
            
        Returns:
            Combined and reranked documents from all batches
        """
        # Flatten batches
        all_documents = []
        for batch in documents_batches:
            all_documents.extend(batch)
        
        # Rerank combined documents
        return RerankerService.rerank_documents(
            query=query,
            documents=all_documents,
            top_k=top_k,
            model_name=model_name
        )
    
    @staticmethod
    def get_model_info() -> Dict[str, Any]:
        """
        Get information about the reranker model
        
        Returns:
            Dictionary with model name, type, and other info
        """
        try:
            model = RerankerService._get_model()
            return {
                "model_name": RerankerService.DEFAULT_RERANKER_MODEL,
                "type": "cross-encoder",
                "framework": "sentence-transformers"
            }
        except Exception as e:
            logger.error(f"✗ Failed to get reranker model info: {e}")
            raise
