"""
Tests for LLM Service (Ollama integration)
Tests connectivity, error handling, and generation
"""

import pytest
import logging
from unittest.mock import Mock, patch, MagicMock

from src.services.llm import (
    OllamaClient, 
    LLMManager, 
    get_llm_manager,
    OllamaUnavailableError, 
    OllamaGenerationError
)
from src.config.settings import settings

logger = logging.getLogger(__name__)


class TestOllamaClient:
    """Tests for OllamaClient"""
    
    def test_ollama_client_initialization(self):
        """Test OllamaClient initialization"""
        client = OllamaClient(
            host="http://localhost:11434",
            model="llama2",
            timeout=30
        )
        
        assert client.host == "http://localhost:11434"
        assert client.model == "llama2"
        assert client.timeout == 30
    
    def test_ollama_client_strips_trailing_slash(self):
        """Test that OllamaClient strips trailing slash from host"""
        client = OllamaClient(host="http://localhost:11434/")
        assert client.host == "http://localhost:11434"
    
    @patch('src.services.llm.requests.get')
    def test_health_check_success(self, mock_get):
        """Test health check when Ollama is available"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_get.return_value = mock_response
        
        client = OllamaClient()
        result = client.health_check()
        
        assert result is True
        assert client.is_available is True
    
    @patch('src.services.llm.requests.get')
    def test_health_check_connection_error(self, mock_get):
        """Test health check when connection fails"""
        mock_get.side_effect = Exception("Connection refused")
        
        client = OllamaClient()
        result = client.health_check()
        
        assert result is False
        assert client.is_available is False
    
    @patch('src.services.llm.requests.post')
    def test_generate_success(self, mock_post):
        """Test successful text generation"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "response": "Generated text response",
            "model": "llama2",
            "done": True,
            "total_duration": 1000000000,  # 1 second in nanoseconds
            "context": [],
        }
        mock_post.return_value = mock_response
        
        client = OllamaClient()
        client.is_available = True
        
        result = client.generate(prompt="Test prompt", system="System context")
        
        assert result["response"] == "Generated text response"
        assert result["model"] == "llama2"
        assert result["done"] is True
        assert result["tokens_generated"] > 0
    
    def test_generate_unavailable_raises_error(self):
        """Test that generate raises error when LLM unavailable"""
        client = OllamaClient()
        client.is_available = False
        
        with pytest.raises(OllamaUnavailableError):
            client.generate(prompt="Test")
    
    @patch('src.services.llm.requests.post')
    def test_generate_timeout(self, mock_post):
        """Test that timeout is handled gracefully"""
        import requests
        
        mock_post.side_effect = requests.Timeout("Timeout after 30s")
        
        client = OllamaClient(timeout=30)
        client.is_available = True
        
        with pytest.raises(OllamaGenerationError):
            client.generate(prompt="Test")
    
    @patch('src.services.llm.requests.post')
    def test_generate_with_history(self, mock_post):
        """Test generation with conversation history"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "response": "Response based on context",
            "model": "llama2",
            "done": True,
            "total_duration": 1000000000,
            "context": [],
        }
        mock_post.return_value = mock_response
        
        client = OllamaClient()
        client.is_available = True
        
        messages = [
            {"role": "user", "content": "What is 2+2?"},
            {"role": "assistant", "content": "4"},
            {"role": "user", "content": "What about 3+3?"},
        ]
        
        result = client.generate_with_history(messages)
        
        assert result["response"] == "Response based on context"
        assert result["done"] is True


class TestLLMManager:
    """Tests for LLMManager"""
    
    @patch.object(OllamaClient, 'health_check')
    def test_llm_manager_initialization(self, mock_health):
        """Test LLMManager initialization"""
        mock_health.return_value = True
        
        manager = LLMManager()
        
        assert manager.client is not None
        assert manager.system_prompt is not None
        assert manager.system_prompt_hash is not None
    
    def test_llm_manager_validates_system_prompt(self):
        """Test system prompt validation on startup"""
        manager = LLMManager()
        
        # Validate should pass on fresh instance
        assert manager.validate_system_prompt() is True
    
    @patch.object(OllamaClient, 'health_check')
    def test_llm_manager_health_check(self, mock_health):
        """Test LLM manager health check delegation"""
        mock_health.return_value = True
        
        manager = LLMManager()
        result = manager.health_check()
        
        assert result is True
    
    @patch.object(OllamaClient, 'health_check')
    @patch.object(OllamaClient, 'generate')
    def test_generate_answer_success(self, mock_generate, mock_health):
        """Test successful answer generation"""
        mock_health.return_value = True
        mock_generate.return_value = {
            "response": "Generated answer text",
            "model": "llama2",
            "tokens_generated": 50,
            "total_duration": 1000000000,
        }
        
        manager = LLMManager()
        
        result = manager.generate_answer(
            query="What is the policy?",
            context="Policy text here",
            temperature=0.7
        )
        
        assert "answer" in result
        assert result["answer"] == "Generated answer text"
        assert result["model"] == "llama2"
        assert result["tokens_generated"] == 50


class TestLLMIntegration:
    """Integration tests for LLM service"""
    
    @pytest.mark.skipif(True, reason="Requires Ollama server running")
    def test_ollama_real_connection(self):
        """Test real connection to Ollama (skip unless running)"""
        client = OllamaClient(
            host=settings.LLM_HOST,
            model=settings.LLM_MODEL
        )
        
        # This will only pass if Ollama is actually running
        assert client.health_check() is True
    
    @pytest.mark.skipif(True, reason="Requires Ollama server running")
    def test_ollama_real_generation(self):
        """Test real text generation (skip unless running)"""
        client = OllamaClient(
            host=settings.LLM_HOST,
            model=settings.LLM_MODEL
        )
        
        if client.health_check():
            result = client.generate(prompt="What is 2+2?")
            assert "response" in result
            assert len(result["response"]) > 0
