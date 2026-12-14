"""
Local LLM Integration via Ollama
Handles HTTP calls to Ollama, configuration management, health checks, and error handling
"""

import logging
import requests
import json
from typing import Dict, Any, Optional, List
from datetime import datetime
import hashlib

from src.config.settings import settings

logger = logging.getLogger(__name__)


class OllamaClient:
    """HTTP client for Ollama LLM integration"""
    
    def __init__(self, host: str = None, model: str = None, timeout: int = None):
        """
        Initialize Ollama client
        
        Args:
            host: Ollama host URL (default: LLM_HOST from settings)
            model: Model name (default: LLM_MODEL from settings)
            timeout: Request timeout in seconds (default: LLM_TIMEOUT from settings)
        """
        self.host = host or settings.LLM_HOST
        self.model = model or settings.LLM_MODEL
        self.timeout = timeout or settings.LLM_TIMEOUT
        self.is_available = False
        
        # Ensure host URL doesn't have trailing slash
        self.host = self.host.rstrip('/')
        
        logger.info(f"Initialized OllamaClient: {self.host}/api/generate (model: {self.model})")
    
    def health_check(self) -> bool:
        """
        Check if Ollama server is available and healthy
        
        Returns:
            True if Ollama is available, False otherwise
        """
        try:
            response = requests.get(
                f"{self.host}/api/tags",
                timeout=5
            )
            
            if response.status_code == 200:
                self.is_available = True
                logger.info(f"✓ Ollama health check passed")
                return True
            else:
                self.is_available = False
                logger.warning(f"✗ Ollama health check failed: HTTP {response.status_code}")
                return False
        
        except requests.ConnectionError:
            self.is_available = False
            logger.error(f"✗ Cannot connect to Ollama at {self.host}")
            return False
        except Exception as e:
            self.is_available = False
            logger.error(f"✗ Ollama health check error: {e}")
            return False
    
    def generate(
        self,
        prompt: str,
        system: Optional[str] = None,
        temperature: float = 0.7,
        top_p: float = 0.9,
        top_k: int = 40,
    ) -> Dict[str, Any]:
        """
        Generate completion from Ollama
        
        Args:
            prompt: User prompt/query
            system: System prompt/context (optional)
            temperature: Sampling temperature (0.0-1.0)
            top_p: Top-p sampling parameter
            top_k: Top-k sampling parameter
            
        Returns:
            Dictionary with:
            - response: Generated text
            - model: Model name used
            - done: Whether generation is complete
            - total_duration: Total time in nanoseconds
            - context: Context tokens (if applicable)
            - tokens_generated: Number of tokens generated
            
        Raises:
            OllamaUnavailableError: If Ollama is not available
            OllamaGenerationError: If generation fails
        """
        if not self.is_available:
            raise OllamaUnavailableError("Ollama server is not available")
        
        try:
            # Build request payload
            payload = {
                "model": self.model,
                "prompt": prompt,
                "temperature": temperature,
                "top_p": top_p,
                "top_k": top_k,
                "stream": False,
            }
            
            if system:
                payload["system"] = system
            
            logger.debug(f"Calling Ollama generate with model={self.model}, prompt_len={len(prompt)}")
            
            response = requests.post(
                f"{self.host}/api/generate",
                json=payload,
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                raise OllamaGenerationError(
                    f"Ollama generation failed: HTTP {response.status_code}"
                )
            
            result = response.json()
            
            # Extract relevant fields
            return {
                "response": result.get("response", ""),
                "model": result.get("model", self.model),
                "done": result.get("done", True),
                "total_duration": result.get("total_duration", 0),
                "context": result.get("context", []),
                "tokens_generated": len(result.get("response", "").split()),
            }
        
        except requests.Timeout:
            raise OllamaGenerationError(f"Ollama request timeout after {self.timeout}s")
        except requests.ConnectionError as e:
            self.is_available = False
            raise OllamaUnavailableError(f"Cannot connect to Ollama: {e}")
        except json.JSONDecodeError as e:
            raise OllamaGenerationError(f"Invalid JSON response from Ollama: {e}")
        except Exception as e:
            raise OllamaGenerationError(f"Ollama generation error: {e}")
    
    def generate_with_history(
        self,
        messages: List[Dict[str, str]],
        system: Optional[str] = None,
        temperature: float = 0.7,
    ) -> Dict[str, Any]:
        """
        Generate completion with conversation history
        
        Args:
            messages: List of message dicts with 'role' and 'content' keys
                     (e.g., [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}])
            system: System prompt/context (optional)
            temperature: Sampling temperature
            
        Returns:
            Same as generate()
        """
        # Build prompt from message history
        prompt_parts = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            
            if role == "system":
                # System messages handled separately
                if system is None:
                    system = content
            elif role == "user":
                prompt_parts.append(f"User: {content}")
            elif role == "assistant":
                prompt_parts.append(f"Assistant: {content}")
        
        # Add final user prompt
        prompt = "\n".join(prompt_parts)
        
        return self.generate(prompt, system=system, temperature=temperature)


class LLMManager:
    """High-level LLM management with caching and configuration"""
    
    def __init__(self):
        """Initialize LLM manager"""
        self.client = OllamaClient()
        self.system_prompt_hash = None
        self.system_prompt = None
        self._load_system_prompt()
    
    def _load_system_prompt(self):
        """Load system prompt from settings"""
        try:
            self.system_prompt = settings.get_system_prompt()
            self.system_prompt_hash = hashlib.sha256(
                self.system_prompt.encode()
            ).hexdigest()
            logger.info(f"✓ System prompt loaded (hash: {self.system_prompt_hash[:16]}...)")
        except Exception as e:
            logger.error(f"✗ Failed to load system prompt: {e}")
            raise
    
    def validate_system_prompt(self) -> bool:
        """
        Validate system prompt hasn't been tampered with
        
        Returns:
            True if valid, False if tampered
        """
        try:
            current_prompt = settings.get_system_prompt()
            current_hash = hashlib.sha256(current_prompt.encode()).hexdigest()
            
            if current_hash != self.system_prompt_hash:
                logger.error("⚠️ SECURITY ALERT: System prompt has been tampered with!")
                return False
            
            return True
        except Exception as e:
            logger.error(f"Error validating system prompt: {e}")
            return False
    
    def health_check(self) -> bool:
        """Check if LLM is available"""
        return self.client.health_check()
    
    def generate_answer(
        self,
        query: str,
        context: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        temperature: float = 0.7,
    ) -> Dict[str, Any]:
        """
        Generate answer with context and optional conversation history
        
        Args:
            query: User query
            context: Retrieved context from documents
            conversation_history: Optional previous messages in conversation
            temperature: Sampling temperature
            
        Returns:
            Generated response with metadata
            
        Raises:
            OllamaUnavailableError: If LLM is not available
        """
        # Validate system prompt before generating
        if not self.validate_system_prompt():
            raise SecurityError("System prompt validation failed - possible tampering detected")
        
        # Build prompt with context
        prompt_parts = []
        
        if conversation_history:
            for msg in conversation_history:
                role = msg.get("role", "user")
                content = msg.get("content", "")
                if role == "user":
                    prompt_parts.append(f"User: {content}")
                elif role == "assistant":
                    prompt_parts.append(f"Assistant: {content}")
        
        # Add context and current query
        if context:
            prompt_parts.append(f"\nContext from documents:\n{context}")
        
        prompt_parts.append(f"\nUser: {query}")
        prompt_parts.append("Assistant:")
        
        prompt = "\n".join(prompt_parts)
        
        try:
            result = self.client.generate(
                prompt=prompt,
                system=self.system_prompt,
                temperature=temperature
            )
            
            return {
                "answer": result["response"].strip(),
                "model": result["model"],
                "tokens_generated": result["tokens_generated"],
                "duration_ms": int(result["total_duration"] / 1_000_000),
            }
        
        except (OllamaUnavailableError, OllamaGenerationError) as e:
            logger.error(f"LLM generation failed: {e}")
            raise


class OllamaUnavailableError(Exception):
    """Raised when Ollama server is unavailable"""
    pass


class OllamaGenerationError(Exception):
    """Raised when Ollama generation fails"""
    pass


class SecurityError(Exception):
    """Raised when security validation fails"""
    pass


# Global LLM manager instance
_llm_manager = None


def get_llm_manager() -> LLMManager:
    """Get or create global LLM manager instance"""
    global _llm_manager
    if _llm_manager is None:
        _llm_manager = LLMManager()
    return _llm_manager


def initialize_llm():
    """Initialize LLM manager and perform health check"""
    manager = get_llm_manager()
    
    # Health check
    if manager.health_check():
        logger.info("✓ LLM initialized successfully")
        return True
    else:
        logger.error("✗ LLM initialization failed - Ollama not available")
        return False


class MockLLMClient:
    """Mock LLM client for testing without Ollama"""
    
    def __init__(self):
        self.host = "mock"
        self.model = "mock-llm"
        self.is_available = True
        logger.info("Using MockLLMClient (no Ollama required)")
    
    def health_check(self) -> bool:
        return True
    
    def generate(self, prompt: str, system: Optional[str] = None, **kwargs) -> Dict[str, Any]:
        """Return a mock response based on the prompt"""
        # Simple mock: just acknowledge the query
        response_text = "Based on the retrieved documents, I can provide information about your query. Please note this is a test response while the LLM service is being configured."
        
        return {
            "response": response_text,
            "model": "mock-llm",
            "done": True,
            "total_duration": 1000000,
            "context": [],
            "tokens_generated": len(response_text.split()),
        }


def get_llm_manager(use_mock: bool = None) -> LLMManager:
    """
    Get or create global LLM manager instance
    
    Args:
        use_mock: If True, use mock LLM. If None, auto-detect from env MOCK_LLM
    """
    global _llm_manager
    
    if _llm_manager is None:
        import os
        should_mock = use_mock if use_mock is not None else os.getenv("MOCK_LLM", "false").lower() == "true"
        
        _llm_manager = LLMManager()
        
        if should_mock or not _llm_manager.health_check():
            logger.warning("⚠️ Using MockLLMClient (Ollama unavailable or MOCK_LLM=true)")
            _llm_manager.client = MockLLMClient()
    
    return _llm_manager
