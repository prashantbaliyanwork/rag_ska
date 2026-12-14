"""
Section-Aware Chunker Service
Splits documents into logical chunks based on sections, headers, and boundaries
"""

import logging
import re
from typing import List, Tuple, Optional
from datetime import datetime

from src.models.document import DocumentChunk

logger = logging.getLogger(__name__)


class SectionAwareChunker:
    """
    Chunks documents while preserving section boundaries.
    
    Features:
    - Section-aware splitting based on headers (## for Markdown/text)
    - Respects logical boundaries (page breaks, section markers)
    - Preserves hierarchy with section titles
    - Applies minimum chunk size to avoid small fragments
    - Maintains metadata with each chunk
    """
    
    def __init__(
        self,
        min_chunk_size: int = 100,
        max_chunk_size: int = 2048,
        chunk_overlap: int = 100
    ):
        """
        Initialize chunker.
        
        Args:
            min_chunk_size: Minimum chunk size in characters (default: 100)
            max_chunk_size: Maximum chunk size in characters (default: 2048)
            chunk_overlap: Characters to overlap between chunks (default: 100)
        """
        self.min_chunk_size = min_chunk_size
        self.max_chunk_size = max_chunk_size
        self.chunk_overlap = chunk_overlap
    
    def chunk_document(
        self,
        content: str,
        document_name: str,
        document_prefix: str,
        version: str,
        allowed_roles: List[str],
        file_format: str = 'txt'
    ) -> List[DocumentChunk]:
        """
        Chunk a document into sections with metadata.
        
        Args:
            content: Document content text
            document_name: Original filename
            document_prefix: Role prefix (e.g., 'hr', 'finance')
            version: Document version (e.g., 'v1', 'v2')
            allowed_roles: List of roles that can access this document
            file_format: Document format ('txt', 'pdf', 'docx')
            
        Returns:
            List of DocumentChunk objects with metadata attached
        """
        logger.debug(f"Chunking document: {document_name} ({document_prefix}/{version})")
        
        # First level: split by major sections (## headers)
        sections = self._split_by_major_sections(content, file_format)
        
        chunks = []
        chunk_index = 0
        
        for section_title, section_content in sections:
            # Further split large sections if needed
            sub_chunks = self._split_large_section(section_content)
            
            for sub_chunk in sub_chunks:
                # Skip chunks that are too small
                if len(sub_chunk.strip()) < self.min_chunk_size:
                    logger.debug(
                        f"Skipping chunk (too small: {len(sub_chunk)} chars) "
                        f"in section '{section_title}'"
                    )
                    continue
                
                # Create chunk ID
                base_name = self._extract_base_name(document_name)
                chunk_id = f"{base_name}_{version}_{chunk_index}"
                
                # Create DocumentChunk object
                chunk = DocumentChunk(
                    chunk_id=chunk_id,
                    document_name=document_name,
                    section_title=section_title,
                    content=sub_chunk,
                    document_prefix=document_prefix,
                    allowed_roles=allowed_roles,
                    version=version,
                    created_at=datetime.utcnow()
                )
                
                chunks.append(chunk)
                chunk_index += 1
        
        logger.info(
            f"Created {len(chunks)} chunks from {document_name} "
            f"({document_prefix}/{version})"
        )
        
        return chunks
    
    def _split_by_major_sections(
        self,
        content: str,
        file_format: str
    ) -> List[Tuple[str, str]]:
        """
        Split document by major section headers.
        
        For text/markdown files: uses ## headers
        For PDF: uses page breaks and --- markers
        For DOCX: uses heading levels
        
        Args:
            content: Document content
            file_format: Format of the document
            
        Returns:
            List of (section_title, section_content) tuples
        """
        sections = []
        
        if file_format == 'pdf':
            sections = self._split_pdf_sections(content)
        elif file_format == 'docx':
            sections = self._split_docx_sections(content)
        else:
            # Default text/markdown splitting
            sections = self._split_text_sections(content)
        
        # Filter out empty sections
        sections = [
            (title, text.strip())
            for title, text in sections
            if text.strip()
        ]
        
        return sections
    
    def _split_text_sections(self, content: str) -> List[Tuple[str, str]]:
        """
        Split text content by ## headers (Markdown style).
        
        Pattern: ## Section Title
        """
        sections = []
        lines = content.split('\n')
        
        current_section = "Introduction"
        current_content = []
        
        for line in lines:
            # Check for ## header (level 2)
            if line.startswith('## '):
                # Save previous section
                if current_content:
                    section_text = '\n'.join(current_content).strip()
                    sections.append((current_section, section_text))
                
                # Start new section
                current_section = line.lstrip('#').strip()
                current_content = []
            else:
                current_content.append(line)
        
        # Add final section
        if current_content:
            section_text = '\n'.join(current_content).strip()
            sections.append((current_section, section_text))
        
        return sections
    
    def _split_pdf_sections(self, content: str) -> List[Tuple[str, str]]:
        """
        Split PDF content by page breaks.
        
        Pattern: --- Page N ---
        """
        sections = []
        page_pattern = r'\n--- Page \d+ ---\n'
        
        # Split by page markers
        pages = re.split(page_pattern, content)
        
        for idx, page_content in enumerate(pages):
            if page_content.strip():
                section_title = f"Page {idx + 1}"
                sections.append((section_title, page_content.strip()))
        
        # If no pages found, treat entire content as one section
        if not sections:
            sections = [("Document", content)]
        
        return sections
    
    def _split_docx_sections(self, content: str) -> List[Tuple[str, str]]:
        """
        Split DOCX content - simple approach using line breaks and structure.
        """
        # For now, treat as text sections
        # In a real implementation, we'd preserve heading levels from python-docx
        return self._split_text_sections(content)
    
    def _split_large_section(self, section_content: str) -> List[str]:
        """
        Further split sections that exceed max_chunk_size.
        
        Uses sentence-aware splitting to maintain semantic boundaries.
        
        Args:
            section_content: Content of a section
            
        Returns:
            List of chunks (or single chunk if under max_chunk_size)
        """
        if len(section_content) <= self.max_chunk_size:
            return [section_content]
        
        chunks = []
        sentences = self._split_into_sentences(section_content)
        
        current_chunk = []
        current_size = 0
        
        for sentence in sentences:
            sentence_size = len(sentence)
            
            # If single sentence exceeds max size, add it anyway (don't discard)
            if sentence_size > self.max_chunk_size:
                if current_chunk:
                    # Flush current chunk
                    chunk_text = ' '.join(current_chunk).strip()
                    if len(chunk_text) > 0:
                        chunks.append(chunk_text)
                    current_chunk = []
                    current_size = 0
                
                # Add the large sentence as its own chunk
                chunks.append(sentence.strip())
                continue
            
            # If adding this sentence would exceed max size, start new chunk
            if current_size + sentence_size + 1 > self.max_chunk_size:
                if current_chunk:
                    # Flush current chunk
                    chunk_text = ' '.join(current_chunk).strip()
                    chunks.append(chunk_text)
                    
                    # Add overlap from end of current chunk
                    current_chunk = self._get_overlap_text(chunk_text)
                    current_size = sum(len(s) for s in current_chunk)
            
            # Add sentence to current chunk
            current_chunk.append(sentence)
            current_size += sentence_size + 1
        
        # Add final chunk
        if current_chunk:
            chunk_text = ' '.join(current_chunk).strip()
            if len(chunk_text) > 0:
                chunks.append(chunk_text)
        
        return chunks
    
    def _split_into_sentences(self, text: str) -> List[str]:
        """
        Split text into sentences.
        
        Uses regex to identify sentence boundaries.
        """
        # Simple sentence splitting on . ! ? followed by space and capital letter
        # This is a basic approach; for production, use a proper NLP library
        sentences = re.split(r'(?<=[.!?])\s+(?=[A-Z])', text)
        
        # Clean up and filter
        sentences = [s.strip() for s in sentences if s.strip()]
        
        return sentences
    
    def _get_overlap_text(self, chunk_text: str) -> List[str]:
        """
        Extract the last N characters from chunk to use as overlap.
        
        Returns sentences that form the overlap.
        """
        if len(chunk_text) < self.chunk_overlap:
            return []
        
        overlap_start = len(chunk_text) - self.chunk_overlap
        overlap_text = chunk_text[overlap_start:].strip()
        
        # Find the first complete sentence in overlap
        sentences = self._split_into_sentences(overlap_text)
        
        # Return first sentence if available
        return sentences[:1] if sentences else []
    
    def _extract_base_name(self, filename: str) -> str:
        """
        Extract base document name without version and extension.
        
        Examples:
        - hr_policy_v1.txt → 'hr_policy'
        - finance_guidelines_v2.pdf → 'finance_guidelines'
        """
        # Remove extension
        name_without_ext = filename.rsplit('.', 1)[0]
        
        # Remove version pattern (_vN)
        base_name = re.sub(r'_v\d+$', '', name_without_ext, flags=re.IGNORECASE)
        
        return base_name
