"""
Embedding Generation and Management Service
Handles embedding generation using sentence-transformers and manages embedding versioning
"""

import logging
from typing import List, Optional, Tuple
import numpy as np
from sentence_transformers import SentenceTransformer
from src.config.settings import settings

logger = logging.getLogger(__name__)

class EmbeddingService:
    """Service for generating and managing embeddings"""
    
    # Class-level cache for model (singleton pattern)
    _model = None
    _model_name = None
    
    @classmethod
    def _get_model(cls) -> SentenceTransformer:
        """Get or initialize the embedding model (singleton)"""
        if cls._model is None or cls._model_name != settings.EMBEDDING_MODEL:
            logger.info(f"Loading embedding model: {settings.EMBEDDING_MODEL}")
            try:
                cls._model = SentenceTransformer(settings.EMBEDDING_MODEL)
                cls._model_name = settings.EMBEDDING_MODEL
                logger.info(
                    f"✓ Model loaded: {settings.EMBEDDING_MODEL} "
                    f"(dimensions: {cls._model.get_sentence_embedding_dimension()})"
                )
            except Exception as e:
                logger.error(f"✗ Failed to load embedding model: {e}", exc_info=True)
                raise
        
        return cls._model
    
    @staticmethod
    def generate_embedding(text: str) -> List[float]:
        """
        Generate embedding for a single text chunk
        
        Args:
            text: Text to embed
            
        Returns:
            List of floats representing the embedding vector
            
        Raises:
            ValueError: If text is empty or embedding generation fails
        """
        if not text or not text.strip():
            raise ValueError("Cannot generate embedding for empty text")
        
        try:
            model = EmbeddingService._get_model()
            
            # Generate embedding
            embedding = model.encode(text, convert_to_numpy=True)
            
            # Verify dimension
            if len(embedding) != settings.EMBEDDING_DIMENSION:
                raise ValueError(
                    f"Embedding dimension mismatch: expected {settings.EMBEDDING_DIMENSION}, "
                    f"got {len(embedding)}"
                )
            
            # Convert to list of floats
            embedding_list = embedding.astype(np.float32).tolist()
            
            logger.debug(f"Generated embedding for text (length: {len(text)} chars)")
            
            return embedding_list
        
        except Exception as e:
            logger.error(f"✗ Failed to generate embedding: {e}", exc_info=True)
            raise
    
    @staticmethod
    def generate_embeddings_batch(texts: List[str], batch_size: int = 32) -> List[List[float]]:
        """
        Generate embeddings for multiple text chunks in batches (efficient)
        
        Args:
            texts: List of text strings to embed
            batch_size: Number of texts to process in each batch
            
        Returns:
            List of embedding vectors
            
        Raises:
            ValueError: If texts list is empty or contains empty strings
        """
        if not texts:
            raise ValueError("Cannot generate embeddings for empty list")
        
        # Validate texts
        for i, text in enumerate(texts):
            if not text or not text.strip():
                raise ValueError(f"Text at index {i} is empty")
        
        try:
            model = EmbeddingService._get_model()
            
            logger.info(f"Generating embeddings for {len(texts)} texts in batches of {batch_size}")
            
            # Encode all texts at once (batch processing is handled internally)
            embeddings = model.encode(
                texts,
                batch_size=batch_size,
                convert_to_numpy=True,
                show_progress_bar=True
            )
            
            # Verify dimensions
            if len(embeddings) != len(texts):
                raise ValueError(
                    f"Embedding count mismatch: expected {len(texts)}, got {len(embeddings)}"
                )
            
            if embeddings.shape[1] != settings.EMBEDDING_DIMENSION:
                raise ValueError(
                    f"Embedding dimension mismatch: expected {settings.EMBEDDING_DIMENSION}, "
                    f"got {embeddings.shape[1]}"
                )
            
            # Convert to list of float lists
            embeddings_list = [emb.astype(np.float32).tolist() for emb in embeddings]
            
            logger.info(f"✓ Generated {len(embeddings_list)} embeddings")
            
            return embeddings_list
        
        except Exception as e:
            logger.error(f"✗ Failed to generate batch embeddings: {e}", exc_info=True)
            raise
    
    @staticmethod
    def get_embedding_dimension() -> int:
        """
        Get the embedding dimension from the model
        
        Returns:
            Embedding dimension (e.g., 384 for all-MiniLM-L6-v2)
        """
        try:
            model = EmbeddingService._get_model()
            dimension = model.get_sentence_embedding_dimension()
            logger.debug(f"Embedding dimension: {dimension}")
            return dimension
        except Exception as e:
            logger.error(f"✗ Failed to get embedding dimension: {e}")
            raise
    
    @staticmethod
    def validate_embedding_dimension(embedding: List[float]) -> bool:
        """
        Validate that an embedding has the correct dimension
        
        Args:
            embedding: Embedding vector to validate
            
        Returns:
            True if valid, False otherwise
        """
        if not isinstance(embedding, (list, np.ndarray)):
            logger.warning(f"Invalid embedding type: {type(embedding)}")
            return False
        
        if len(embedding) != settings.EMBEDDING_DIMENSION:
            logger.warning(
                f"Invalid embedding dimension: expected {settings.EMBEDDING_DIMENSION}, "
                f"got {len(embedding)}"
            )
            return False
        
        return True
    
    @staticmethod
    def get_embedding_version() -> str:
        """
        Get the current embedding version from configuration
        
        Returns:
            Embedding version string (e.g., "1" or "1.0")
        """
        return settings.EMBEDDING_VERSION
    
    @staticmethod
    def get_model_info() -> dict:
        """
        Get information about the embedding model
        
        Returns:
            Dictionary with model name, dimension, and version
        """
        try:
            model = EmbeddingService._get_model()
            return {
                "model_name": settings.EMBEDDING_MODEL,
                "dimension": model.get_sentence_embedding_dimension(),
                "version": settings.EMBEDDING_VERSION,
                "type": "sentence-transformers"
            }
        except Exception as e:
            logger.error(f"✗ Failed to get model info: {e}")
            raise


# Utility function for compatibility
def get_embedding_service() -> type:
    """Return the EmbeddingService class for dependency injection"""
    return EmbeddingService
