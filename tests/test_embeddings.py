"""
Unit tests for Embedding Service
Tests embedding generation, dimension validation, and batch processing
"""

import pytest
import numpy as np
from src.services.embeddings import EmbeddingService
from src.config.settings import settings


class TestEmbeddingGeneration:
    """Test embedding generation functionality"""
    
    def test_generate_single_embedding(self):
        """Test generating embedding for a single text"""
        text = "What is the company's remote work policy?"
        
        embedding = EmbeddingService.generate_embedding(text)
        
        assert isinstance(embedding, list)
        assert len(embedding) == settings.EMBEDDING_DIMENSION
        assert all(isinstance(x, (int, float)) for x in embedding)
    
    def test_generate_embedding_dimension_384(self):
        """Test that embedding dimension is correct (384 for all-MiniLM-L6-v2)"""
        text = "Sample text for embedding"
        
        embedding = EmbeddingService.generate_embedding(text)
        
        assert len(embedding) == 384, f"Expected 384 dimensions, got {len(embedding)}"
    
    def test_generate_embedding_different_texts_different_vectors(self):
        """Test that different texts produce different embeddings"""
        text1 = "What is the HR policy?"
        text2 = "What is the finance policy?"
        
        embedding1 = EmbeddingService.generate_embedding(text1)
        embedding2 = EmbeddingService.generate_embedding(text2)
        
        # Vectors should be different
        assert embedding1 != embedding2
        
        # Calculate cosine similarity
        dot_product = sum(a * b for a, b in zip(embedding1, embedding2))
        norm1 = sum(a ** 2 for a in embedding1) ** 0.5
        norm2 = sum(b ** 2 for b in embedding2) ** 0.5
        cosine_sim = dot_product / (norm1 * norm2)
        
        # Cosine similarity should be < 1 (not identical)
        assert cosine_sim < 1.0
    
    def test_generate_embedding_similar_texts_similar_vectors(self):
        """Test that similar texts produce similar embeddings"""
        text1 = "What is the remote work policy?"
        text2 = "What is the work from home policy?"
        
        embedding1 = EmbeddingService.generate_embedding(text1)
        embedding2 = EmbeddingService.generate_embedding(text2)
        
        # Calculate cosine similarity
        dot_product = sum(a * b for a, b in zip(embedding1, embedding2))
        norm1 = sum(a ** 2 for a in embedding1) ** 0.5
        norm2 = sum(b ** 2 for b in embedding2) ** 0.5
        cosine_sim = dot_product / (norm1 * norm2)
        
        # Similar texts should have high cosine similarity (> 0.5)
        assert cosine_sim > 0.5
    
    def test_generate_embedding_empty_text_raises_error(self):
        """Test that empty text raises ValueError"""
        with pytest.raises(ValueError):
            EmbeddingService.generate_embedding("")
    
    def test_generate_embedding_whitespace_only_raises_error(self):
        """Test that whitespace-only text raises ValueError"""
        with pytest.raises(ValueError):
            EmbeddingService.generate_embedding("   ")
    
    def test_generate_embedding_unicode_text(self):
        """Test generating embedding for unicode text"""
        text = "Ελληνικά κείμενο (Greek) and 中文 (Chinese) text"
        
        embedding = EmbeddingService.generate_embedding(text)
        
        assert len(embedding) == settings.EMBEDDING_DIMENSION
        assert all(isinstance(x, (int, float)) for x in embedding)
    
    def test_generate_embedding_long_text(self):
        """Test generating embedding for very long text"""
        text = " ".join(["word"] * 1000)  # 1000 words
        
        embedding = EmbeddingService.generate_embedding(text)
        
        assert len(embedding) == settings.EMBEDDING_DIMENSION
    
    def test_generate_embedding_special_characters(self):
        """Test generating embedding for text with special characters"""
        text = "Special chars: !@#$%^&*()_+-=[]{}|;:',.<>?/~`"
        
        embedding = EmbeddingService.generate_embedding(text)
        
        assert len(embedding) == settings.EMBEDDING_DIMENSION


class TestBatchEmbedding:
    """Test batch embedding generation"""
    
    def test_generate_embeddings_batch(self):
        """Test generating embeddings for multiple texts"""
        texts = [
            "What is the HR policy?",
            "What is the finance policy?",
            "What is the vacation policy?"
        ]
        
        embeddings = EmbeddingService.generate_embeddings_batch(texts)
        
        assert len(embeddings) == len(texts)
        assert all(len(emb) == settings.EMBEDDING_DIMENSION for emb in embeddings)
    
    def test_generate_embeddings_batch_large_batch(self):
        """Test batch generation with many texts"""
        texts = [f"Document chunk {i}: Sample text for embedding generation" for i in range(100)]
        
        embeddings = EmbeddingService.generate_embeddings_batch(texts, batch_size=32)
        
        assert len(embeddings) == len(texts)
        assert all(len(emb) == settings.EMBEDDING_DIMENSION for emb in embeddings)
    
    def test_generate_embeddings_batch_different_batch_sizes(self):
        """Test that different batch sizes produce same results"""
        texts = [f"Text {i}" for i in range(50)]
        
        embeddings_bs16 = EmbeddingService.generate_embeddings_batch(texts, batch_size=16)
        embeddings_bs32 = EmbeddingService.generate_embeddings_batch(texts, batch_size=32)
        
        # Results should be identical regardless of batch size
        assert len(embeddings_bs16) == len(embeddings_bs32)
        
        # Compare embeddings (allow small floating point differences)
        for emb1, emb2 in zip(embeddings_bs16, embeddings_bs32):
            for v1, v2 in zip(emb1, emb2):
                assert abs(v1 - v2) < 1e-5
    
    def test_generate_embeddings_batch_empty_list_raises_error(self):
        """Test that empty list raises ValueError"""
        with pytest.raises(ValueError):
            EmbeddingService.generate_embeddings_batch([])
    
    def test_generate_embeddings_batch_contains_empty_text_raises_error(self):
        """Test that batch with empty text raises ValueError"""
        texts = ["Valid text", "", "Another valid text"]
        
        with pytest.raises(ValueError):
            EmbeddingService.generate_embeddings_batch(texts)
    
    def test_generate_embeddings_batch_mixed_content(self):
        """Test batch with various text types"""
        texts = [
            "Short text",
            "Medium length text with more content and details",
            "A very long text. " * 50,  # Long text
            "Unicode: Ελληνικά, 中文, العربية",
            "Special: !@#$%^&*()"
        ]
        
        embeddings = EmbeddingService.generate_embeddings_batch(texts)
        
        assert len(embeddings) == len(texts)
        assert all(len(emb) == settings.EMBEDDING_DIMENSION for emb in embeddings)


class TestEmbeddingValidation:
    """Test embedding dimension validation"""
    
    def test_validate_embedding_dimension_valid(self):
        """Test validation of correct embedding dimension"""
        embedding = [0.1] * settings.EMBEDDING_DIMENSION
        
        is_valid = EmbeddingService.validate_embedding_dimension(embedding)
        
        assert is_valid is True
    
    def test_validate_embedding_dimension_invalid_size(self):
        """Test validation fails for wrong dimension"""
        embedding = [0.1] * 100  # Wrong dimension
        
        is_valid = EmbeddingService.validate_embedding_dimension(embedding)
        
        assert is_valid is False
    
    def test_validate_embedding_dimension_as_numpy_array(self):
        """Test validation works with numpy arrays"""
        embedding = np.array([0.1] * settings.EMBEDDING_DIMENSION)
        
        is_valid = EmbeddingService.validate_embedding_dimension(embedding)
        
        assert is_valid is True
    
    def test_validate_embedding_dimension_invalid_type(self):
        """Test validation fails for invalid types"""
        is_valid = EmbeddingService.validate_embedding_dimension("not a list")
        
        assert is_valid is False
    
    def test_validate_embedding_dimension_none(self):
        """Test validation fails for None"""
        is_valid = EmbeddingService.validate_embedding_dimension(None)
        
        assert is_valid is False


class TestEmbeddingConfiguration:
    """Test embedding configuration and metadata"""
    
    def test_get_embedding_dimension(self):
        """Test retrieving embedding dimension from configuration"""
        dimension = EmbeddingService.get_embedding_dimension()
        
        assert dimension == settings.EMBEDDING_DIMENSION
        assert dimension == 384  # For all-MiniLM-L6-v2
    
    def test_get_embedding_version(self):
        """Test retrieving embedding version"""
        version = EmbeddingService.get_embedding_version()
        
        assert isinstance(version, str)
        assert version == settings.EMBEDDING_VERSION
    
    def test_get_model_info(self):
        """Test retrieving model information"""
        info = EmbeddingService.get_model_info()
        
        assert "model_name" in info
        assert "dimension" in info
        assert "version" in info
        assert "type" in info
        
        assert info["dimension"] == 384
        assert info["type"] == "sentence-transformers"
        assert "all-MiniLM-L6-v2" in info["model_name"]


class TestEmbeddingStability:
    """Test embedding generation stability"""
    
    def test_embedding_consistency_same_text(self):
        """Test that same text generates same embedding"""
        text = "Consistency test for embedding generation"
        
        embedding1 = EmbeddingService.generate_embedding(text)
        embedding2 = EmbeddingService.generate_embedding(text)
        
        # Embeddings should be identical for same text
        assert embedding1 == embedding2
    
    def test_embedding_model_caching(self):
        """Test that model is properly cached (singleton pattern)"""
        # Generate multiple embeddings
        text1 = "First embedding"
        text2 = "Second embedding"
        
        embedding1 = EmbeddingService.generate_embedding(text1)
        embedding2 = EmbeddingService.generate_embedding(text2)
        
        # Both should work correctly
        assert len(embedding1) == settings.EMBEDDING_DIMENSION
        assert len(embedding2) == settings.EMBEDDING_DIMENSION
        
        # Model should be cached
        assert EmbeddingService._model is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
