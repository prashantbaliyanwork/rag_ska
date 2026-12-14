"""
Document data models for RAG Assistant
"""

from dataclasses import dataclass, asdict
from typing import List, Optional
from datetime import datetime


@dataclass
class DocumentChunk:
    """
    Represents a chunked section of a document with metadata.
    
    This model is used to store document chunks in the database and
    is associated with version tracking and role-based access control.
    """
    chunk_id: str
    """Unique identifier for the chunk (format: base_name_version_index)"""
    
    document_name: str
    """Original filename of the document"""
    
    section_title: str
    """Title of the section (extracted from headers)"""
    
    content: str
    """The actual text content of the chunk"""
    
    document_prefix: str
    """Role prefix extracted from filename (e.g., 'hr', 'finance')"""
    
    allowed_roles: List[str]
    """List of roles that can access this chunk"""
    
    version: str
    """Document version extracted from filename (e.g., 'v1', 'v2')"""
    
    created_at: Optional[datetime] = None
    """Timestamp when the chunk was created"""
    
    metadata: dict = None
    """Additional metadata including document_name, section_title, version, created_at"""
    
    def __post_init__(self):
        """Initialize default values"""
        if self.created_at is None:
            self.created_at = datetime.utcnow()
        
        if self.metadata is None:
            self.metadata = {
                "document_name": self.document_name,
                "section_title": self.section_title,
                "document_prefix": self.document_prefix,
                "version": self.version,
                "created_at": self.created_at.isoformat() if self.created_at else None,
                "allowed_roles": self.allowed_roles
            }
    
    def to_dict(self) -> dict:
        """Convert to dictionary"""
        data = asdict(self)
        if self.created_at:
            data['created_at'] = self.created_at.isoformat()
        return data
