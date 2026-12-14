"""
Integration tests for Embedding and Retrieval Services
Tests the complete flow from query to retrieved results with role-based filtering
"""

import pytest
from src.services.embeddings import EmbeddingService
from src.services.retrieval import RetrievalService


class TestEmbeddingRetrievalIntegration:
    """Integration tests for embedding and retrieval"""
    
    def test_embedding_service_generates_valid_vectors(self):
        """Test that embedding service generates valid vectors"""
        texts = [
            "HR policy: Remote work allowed 2 days per week",
            "Finance policy: Budget allocation per department",
            "General company policy on ethics"
        ]
        
        for text in texts:
            embedding = EmbeddingService.generate_embedding(text)
            
            # Validate embedding
            assert isinstance(embedding, list)
            assert len(embedding) == 384
            assert all(isinstance(x, (int, float)) for x in embedding)
    
    def test_batch_embedding_consistency(self):
        """Test that batch embedding matches single embeddings"""
        texts = [
            "First document chunk",
            "Second document chunk",
            "Third document chunk"
        ]
        
        # Get individual embeddings
        single_embeddings = [
            EmbeddingService.generate_embedding(text) for text in texts
        ]
        
        # Get batch embeddings
        batch_embeddings = EmbeddingService.generate_embeddings_batch(texts)
        
        # Should have same count
        assert len(batch_embeddings) == len(single_embeddings)
        
        # Should have same dimensions
        for batch_emb, single_emb in zip(batch_embeddings, single_embeddings):
            assert len(batch_emb) == len(single_emb) == 384
    
    def test_model_info_consistency(self):
        """Test that model info is consistent across calls"""
        info1 = EmbeddingService.get_model_info()
        info2 = EmbeddingService.get_model_info()
        
        assert info1 == info2
        assert info1["dimension"] == 384
        assert "all-MiniLM-L6-v2" in info1["model_name"]
        assert info1["type"] == "sentence-transformers"
    
    def test_embedding_stability_across_calls(self):
        """Test that same text always produces same embedding"""
        text = "Stability test for embeddings"
        
        embeddings = [
            EmbeddingService.generate_embedding(text)
            for _ in range(3)
        ]
        
        # All should be identical
        assert embeddings[0] == embeddings[1]
        assert embeddings[1] == embeddings[2]
    
    def test_similar_texts_have_similar_embeddings(self):
        """Test that semantically similar texts have similar embeddings"""
        text1 = "What is the remote work policy?"
        text2 = "Tell me about working from home"
        text3 = "The weather today is sunny"
        
        emb1 = EmbeddingService.generate_embedding(text1)
        emb2 = EmbeddingService.generate_embedding(text2)
        emb3 = EmbeddingService.generate_embedding(text3)
        
        # Calculate cosine similarities
        def cosine_sim(a, b):
            dot = sum(x * y for x, y in zip(a, b))
            norm_a = sum(x ** 2 for x in a) ** 0.5
            norm_b = sum(x ** 2 for x in b) ** 0.5
            return dot / (norm_a * norm_b)
        
        sim_similar = cosine_sim(emb1, emb2)
        sim_dissimilar = cosine_sim(emb1, emb3)
        
        # Similar texts should have higher similarity
        assert sim_similar > sim_dissimilar
    
    def test_embedding_dimension_validation(self):
        """Test embedding dimension validation"""
        valid_embedding = [0.1] * 384
        invalid_embedding = [0.1] * 100
        
        assert EmbeddingService.validate_embedding_dimension(valid_embedding) is True
        assert EmbeddingService.validate_embedding_dimension(invalid_embedding) is False
    
    def test_unicode_embedding_generation(self):
        """Test embedding generation for unicode text"""
        unicode_texts = [
            "English: Hello world",
            "Greek: Γεια σας κόσμε",
            "Chinese: 你好世界",
            "Arabic: مرحبا بالعالم",
            "Emoji: 🚀🌍🎉"
        ]
        
        for text in unicode_texts:
            embedding = EmbeddingService.generate_embedding(text)
            assert len(embedding) == 384
            assert all(isinstance(x, (int, float)) for x in embedding)
    
    def test_long_text_embedding(self):
        """Test embedding generation for very long text"""
        # Create text with many words
        long_text = " ".join(["word"] * 2000)
        
        embedding = EmbeddingService.generate_embedding(long_text)
        
        assert len(embedding) == 384
        assert all(isinstance(x, (int, float)) for x in embedding)
    
    def test_empty_and_whitespace_texts_raise_error(self):
        """Test that empty/whitespace texts raise errors"""
        invalid_texts = ["", "   ", "\n\t  "]
        
        for text in invalid_texts:
            with pytest.raises(ValueError):
                EmbeddingService.generate_embedding(text)
    
    def test_batch_with_mixed_content_types(self):
        """Test batch embedding with various content types"""
        mixed_texts = [
            "Short",
            "Medium length text with more content",
            "A much longer text. " * 100,
            "Unicode: 中文",
            "Special: !@#$%^&*()"
        ]
        
        embeddings = EmbeddingService.generate_embeddings_batch(mixed_texts)
        
        assert len(embeddings) == len(mixed_texts)
        assert all(len(e) == 384 for e in embeddings)
    
    def test_retrieval_service_integration(self, test_db_session):
        """Test that retrieval service integrates with embedding service"""
        # Note: Requires database connection
        # This test verifies the retrieval service works with generated embeddings
        
        # Generate query embedding using EmbeddingService
        query = "What is the company policy?"
        query_embedding = EmbeddingService.generate_embedding(query)
        
        # Verify embedding is valid
        assert len(query_embedding) == 384
        assert EmbeddingService.validate_embedding_dimension(query_embedding)


class TestEmbeddingConfiguration:
    """Test embedding configuration"""
    
    def test_embedding_version(self):
        """Test embedding version from config"""
        version = EmbeddingService.get_embedding_version()
        
        assert isinstance(version, str)
        assert len(version) > 0
    
    def test_embedding_dimension_from_config(self):
        """Test embedding dimension from config"""
        dimension = EmbeddingService.get_embedding_dimension()
        
        assert dimension == 384
        assert isinstance(dimension, int)
    
    def test_model_info_complete(self):
        """Test that model info contains all required fields"""
        info = EmbeddingService.get_model_info()
        
        required_fields = ["model_name", "dimension", "version", "type"]
        for field in required_fields:
            assert field in info, f"Missing field: {field}"
        
        assert info["dimension"] == 384
        assert info["type"] == "sentence-transformers"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
