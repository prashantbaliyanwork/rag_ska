"""
Application Settings and Configuration
Loads from environment variables or .env file
"""

import os
from typing import Optional
from pydantic_settings import BaseSettings
from pydantic import Field
import hashlib
import logging

logger = logging.getLogger(__name__)

class Settings(BaseSettings):
    """Application settings"""
    
    # LLM Configuration
    LLM_HOST: str = Field(default="http://ollama:11434", env="LLM_HOST")
    LLM_MODEL: str = Field(default="llama2", env="LLM_MODEL")
    LLM_TIMEOUT: int = Field(default=300, env="LLM_TIMEOUT")
    
    # Database
    DATABASE_URL: str = Field(
        default="postgresql://rag_user:rag_password@postgres:5432/rag_assistant",
        env="DATABASE_URL"
    )
    SESSION_TIMEOUT_HOURS: int = Field(default=24, env="SESSION_TIMEOUT_HOURS")
    
    # RBAC Configuration
    HR_API_KEY: str = Field(default="hr_key_12345", env="HR_API_KEY")
    FINANCE_API_KEY: str = Field(default="finance_key_12345", env="FINANCE_API_KEY")
    
    HR_DOCUMENT_PREFIX: str = Field(default="hr_", env="HR_DOCUMENT_PREFIX")
    FINANCE_DOCUMENT_PREFIX: str = Field(default="finance_", env="FINANCE_DOCUMENT_PREFIX")
    
    # Logging
    LOG_LEVEL: str = Field(default="INFO", env="LOG_LEVEL")
    LOG_DIR: str = Field(default="logs/", env="LOG_DIR")
    LOG_RETENTION_DAYS: int = Field(default=30, env="LOG_RETENTION_DAYS")
    
    # System Prompt
    SYSTEM_PROMPT_FILE: str = Field(default="config/system_prompt.txt", env="SYSTEM_PROMPT_FILE")
    
    # Server
    API_HOST: str = Field(default="0.0.0.0", env="API_HOST")
    API_PORT: int = Field(default=8003, env="API_PORT")
    UI_HOST: str = Field(default="localhost", env="UI_HOST")
    UI_PORT: int = Field(default=5174, env="UI_PORT")
    
    # Security
    API_KEY_SALT: str = Field(default="default_salt_change_in_production", env="API_KEY_SALT")
    
    # Embedding Configuration
    EMBEDDING_MODEL: str = Field(
        default="sentence-transformers/all-MiniLM-L6-v2",
        env="EMBEDDING_MODEL"
    )
    EMBEDDING_DIMENSION: int = Field(default=384, env="EMBEDDING_DIMENSION")
    
    # Document Processing
    CHUNK_SIZE: int = Field(default=512, env="CHUNK_SIZE")
    CHUNK_OVERLAP: int = Field(default=100, env="CHUNK_OVERLAP")
    MIN_CHUNK_SIZE: int = Field(default=100, env="MIN_CHUNK_SIZE")
    
    # Versioning
    DOCUMENT_VERSION_PREFIX: str = Field(default="v", env="DOCUMENT_VERSION_PREFIX")
    EMBEDDING_VERSION: str = Field(default="1", env="EMBEDDING_VERSION")
    
    # RAG Configuration
    RETRIEVAL_TOP_K: int = Field(default=20, env="RETRIEVAL_TOP_K")
    RERANK_TOP_K: int = Field(default=5, env="RERANK_TOP_K")
    CONFIDENCE_THRESHOLD: float = Field(default=0.5, env="CONFIDENCE_THRESHOLD")
    QUERY_REWRITE_THRESHOLD: float = Field(default=0.6, env="QUERY_REWRITE_THRESHOLD")
    
    class Config:
        env_file = ".env"
        case_sensitive = True
    
    def __init__(self, **data):
        super().__init__(**data)
        # Store system prompt hash in a private attribute
        self._system_prompt_hash = None
        self._init_system_prompt()
    
    @property
    def SYSTEM_PROMPT_HASH(self):
        """Get system prompt hash"""
        return self._system_prompt_hash
    
    @SYSTEM_PROMPT_HASH.setter
    def SYSTEM_PROMPT_HASH(self, value):
        """Set system prompt hash"""
        self._system_prompt_hash = value
    
    def _init_system_prompt(self):
        """Load and validate system prompt at startup"""
        try:
            if os.path.exists(self.SYSTEM_PROMPT_FILE):
                with open(self.SYSTEM_PROMPT_FILE, 'r', encoding='utf-8') as f:
                    prompt_content = f.read()
                
                # Hash the prompt for validation
                prompt_hash = hashlib.sha256(prompt_content.encode()).hexdigest()
                self._system_prompt_hash = prompt_hash
                
                logger.info(f"✓ System prompt loaded (hash: {prompt_hash[:16]}...)")
            else:
                logger.warning(f"System prompt file not found: {self.SYSTEM_PROMPT_FILE}")
                self._system_prompt_hash = None
        except Exception as e:
            logger.error(f"Error loading system prompt: {e}")
            raise
    
    def get_system_prompt(self) -> str:
        """Get system prompt content"""
        try:
            with open(self.SYSTEM_PROMPT_FILE, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            logger.error(f"Error reading system prompt: {e}")
            raise
    
    def validate_system_prompt(self) -> bool:
        """Validate system prompt hasn't been tampered with"""
        try:
            with open(self.SYSTEM_PROMPT_FILE, 'r', encoding='utf-8') as f:
                current_content = f.read()
            
            current_hash = hashlib.sha256(current_content.encode()).hexdigest()
            
            if current_hash != self._system_prompt_hash:
                logger.error("⚠️ SECURITY ALERT: System prompt has been modified!")
                return False
            
            return True
        except Exception as e:
            logger.error(f"Error validating system prompt: {e}")
            return False
    
    def get_role_from_api_key(self, api_key: str) -> Optional[str]:
        """Extract role from API key"""
        if api_key == self.HR_API_KEY:
            return "hr"
        elif api_key == self.FINANCE_API_KEY:
            return "finance"
        return None
    
    def get_document_prefix(self, role: str) -> Optional[str]:
        """Get document prefix for a role"""
        if role == "hr":
            return self.HR_DOCUMENT_PREFIX
        elif role == "finance":
            return self.FINANCE_DOCUMENT_PREFIX
        return None

# Create global settings instance
settings = Settings()
