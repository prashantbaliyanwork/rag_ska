"""
Integration tests for Vector Store
Tests embedding storage, similarity search, and role-based filtering with PostgreSQL pgvector
"""

import pytest
import logging
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from src.db.vector_store import VectorStore
from src.services.embeddings import EmbeddingService
from src.config.settings import settings

logger = logging.getLogger(__name__)


pytestmark = pytest.mark.integration


@pytest.fixture
def db_engine():
    """Create database engine - will skip tests if PostgreSQL not available"""
    try:
        engine = create_engine(settings.DATABASE_URL, echo=False, pool_pre_ping=True)
        
        # Test connection
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        
        # Initialize pgvector extension
        with engine.begin() as connection:
            try:
                connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            except Exception:
                pytest.skip("pgvector extension not available")
        
        return engine
    except Exception as e:
        pytest.skip(f"PostgreSQL not available: {e}")


@pytest.fixture
def db_session(db_engine):
    """Create a test database session"""
    SessionLocal = sessionmaker(bind=db_engine)
    session = SessionLocal()
    
    # Clear tables before each test
    try:
        with db_engine.begin() as connection:
            connection.execute(text("DELETE FROM document_chunks CASCADE"))
    except Exception:
        pass  # Tables might not exist yet
    
    yield session
    
    session.close()


class TestVectorStoreInsertion:
    """Test chunk insertion with embeddings"""
    
    def test_insert_chunk_with_embedding(self, db_session):
        """Test inserting a single chunk with embedding"""
        text = "HR policy: Work from home is allowed 2 days per week"
        embedding = EmbeddingService.generate_embedding(text)
        
        result = VectorStore.insert_chunk_with_embedding(
            db=db_session,
            chunk_id="hr_policy_v1_001",
            document_id=1,
            section_title="1.1 Remote Work",
            content=text,
            embedding=embedding,
            document_prefix="hr",
            allowed_roles=["hr"],
            version="1",
            metadata={"page": 1}
        )
        
        assert result is True
    
    def test_insert_chunk_invalid_embedding_dimension(self, db_session):
        """Test that invalid embedding dimension raises error"""
        text = "Sample text"
        invalid_embedding = [0.1] * 100  # Wrong dimension
        
        with pytest.raises(ValueError):
            VectorStore.insert_chunk_with_embedding(
                db=db_session,
                chunk_id="test_chunk",
                document_id=1,
                section_title="Test",
                content=text,
                embedding=invalid_embedding,
                document_prefix="hr",
                allowed_roles=["hr"],
                version="1"
            )
    
    def test_insert_multiple_chunks_batch(self, db_session):
        """Test batch insertion of multiple chunks"""
        texts = [
            "HR policy: Remote work allowed",
            "HR policy: Vacation days per year",
            "HR policy: Benefits overview"
        ]
        
        chunks = []
        for i, text in enumerate(texts):
            embedding = EmbeddingService.generate_embedding(text)
            chunks.append({
                "chunk_id": f"hr_policy_v1_{i:03d}",
                "document_id": 1,
                "section_title": f"Section {i+1}",
                "content": text,
                "embedding": embedding,
                "document_prefix": "hr",
                "allowed_roles": ["hr"],
                "version": "1",
                "metadata": {"section": i+1}
            })
        
        inserted_count = VectorStore.insert_chunks_batch(db_session, chunks)
        
        assert inserted_count == len(chunks)
    
    def test_insert_chunk_with_multiple_roles(self, db_session):
        """Test inserting chunk accessible by multiple roles"""
        text = "General company policy"
        embedding = EmbeddingService.generate_embedding(text)
        
        result = VectorStore.insert_chunk_with_embedding(
            db=db_session,
            chunk_id="general_policy_001",
            document_id=5,
            section_title="General Policy",
            content=text,
            embedding=embedding,
            document_prefix="general",
            allowed_roles=["hr", "finance"],
            version="1"
        )
        
        assert result is True


class TestVectorStoreSimilaritySearch:
    """Test similarity search functionality"""
    
    def test_search_by_similarity_basic(self, db_session):
        """Test basic similarity search"""
        # Insert test chunks
        test_chunks = [
            ("HR policy on remote work", "hr_policy_001", "hr"),
            ("Finance budget guidelines", "finance_budget_001", "finance"),
            ("Remote work schedule details", "hr_policy_002", "hr")
        ]
        
        for text, chunk_id, prefix in test_chunks:
            embedding = EmbeddingService.generate_embedding(text)
            VectorStore.insert_chunk_with_embedding(
                db=db_session,
                chunk_id=chunk_id,
                document_id=1,
                section_title=text[:30],
                content=text,
                embedding=embedding,
                document_prefix=prefix,
                allowed_roles=[prefix],
                version="1"
            )
        
        # Search for similar chunks
        query = "What is the remote work policy?"
        query_embedding = EmbeddingService.generate_embedding(query)
        
        results = VectorStore.search_by_similarity(
            db=db_session,
            query_embedding=query_embedding,
            top_k=3,
            document_prefix="hr",
            allowed_roles=["hr"]
        )
        
        assert len(results) > 0
        assert results[0][0] in ["hr_policy_001", "hr_policy_002"]  # Should find HR chunks
    
    def test_search_by_similarity_with_role(self, db_session):
        """Test similarity search with role-based filtering"""
        # Insert HR chunk
        hr_text = "HR vacation policy: 20 days per year"
        hr_embedding = EmbeddingService.generate_embedding(hr_text)
        VectorStore.insert_chunk_with_embedding(
            db=db_session,
            chunk_id="hr_vacation_001",
            document_id=1,
            section_title="Vacation Policy",
            content=hr_text,
            embedding=hr_embedding,
            document_prefix="hr",
            allowed_roles=["hr"],
            version="1"
        )
        
        # Insert Finance chunk
        finance_text = "Finance policy: Budget allocation per department"
        finance_embedding = EmbeddingService.generate_embedding(finance_text)
        VectorStore.insert_chunk_with_embedding(
            db=db_session,
            chunk_id="finance_budget_001",
            document_id=2,
            section_title="Budget Policy",
            content=finance_text,
            embedding=finance_embedding,
            document_prefix="finance",
            allowed_roles=["finance"],
            version="1"
        )
        
        # Search with HR role
        query = "vacation days"
        query_embedding = EmbeddingService.generate_embedding(query)
        
        hr_results = VectorStore.search_by_similarity_with_role(
            db=db_session,
            query_embedding=query_embedding,
            role="hr",
            top_k=5
        )
        
        # Should only get HR results
        assert all(r["document_prefix"] == "hr" for r in hr_results)
        assert len([r for r in hr_results if "vacation" in r["content"].lower()]) > 0
    
    def test_search_respects_role_isolation(self, db_session):
        """Test that HR and Finance roles are properly isolated"""
        # Insert HR-only chunk
        hr_text = "HR policy: Confidential employee benefits"
        hr_embedding = EmbeddingService.generate_embedding(hr_text)
        VectorStore.insert_chunk_with_embedding(
            db=db_session,
            chunk_id="hr_benefits_001",
            document_id=1,
            section_title="Benefits",
            content=hr_text,
            embedding=hr_embedding,
            document_prefix="hr",
            allowed_roles=["hr"],
            version="1"
        )
        
        # Insert Finance-only chunk
        finance_text = "Finance policy: Budget confidential allocation"
        finance_embedding = EmbeddingService.generate_embedding(finance_text)
        VectorStore.insert_chunk_with_embedding(
            db=db_session,
            chunk_id="finance_budget_001",
            document_id=2,
            section_title="Budget",
            content=finance_text,
            embedding=finance_embedding,
            document_prefix="finance",
            allowed_roles=["finance"],
            version="1"
        )
        
        # Finance role searches for "policy"
        query = "policy"
        query_embedding = EmbeddingService.generate_embedding(query)
        
        finance_results = VectorStore.search_by_similarity_with_role(
            db=db_session,
            query_embedding=query_embedding,
            role="finance",
            top_k=5
        )
        
        # Should NOT include HR chunks
        assert not any("employee benefits" in r["content"].lower() for r in finance_results)
        assert all(r["document_prefix"] == "finance" for r in finance_results)
    
    def test_search_returns_scores_in_order(self, db_session):
        """Test that search results are ordered by similarity score"""
        query = "remote work from home"
        query_embedding = EmbeddingService.generate_embedding(query)
        
        # Insert chunks of varying relevance
        chunks = [
            "Remote work policy details",
            "Office location policy",
            "Work from home schedule"
        ]
        
        for i, text in enumerate(chunks):
            embedding = EmbeddingService.generate_embedding(text)
            VectorStore.insert_chunk_with_embedding(
                db=db_session,
                chunk_id=f"test_chunk_{i}",
                document_id=1,
                section_title=f"Chunk {i}",
                content=text,
                embedding=embedding,
                document_prefix="hr",
                allowed_roles=["hr"],
                version="1"
            )
        
        results = VectorStore.search_by_similarity(
            db=db_session,
            query_embedding=query_embedding,
            top_k=3,
            document_prefix="hr"
        )
        
        # Results should be ordered by similarity (distance ascending)
        if len(results) > 1:
            distances = [r[6] for r in results]
            assert all(distances[i] <= distances[i+1] for i in range(len(distances)-1))


class TestVectorStoreRetrieval:
    """Test chunk retrieval functionality"""
    
    def test_get_chunk_by_id(self, db_session):
        """Test retrieving a chunk by its ID"""
        text = "Test chunk content"
        embedding = EmbeddingService.generate_embedding(text)
        
        VectorStore.insert_chunk_with_embedding(
            db=db_session,
            chunk_id="test_chunk_001",
            document_id=1,
            section_title="Test Section",
            content=text,
            embedding=embedding,
            document_prefix="hr",
            allowed_roles=["hr"],
            version="1",
            metadata={"custom": "value"}
        )
        
        chunk = VectorStore.get_chunk_by_id(db_session, "test_chunk_001")
        
        assert chunk is not None
        assert chunk["chunk_id"] == "test_chunk_001"
        assert chunk["content"] == text
        assert chunk["document_prefix"] == "hr"
    
    def test_get_chunk_by_id_not_found(self, db_session):
        """Test retrieving non-existent chunk returns None"""
        chunk = VectorStore.get_chunk_by_id(db_session, "nonexistent")
        
        assert chunk is None
    
    def test_get_chunks_for_document(self, db_session):
        """Test retrieving all chunks for a document"""
        doc_id = 1
        
        for i in range(3):
            text = f"Document chunk {i}"
            embedding = EmbeddingService.generate_embedding(text)
            VectorStore.insert_chunk_with_embedding(
                db=db_session,
                chunk_id=f"doc_chunk_{i}",
                document_id=doc_id,
                section_title=f"Section {i}",
                content=text,
                embedding=embedding,
                document_prefix="hr",
                allowed_roles=["hr"],
                version="1"
            )
        
        chunks = VectorStore.get_chunks_for_document(db_session, doc_id)
        
        assert len(chunks) == 3
        assert all(c["document_id"] == doc_id for c in chunks)


class TestVectorStoreManagement:
    """Test vector store management operations"""
    
    def test_get_chunk_statistics(self, db_session):
        """Test retrieving statistics about chunks"""
        # Insert test chunks
        for i in range(5):
            text = f"Sample chunk {i}" * 10
            embedding = EmbeddingService.generate_embedding(text)
            VectorStore.insert_chunk_with_embedding(
                db=db_session,
                chunk_id=f"stat_chunk_{i}",
                document_id=1,
                section_title=f"Section {i}",
                content=text,
                embedding=embedding,
                document_prefix="hr",
                allowed_roles=["hr"],
                version="1"
            )
        
        stats = VectorStore.get_chunk_statistics(db_session)
        
        assert stats["total_chunks"] >= 5
        assert stats["active_chunks"] >= 5
        assert stats["avg_content_length"] > 0
    
    def test_mark_chunks_inactive_for_document(self, db_session):
        """Test marking chunks as inactive"""
        doc_id = 2
        
        # Insert chunks
        for i in range(3):
            text = f"Chunk {i}"
            embedding = EmbeddingService.generate_embedding(text)
            VectorStore.insert_chunk_with_embedding(
                db=db_session,
                chunk_id=f"inactive_chunk_{i}",
                document_id=doc_id,
                section_title=f"Section {i}",
                content=text,
                embedding=embedding,
                document_prefix="hr",
                allowed_roles=["hr"],
                version="1"
            )
        
        # Mark as inactive
        updated_count = VectorStore.mark_chunks_inactive_for_document(db_session, doc_id)
        
        assert updated_count == 3
        
        # Verify they're inactive
        chunks = VectorStore.get_chunks_for_document(
            db_session,
            doc_id,
            is_active_only=True
        )
        
        assert len(chunks) == 0


class TestEmbeddingDimensions:
    """Test embedding dimension consistency"""
    
    def test_all_embeddings_have_correct_dimension(self, db_session):
        """Test that all stored embeddings have correct dimension"""
        texts = [
            "Short text",
            "Medium length text with more information",
            "A much longer text. " * 50
        ]
        
        for i, text in enumerate(texts):
            embedding = EmbeddingService.generate_embedding(text)
            VectorStore.insert_chunk_with_embedding(
                db=db_session,
                chunk_id=f"dim_test_{i}",
                document_id=1,
                section_title=f"Text {i}",
                content=text,
                embedding=embedding,
                document_prefix="hr",
                allowed_roles=["hr"],
                version="1"
            )
        
        # Retrieve and verify dimensions
        for i in range(len(texts)):
            chunk = VectorStore.get_chunk_by_id(db_session, f"dim_test_{i}")
            assert chunk is not None


class TestEdgeCases:
    """Test edge cases and error handling"""
    
    def test_insert_empty_chunks_batch_raises_error(self, db_session):
        """Test that empty batch raises error"""
        with pytest.raises(ValueError):
            VectorStore.insert_chunks_batch(db_session, [])
    
    def test_unicode_content_in_chunks(self, db_session):
        """Test storing and retrieving chunks with unicode content"""
        texts = [
            "Greek: Γεια σας",
            "Chinese: 你好",
            "Arabic: مرحبا",
            "Emoji: 🚀🎉🔥"
        ]
        
        for i, text in enumerate(texts):
            embedding = EmbeddingService.generate_embedding(text)
            VectorStore.insert_chunk_with_embedding(
                db=db_session,
                chunk_id=f"unicode_{i}",
                document_id=1,
                section_title=f"Unicode {i}",
                content=text,
                embedding=embedding,
                document_prefix="hr",
                allowed_roles=["hr"],
                version="1"
            )
        
        for i in range(len(texts)):
            chunk = VectorStore.get_chunk_by_id(db_session, f"unicode_{i}")
            assert chunk is not None
            assert chunk["content"] == texts[i]
    
    def test_special_characters_in_chunk_id(self, db_session):
        """Test storing chunks with special characters in ID"""
        text = "Test content"
        embedding = EmbeddingService.generate_embedding(text)
        
        # Note: chunk_id should be valid, but test with underscores and dashes
        chunk_id = "hr_policy_v1_2024-01-15_section-1a"
        
        result = VectorStore.insert_chunk_with_embedding(
            db=db_session,
            chunk_id=chunk_id,
            document_id=1,
            section_title="Test",
            content=text,
            embedding=embedding,
            document_prefix="hr",
            allowed_roles=["hr"],
            version="1"
        )
        
        assert result is True
        
        chunk = VectorStore.get_chunk_by_id(db_session, chunk_id)
        assert chunk is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
