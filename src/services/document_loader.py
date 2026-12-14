"""
Document Loader Service
Handles loading and parsing of different document formats (TXT, PDF, DOCX)
"""

import logging
from pathlib import Path
from typing import Optional, Tuple
import re

logger = logging.getLogger(__name__)


class DocumentLoader:
    """Loads and parses documents in various formats"""
    
    @staticmethod
    def load_document(filepath: Path) -> Tuple[str, str]:
        """
        Load a document from file and return (content, file_format)
        
        Args:
            filepath: Path to the document file
            
        Returns:
            Tuple of (content, format) where format is one of: 'txt', 'pdf', 'docx'
            
        Raises:
            ValueError: If file format is not supported
            FileNotFoundError: If file does not exist
        """
        if not filepath.exists():
            raise FileNotFoundError(f"Document not found: {filepath}")
        
        file_ext = filepath.suffix.lower()
        
        if file_ext == '.txt':
            return DocumentLoader._load_text(filepath), 'txt'
        elif file_ext == '.pdf':
            return DocumentLoader._load_pdf(filepath), 'pdf'
        elif file_ext == '.docx':
            return DocumentLoader._load_docx(filepath), 'docx'
        else:
            raise ValueError(f"Unsupported file format: {file_ext}")
    
    @staticmethod
    def _load_text(filepath: Path) -> str:
        """Load plain text document"""
        logger.debug(f"Loading text document: {filepath.name}")
        with open(filepath, 'r', encoding='utf-8') as f:
            return f.read()
    
    @staticmethod
    def _load_pdf(filepath: Path) -> str:
        """
        Load PDF document using pypdf
        
        Args:
            filepath: Path to PDF file
            
        Returns:
            Extracted text content
        """
        try:
            from pypdf import PdfReader
        except ImportError:
            raise ImportError("pypdf is required for PDF support. Install with: pip install pypdf")
        
        logger.debug(f"Loading PDF document: {filepath.name}")
        
        text_content = []
        try:
            reader = PdfReader(filepath)
            
            for page_num, page in enumerate(reader.pages):
                text = page.extract_text()
                if text:
                    # Add page break indicator for section awareness
                    if page_num > 0:
                        text_content.append(f"\n--- Page {page_num + 1} ---\n")
                    text_content.append(text)
            
            return '\n'.join(text_content)
        
        except Exception as e:
            logger.error(f"Error reading PDF {filepath.name}: {e}")
            raise ValueError(f"Failed to read PDF: {e}")
    
    @staticmethod
    def _load_docx(filepath: Path) -> str:
        """
        Load DOCX document using python-docx
        
        Args:
            filepath: Path to DOCX file
            
        Returns:
            Extracted text content with structure preserved
        """
        try:
            from docx import Document
        except ImportError:
            raise ImportError("python-docx is required for DOCX support. Install with: pip install python-docx")
        
        logger.debug(f"Loading DOCX document: {filepath.name}")
        
        text_content = []
        try:
            doc = Document(filepath)
            
            for element in doc.element.body:
                # Handle paragraphs
                if element.tag.endswith('p'):
                    para = element
                    text = para.text
                    if text:
                        text_content.append(text)
                
                # Handle tables
                elif element.tag.endswith('tbl'):
                    table = element
                    for row in table.tbl.tr_lst:
                        row_text = []
                        for cell in row.tc_lst:
                            cell_text = ''.join(node.text for node in cell.iter())
                            row_text.append(cell_text)
                        text_content.append(' | '.join(row_text))
            
            return '\n'.join(text_content)
        
        except Exception as e:
            logger.error(f"Error reading DOCX {filepath.name}: {e}")
            raise ValueError(f"Failed to read DOCX: {e}")
    
    @staticmethod
    def extract_role_from_filename(filename: str) -> str:
        """
        Extract role from filename prefix.
        
        Supported prefixes:
        - hr_* → 'hr'
        - finance_* → 'finance'
        
        Args:
            filename: Document filename (e.g., 'hr_policy_v1.txt')
            
        Returns:
            Role string (e.g., 'hr', 'finance')
            
        Raises:
            ValueError: If prefix is not recognized
        """
        filename_lower = filename.lower()
        
        if filename_lower.startswith('hr_'):
            return 'hr'
        elif filename_lower.startswith('finance_'):
            return 'finance'
        else:
            raise ValueError(
                f"Unknown document prefix in {filename}. "
                "Expected filename to start with 'hr_' or 'finance_'"
            )
    
    @staticmethod
    def extract_version_from_filename(filename: str) -> str:
        """
        Extract version from filename.
        
        Looks for pattern like 'vN' where N is a number.
        Examples:
        - hr_policy_v1.txt → 'v1'
        - finance_guidelines_v2.pdf → 'v2'
        
        Args:
            filename: Document filename
            
        Returns:
            Version string (e.g., 'v1', 'v2')
            
        Raises:
            ValueError: If no valid version pattern found
        """
        # Remove file extension
        name_without_ext = filename.rsplit('.', 1)[0]
        
        # Look for _vN pattern (case-insensitive)
        match = re.search(r'_v(\d+)$', name_without_ext, re.IGNORECASE)
        if match:
            return f'v{match.group(1)}'
        
        # Alternative: look for vN pattern anywhere
        match = re.search(r'v(\d+)', filename, re.IGNORECASE)
        if match:
            return f'v{match.group(1)}'
        
        raise ValueError(
            f"No version pattern found in {filename}. "
            "Expected filename to contain 'vN' where N is a number (e.g., v1, v2)"
        )
    
    @staticmethod
    def extract_base_name(filename: str) -> str:
        """
        Extract base document name without version and extension.
        
        Examples:
        - hr_policy_v1.txt → 'hr_policy'
        - finance_guidelines_v2.pdf → 'finance_guidelines'
        
        Args:
            filename: Document filename
            
        Returns:
            Base name without version and extension
        """
        # Remove extension
        name_without_ext = filename.rsplit('.', 1)[0]
        
        # Remove version pattern (_vN)
        base_name = re.sub(r'_v\d+$', '', name_without_ext, flags=re.IGNORECASE)
        
        return base_name
    
    @staticmethod
    def detect_format(filepath: Path) -> str:
        """
        Detect document format based on file extension.
        
        Args:
            filepath: Path to document
            
        Returns:
            Format string: 'txt', 'pdf', or 'docx'
            
        Raises:
            ValueError: If format is not supported
        """
        file_ext = filepath.suffix.lower()
        
        if file_ext == '.txt':
            return 'txt'
        elif file_ext == '.pdf':
            return 'pdf'
        elif file_ext == '.docx':
            return 'docx'
        else:
            raise ValueError(f"Unsupported file format: {file_ext}")
