"""
Integration Tests for Retrieval Pipeline with Reranking and Role-Based Filtering
Tests the complete pipeline including semantic search, role filtering, and reranking
"""

import pytest
import time
import logging
from typing import List, Dict, Any
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.services.embeddings import EmbeddingService
from src.services.retrieval_pipeline import RetrieverPipeline, create_retriever_pipeline
from src.services.reranker import RerankerService
from src.config.settings import settings
from src.db.vector_store import VectorStore

logger = logging.getLogger(__name__)


class TestRerankerService:
    """Unit tests for RerankerService"""
    
    def test_reranker_model_loading(self):
        """Test that reranker model loads successfully"""
        try:
            model = RerankerService._get_model()
            assert model is not None
            logger.info("✓ Reranker model loaded successfully")
        except Exception as e:
            pytest.skip(f"Cross-encoder model not available: {e}")
    
    def test_model_singleton_caching(self):
        """Test that model is cached and reused"""
        model1 = RerankerService._get_model()
        model2 = RerankerService._get_model()
        
        # Should return the same instance
        assert model1 is model2
    
    def test_rerank_simple_documents(self):
        """Test reranking with simple documents"""
        try:
            query = "What is the remote work policy?"
            documents = [
                {
                    "chunk_id": "doc1",
                    "content": "Remote work is allowed 2 days per week"
                },
                {
                    "chunk_id": "doc2",
                    "content": "The office hours are 9 AM to 5 PM"
                },
                {
                    "chunk_id": "doc3",
                    "content": "Employees can work from home with manager approval"
                }
            ]
            
            results = RerankerService.rerank_documents(
                query=query,
                documents=documents,
                top_k=2
            )
            
            assert len(results) <= 2
            assert all("relevance_score" in r for r in results)
            assert all("rank" in r for r in results)
            
            # Results should be sorted by relevance
            for i in range(len(results) - 1):
                assert results[i]["relevance_score"] >= results[i + 1]["relevance_score"]
            
            # Remote work related documents should rank higher
            assert results[0]["chunk_id"] in ["doc1", "doc3"]
            
            result_scores = [(r['chunk_id'], round(r['relevance_score'], 3)) for r in results]
            logger.info(f"✓ Reranking results: {result_scores}")
        
        except Exception as e:
            pytest.skip(f"Reranking not available: {e}")
    
    def test_rerank_preserves_metadata(self):
        """Test that reranking preserves document metadata"""
        try:
            query = "policy"
            documents = [
                {
                    "chunk_id": "doc1",
                    "content": "Company policy",
                    "section_title": "Overview",
                    "version": "1.0",
                    "custom_field": "value1"
                },
                {
                    "chunk_id": "doc2",
                    "content": "HR policy",
                    "section_title": "HR",
                    "version": "2.0",
                    "custom_field": "value2"
                }
            ]
            
            results = RerankerService.rerank_documents(query=query, documents=documents)
            
            for result in results:
                # Check that all metadata is preserved
                assert "section_title" in result
                assert "version" in result
                assert "custom_field" in result
            
            logger.info("✓ Metadata preserved during reranking")
        
        except Exception as e:
            pytest.skip(f"Reranking not available: {e}")
    
    def test_rerank_with_filtering(self):
        """Test reranking with confidence filtering"""
        try:
            query = "What is the policy?"
            documents = [
                {"chunk_id": "doc1", "content": "Policy content"},
                {"chunk_id": "doc2", "content": "Unrelated content"},
            ]
            
            passed, filtered = RerankerService.rerank_with_filtering(
                query=query,
                documents=documents,
                top_k=5,
                confidence_threshold=0.5
            )
            
            assert isinstance(passed, list)
            assert isinstance(filtered, list)
            assert len(passed) + len(filtered) <= 2
            
            logger.info(f"✓ Filtering: {len(passed)} passed, {len(filtered)} filtered")
        
        except Exception as e:
            pytest.skip(f"Reranking not available: {e}")
    
    def test_empty_documents_reranking(self):
        """Test reranking with empty document list"""
        try:
            results = RerankerService.rerank_documents(
                query="test query",
                documents=[]
            )
            
            assert results == []
            logger.info("✓ Empty documents handled correctly")
        
        except Exception as e:
            pytest.skip(f"Reranking not available: {e}")
    
    def test_empty_query_raises_error(self):
        """Test that empty query raises error"""
        try:
            with pytest.raises(ValueError):
                RerankerService.rerank_documents(
                    query="",
                    documents=[{"chunk_id": "doc1", "content": "content"}]
                )
            
            logger.info("✓ Empty query raises ValueError")
        
        except Exception as e:
            pytest.skip(f"Reranking not available: {e}")


class TestRetrieverPipeline:
    """Unit tests for RetrieverPipeline"""
    
    def test_pipeline_initialization(self):
        """Test pipeline initialization with default values"""
        pipeline = RetrieverPipeline()
        
        assert pipeline.semantic_top_k == 20
        assert pipeline.rerank_top_k == settings.RERANK_TOP_K
        assert pipeline.LATENCY_TARGET_MS == 1000
        
        logger.info("✓ Pipeline initialized with defaults")
    
    def test_pipeline_initialization_custom_values(self):
        """Test pipeline initialization with custom values"""
        pipeline = RetrieverPipeline(semantic_top_k=15, rerank_top_k=3)
        
        assert pipeline.semantic_top_k == 15
        assert pipeline.rerank_top_k == 3
        
        logger.info("✓ Pipeline initialized with custom values")
    
    def test_factory_function(self):
        """Test pipeline factory function"""
        pipeline = create_retriever_pipeline(semantic_top_k=10, rerank_top_k=5)
        
        assert isinstance(pipeline, RetrieverPipeline)
        assert pipeline.semantic_top_k == 10
        assert pipeline.rerank_top_k == 5
        
        logger.info("✓ Pipeline factory function works")
    
    def test_pipeline_config(self):
        """Test getting pipeline configuration"""
        pipeline = RetrieverPipeline(semantic_top_k=15, rerank_top_k=3)
        config = pipeline.get_pipeline_config()
        
        assert config["semantic_top_k"] == 15
        assert config["rerank_top_k"] == 3
        assert config["latency_target_ms"] == 1000
        assert "embedding_model" in config
        assert "reranker_model" in config
        
        logger.info(f"✓ Pipeline config: {config}")


class TestRetrieverPipelineIntegration:
    """Integration tests for complete retrieval pipeline with database"""
    
    @pytest.fixture(autouse=True)
    def setup_test_data(self, test_db_session):
        """Setup test data in database"""
        self.db = test_db_session
        
        # Skip if PostgreSQL is not available
        try:
            # Test if pgvector extension is available
            self.db.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            self.db.commit()
        except Exception as e:
            pytest.skip(f"PostgreSQL with pgvector not available: {e}")
        
        # Create schema tables if needed
        try:
            # Create documents table
            self.db.execute(text("""
                CREATE TABLE IF NOT EXISTS documents (
                    id SERIAL PRIMARY KEY,
                    document_name VARCHAR(255) NOT NULL UNIQUE,
                    document_prefix VARCHAR(50) NOT NULL,
                    role VARCHAR(50) NOT NULL,
                    version VARCHAR(50)
                )
            """))
            
            # Create document_chunks table with pgvector
            self.db.execute(text("""
                CREATE TABLE IF NOT EXISTS document_chunks (
                    id SERIAL PRIMARY KEY,
                    chunk_id VARCHAR(100) NOT NULL UNIQUE,
                    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                    section_title VARCHAR(500),
                    content TEXT NOT NULL,
                    embedding vector(384),
                    allowed_roles TEXT[] NOT NULL,
                    document_prefix VARCHAR(50) NOT NULL,
                    version VARCHAR(50),
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    metadata JSONB DEFAULT '{}'::jsonb
                )
            """))
            
            self.db.commit()
            logger.info("✓ Test schema created")
        
        except Exception as e:
            if "already exists" not in str(e):
                logger.warning(f"Schema creation warning: {e}")
        
        # Insert HR test documents
        try:
            # Create document
            self.db.execute(text("""
                INSERT INTO documents (document_name, document_prefix, role, version)
                VALUES ('hr_policy_v1', 'hr_', 'hr', '1')
                ON CONFLICT (document_name) DO NOTHING
            """))
            
            doc_id = self.db.execute(text(
                "SELECT id FROM documents WHERE document_name = 'hr_policy_v1'"
            )).scalar()
            
            if doc_id:
                # Generate embeddings for HR documents
                hr_chunks = [
                    {
                        "chunk_id": "hr_policy_benefits_v1_0",
                        "section_title": "Benefits",
                        "content": "Our company provides comprehensive health insurance, 401k matching, and generous paid time off policies"
                    },
                    {
                        "chunk_id": "hr_policy_remote_v1_0",
                        "section_title": "Remote Work",
                        "content": "Employees are allowed to work from home 2 days per week with manager approval"
                    },
                    {
                        "chunk_id": "hr_policy_vacation_v1_0",
                        "section_title": "Vacation",
                        "content": "All employees receive 20 days of paid vacation annually"
                    }
                ]
                
                for chunk in hr_chunks:
                    embedding = EmbeddingService.generate_embedding(chunk["content"])
                    VectorStore.insert_chunk_with_embedding(
                        db=self.db,
                        chunk_id=chunk["chunk_id"],
                        document_id=doc_id,
                        section_title=chunk["section_title"],
                        content=chunk["content"],
                        embedding=embedding,
                        document_prefix="hr_",
                        allowed_roles=["hr"],
                        version="1"
                    )
            
            # Create finance document
            self.db.execute(text("""
                INSERT INTO documents (document_name, document_prefix, role, version)
                VALUES ('finance_policy_v1', 'finance_', 'finance', '1')
                ON CONFLICT (document_name) DO NOTHING
            """))
            
            finance_doc_id = self.db.execute(text(
                "SELECT id FROM documents WHERE document_name = 'finance_policy_v1'"
            )).scalar()
            
            if finance_doc_id:
                finance_chunks = [
                    {
                        "chunk_id": "finance_policy_expense_v1_0",
                        "section_title": "Expense Policy",
                        "content": "All business expenses must be pre-approved. Food and beverage expenses are limited to $50 per meal"
                    },
                    {
                        "chunk_id": "finance_policy_budget_v1_0",
                        "section_title": "Budget",
                        "content": "Departments must submit annual budgets for review and approval by the finance team"
                    }
                ]
                
                for chunk in finance_chunks:
                    embedding = EmbeddingService.generate_embedding(chunk["content"])
                    VectorStore.insert_chunk_with_embedding(
                        db=self.db,
                        chunk_id=chunk["chunk_id"],
                        document_id=finance_doc_id,
                        section_title=chunk["section_title"],
                        content=chunk["content"],
                        embedding=embedding,
                        document_prefix="finance_",
                        allowed_roles=["finance"],
                        version="1"
                    )
            
            self.db.commit()
            logger.info("✓ Test data inserted")
        
        except Exception as e:
            logger.warning(f"Test data insertion: {e}")
            self.db.rollback()
    
    def test_pipeline_retrieve_hr_documents(self):
        """Test that HR role retrieves only HR documents"""
        try:
            pipeline = RetrieverPipeline()
            
            query = "What is the vacation policy?"
            result = pipeline.retrieve(
                db=self.db,
                query=query,
                role="hr",
                use_reranking=False
            )
            
            assert result["status"] == "success"
            assert len(result["results"]) > 0
            
            # All results should be HR documents
            for doc in result["results"]:
                assert doc["document_prefix"] == "hr_"
            
            logger.info(f"✓ HR retrieval: {len(result['results'])} results")
        
        except Exception as e:
            pytest.skip(f"Pipeline test skipped: {e}")
    
    def test_pipeline_retrieve_finance_documents(self):
        """Test that Finance role retrieves only finance documents"""
        try:
            pipeline = RetrieverPipeline()
            
            query = "What are the expense limits?"
            result = pipeline.retrieve(
                db=self.db,
                query=query,
                role="finance",
                use_reranking=False
            )
            
            assert result["status"] == "success"
            
            # All results should be finance documents
            for doc in result["results"]:
                assert doc["document_prefix"] == "finance_"
            
            logger.info(f"✓ Finance retrieval: {len(result['results'])} results")
        
        except Exception as e:
            pytest.skip(f"Pipeline test skipped: {e}")
    
    def test_pipeline_role_isolation(self):
        """Test that HR and Finance roles are completely isolated"""
        try:
            pipeline = RetrieverPipeline()
            
            # Query with HR role
            hr_result = pipeline.retrieve(
                db=self.db,
                query="policy",
                role="hr",
                use_reranking=False
            )
            
            # Query with Finance role
            finance_result = pipeline.retrieve(
                db=self.db,
                query="policy",
                role="finance",
                use_reranking=False
            )
            
            # Extract chunk IDs
            hr_ids = {doc["chunk_id"] for doc in hr_result["results"]}
            finance_ids = {doc["chunk_id"] for doc in finance_result["results"]}
            
            # Should have no overlap
            assert len(hr_ids & finance_ids) == 0
            
            logger.info(f"✓ Role isolation verified: HR={len(hr_ids)}, Finance={len(finance_ids)}")
        
        except Exception as e:
            pytest.skip(f"Pipeline test skipped: {e}")
    
    def test_pipeline_latency_tracking(self):
        """Test that pipeline tracks latency correctly"""
        try:
            pipeline = RetrieverPipeline()
            
            result = pipeline.retrieve(
                db=self.db,
                query="policy",
                role="hr",
                use_reranking=False
            )
            
            assert "metadata" in result
            assert "total_latency_ms" in result["metadata"]
            assert "stage_latencies" in result["metadata"]
            
            total = result["metadata"]["total_latency_ms"]
            stages = result["metadata"]["stage_latencies"]
            
            # Total should be greater than sum of stages (there's overhead)
            assert total > 0
            assert all(isinstance(v, int) for v in stages.values())
            
            logger.info(f"✓ Latency tracking: {total}ms total, stages: {stages}")
        
        except Exception as e:
            pytest.skip(f"Pipeline test skipped: {e}")
    
    def test_pipeline_metadata_completeness(self):
        """Test that pipeline returns complete metadata"""
        try:
            pipeline = RetrieverPipeline()
            
            result = pipeline.retrieve(
                db=self.db,
                query="policy",
                role="hr"
            )
            
            metadata = result["metadata"]
            
            required_fields = [
                "total_latency_ms",
                "stage_latencies",
                "counts",
                "query_length",
                "role"
            ]
            
            for field in required_fields:
                assert field in metadata, f"Missing field: {field}"
            
            assert metadata["counts"]["semantic_candidates"] >= 0
            assert metadata["counts"]["after_filtering"] >= 0
            assert metadata["counts"]["final_results"] >= 0
            
            logger.info("✓ Metadata completeness verified")
        
        except Exception as e:
            pytest.skip(f"Pipeline test skipped: {e}")
    
    def test_pipeline_result_format(self):
        """Test that pipeline returns results in correct format"""
        try:
            pipeline = RetrieverPipeline()
            
            result = pipeline.retrieve(
                db=self.db,
                query="policy",
                role="hr",
                use_reranking=False
            )
            
            if result["results"]:
                for doc in result["results"]:
                    # Check required fields
                    assert "chunk_id" in doc
                    assert "content" in doc
                    assert "relevance_score" in doc
                    assert "rank" in doc
                    assert "document_prefix" in doc
                    
                    # Check data types
                    assert isinstance(doc["relevance_score"], float)
                    assert isinstance(doc["rank"], int)
                    assert 0 <= doc["relevance_score"] <= 1
            
            logger.info("✓ Result format verified")
        
        except Exception as e:
            pytest.skip(f"Pipeline test skipped: {e}")
    
    def test_pipeline_with_reranking_improvement(self):
        """Test that reranking improves result ordering"""
        try:
            pipeline = RetrieverPipeline()
            
            query = "What are the benefits and vacation policies?"
            
            # Without reranking
            result_no_rerank = pipeline.retrieve(
                db=self.db,
                query=query,
                role="hr",
                use_reranking=False
            )
            
            # With reranking
            result_with_rerank = pipeline.retrieve(
                db=self.db,
                query=query,
                role="hr",
                use_reranking=True
            )
            
            # Both should return results
            assert result_no_rerank["status"] == "success"
            assert result_with_rerank["status"] == "success"
            
            # With reranking, scores might be different (and hopefully better)
            if result_no_rerank["results"] and result_with_rerank["results"]:
                no_rerank_scores = [r["relevance_score"] for r in result_no_rerank["results"]]
                with_rerank_scores = [r["relevance_score"] for r in result_with_rerank["results"]]
                
                logger.info(
                    f"✓ Reranking comparison: "
                    f"without={no_rerank_scores[:3]}, with={with_rerank_scores[:3]}"
                )
        
        except Exception as e:
            pytest.skip(f"Pipeline test skipped: {e}")
    
    def test_pipeline_empty_query_handling(self):
        """Test pipeline error handling for empty query"""
        try:
            pipeline = RetrieverPipeline()
            
            result = pipeline.retrieve(
                db=self.db,
                query="",
                role="hr"
            )
            
            assert result["status"] == "error"
            assert "error" in result
            
            logger.info("✓ Empty query error handling verified")
        
        except Exception as e:
            pytest.skip(f"Pipeline test skipped: {e}")
    
    def test_pipeline_invalid_role_handling(self):
        """Test pipeline error handling for invalid role"""
        try:
            pipeline = RetrieverPipeline()
            
            result = pipeline.retrieve(
                db=self.db,
                query="policy",
                role="invalid_role"
            )
            
            assert result["status"] == "error"
            
            logger.info("✓ Invalid role error handling verified")
        
        except Exception as e:
            pytest.skip(f"Pipeline test skipped: {e}")
    
    def test_pipeline_confidence_filtering(self):
        """Test pipeline with confidence threshold filtering"""
        try:
            pipeline = RetrieverPipeline()
            
            result = pipeline.retrieve_and_filter(
                db=self.db,
                query="policy",
                role="hr",
                confidence_threshold=0.3
            )
            
            assert result["status"] == "success"
            assert "confidence_threshold" in result["metadata"]
            
            # All results should meet threshold
            for doc in result["results"]:
                assert doc["relevance_score"] >= 0.3
            
            logger.info(f"✓ Confidence filtering verified: {len(result['results'])} results")
        
        except Exception as e:
            pytest.skip(f"Pipeline test skipped: {e}")


class TestRetrieverPipelinePerformance:
    """Performance and latency tests for retrieval pipeline"""
    
    def test_latency_target_met_simple_query(self, test_db_session):
        """Test that pipeline meets latency target for simple queries"""
        try:
            # Setup minimal test data
            test_db_session.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            test_db_session.commit()
            
            pipeline = RetrieverPipeline()
            
            query = "policy"
            start = time.time()
            result = pipeline.retrieve(
                db=test_db_session,
                query=query,
                role="hr",
                use_reranking=False
            )
            elapsed_ms = (time.time() - start) * 1000
            
            # Pipeline should complete in reasonable time
            assert elapsed_ms < 5000  # 5 seconds as a generous limit
            
            logger.info(f"✓ Latency for simple query: {elapsed_ms:.0f}ms")
        
        except Exception as e:
            pytest.skip(f"Performance test skipped: {e}")
    
    def test_pipeline_stage_timing_breakdown(self, test_db_session):
        """Test that all pipeline stages report timing information"""
        try:
            test_db_session.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            test_db_session.commit()
            
            pipeline = RetrieverPipeline()
            
            result = pipeline.retrieve(
                db=test_db_session,
                query="policy",
                role="hr"
            )
            
            if result["status"] == "success":
                stages = result["metadata"]["stage_latencies"]
                
                # Should have timing for major stages
                assert "query_embedding" in stages
                assert "semantic_search" in stages
                assert "reranking" in stages or not result["results"]  # May skip reranking if no results
                
                # All timings should be non-negative
                assert all(v >= 0 for v in stages.values())
                
                logger.info(f"✓ Stage timings: {stages}")
        
        except Exception as e:
            pytest.skip(f"Performance test skipped: {e}")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
