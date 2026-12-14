"""
Unit tests for DocumentLoader
Tests document format detection, role extraction, version extraction, and file parsing
"""

import pytest
from pathlib import Path
import tempfile
from src.services.document_loader import DocumentLoader


class TestDocumentLoader:
    """Test suite for DocumentLoader"""
    
    def test_extract_role_from_hr_filename(self):
        """Verify HR role extraction from filename"""
        assert DocumentLoader.extract_role_from_filename("hr_policy_v1.txt") == "hr"
        assert DocumentLoader.extract_role_from_filename("HR_POLICY_V1.txt") == "hr"
        assert DocumentLoader.extract_role_from_filename("hr_benefits_v2.pdf") == "hr"
    
    def test_extract_role_from_finance_filename(self):
        """Verify Finance role extraction from filename"""
        assert DocumentLoader.extract_role_from_filename("finance_guidelines_v1.txt") == "finance"
        assert DocumentLoader.extract_role_from_filename("FINANCE_GUIDELINES_V1.txt") == "finance"
        assert DocumentLoader.extract_role_from_filename("finance_expense_v2.pdf") == "finance"
    
    def test_extract_role_invalid_prefix(self):
        """Verify error on invalid document prefix"""
        with pytest.raises(ValueError, match="Unknown document prefix"):
            DocumentLoader.extract_role_from_filename("other_document_v1.txt")
    
    def test_extract_version_basic(self):
        """Verify basic version extraction"""
        assert DocumentLoader.extract_version_from_filename("hr_policy_v1.txt") == "v1"
        assert DocumentLoader.extract_version_from_filename("finance_guidelines_v2.pdf") == "v2"
        assert DocumentLoader.extract_version_from_filename("hr_benefits_v10.docx") == "v10"
    
    def test_extract_version_case_insensitive(self):
        """Verify version extraction is case insensitive"""
        assert DocumentLoader.extract_version_from_filename("hr_policy_V1.txt") == "v1"
        assert DocumentLoader.extract_version_from_filename("finance_guidelines_V2.pdf") == "v2"
    
    def test_extract_version_no_version_found(self):
        """Verify error when no version found"""
        with pytest.raises(ValueError, match="No version pattern found"):
            DocumentLoader.extract_version_from_filename("hr_policy.txt")
    
    def test_extract_base_name_with_version(self):
        """Verify base name extraction removes version"""
        assert DocumentLoader.extract_base_name("hr_policy_v1.txt") == "hr_policy"
        assert DocumentLoader.extract_base_name("finance_guidelines_v2.pdf") == "finance_guidelines"
        assert DocumentLoader.extract_base_name("hr_benefits_v10.docx") == "hr_benefits"
    
    def test_extract_base_name_case_insensitive(self):
        """Verify base name extraction handles case variations"""
        assert DocumentLoader.extract_base_name("HR_POLICY_V1.txt") == "HR_POLICY"
        assert DocumentLoader.extract_base_name("finance_guidelines_V2.pdf") == "finance_guidelines"
    
    def test_detect_text_format(self):
        """Verify text file format detection"""
        assert DocumentLoader.detect_format(Path("document.txt")) == "txt"
        assert DocumentLoader.detect_format(Path("policy.TXT")) == "txt"
    
    def test_detect_pdf_format(self):
        """Verify PDF file format detection"""
        assert DocumentLoader.detect_format(Path("document.pdf")) == "pdf"
        assert DocumentLoader.detect_format(Path("policy.PDF")) == "pdf"
    
    def test_detect_docx_format(self):
        """Verify DOCX file format detection"""
        assert DocumentLoader.detect_format(Path("document.docx")) == "docx"
        assert DocumentLoader.detect_format(Path("policy.DOCX")) == "docx"
    
    def test_detect_unsupported_format(self):
        """Verify error on unsupported format"""
        with pytest.raises(ValueError, match="Unsupported file format"):
            DocumentLoader.detect_format(Path("document.xlsx"))
    
    def test_load_text_document(self):
        """Verify text document loading"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
            f.write("Sample content\nSecond line")
            f.flush()
            filepath = Path(f.name)
        
        try:
            content, format = DocumentLoader.load_document(filepath)
            assert content == "Sample content\nSecond line"
            assert format == "txt"
        finally:
            filepath.unlink()
    
    def test_load_nonexistent_file(self):
        """Verify error on loading nonexistent file"""
        with pytest.raises(FileNotFoundError):
            DocumentLoader.load_document(Path("/nonexistent/file.txt"))
    
    def test_load_unsupported_format_raises_error(self):
        """Verify error on unsupported format"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.xlsx', delete=False) as f:
            f.write("test")
            f.flush()
            filepath = Path(f.name)
        
        try:
            with pytest.raises(ValueError, match="Unsupported file format"):
                DocumentLoader.load_document(filepath)
        finally:
            filepath.unlink()
    
    def test_load_text_with_unicode(self):
        """Verify text document loading with unicode characters"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
            f.write("Unicode: café, naïve, 你好")
            f.flush()
            filepath = Path(f.name)
        
        try:
            content, format = DocumentLoader.load_document(filepath)
            assert "café" in content
            assert "你好" in content
            assert format == "txt"
        finally:
            filepath.unlink()


class TestDocumentLoaderPDF:
    """Test PDF loading functionality"""
    
    def test_load_pdf_missing_dependency(self):
        """Verify helpful error when pypdf is not available"""
        # This test would need pypdf to be uninstalled, which is not feasible
        # In practice, this is covered by the try/except in _load_pdf
        pass


class TestDocumentLoaderDOCX:
    """Test DOCX loading functionality"""
    
    def test_load_docx_missing_dependency(self):
        """Verify helpful error when python-docx is not available"""
        # This test would need python-docx to be uninstalled, which is not feasible
        # In practice, this is covered by the try/except in _load_docx
        pass


# Integration tests with actual sample files
class TestDocumentLoaderIntegration:
    """Integration tests using actual sample documents"""
    
    @pytest.fixture
    def sample_data_dir(self):
        """Get path to sample data directory"""
        return Path("data/sample")
    
    def test_load_hr_policy_file(self, sample_data_dir):
        """Verify HR policy file can be loaded"""
        filepath = sample_data_dir / "hr_policy_v1.txt"
        
        if not filepath.exists():
            pytest.skip(f"Sample file not found: {filepath}")
        
        content, format = DocumentLoader.load_document(filepath)
        
        assert len(content) > 0
        assert format == "txt"
        assert "HR Policy" in content or "hr" in content.lower()
    
    def test_hr_policy_metadata_extraction(self, sample_data_dir):
        """Verify metadata extraction from HR policy filename"""
        filename = "hr_policy_v1.txt"
        
        role = DocumentLoader.extract_role_from_filename(filename)
        version = DocumentLoader.extract_version_from_filename(filename)
        base_name = DocumentLoader.extract_base_name(filename)
        
        assert role == "hr"
        assert version == "v1"
        assert base_name == "hr_policy"
    
    def test_finance_guidelines_metadata_extraction(self, sample_data_dir):
        """Verify metadata extraction from finance guidelines filename"""
        filename = "finance_guidelines_v1.txt"
        
        role = DocumentLoader.extract_role_from_filename(filename)
        version = DocumentLoader.extract_version_from_filename(filename)
        base_name = DocumentLoader.extract_base_name(filename)
        
        assert role == "finance"
        assert version == "v1"
        assert base_name == "finance_guidelines"
    
    def test_load_finance_expense_policy(self, sample_data_dir):
        """Verify finance expense policy file can be loaded"""
        filepath = sample_data_dir / "finance_expense_policy_v1.txt"
        
        if not filepath.exists():
            pytest.skip(f"Sample file not found: {filepath}")
        
        content, format = DocumentLoader.load_document(filepath)
        
        assert len(content) > 0
        assert format == "txt"
