#!/usr/bin/env python3
"""
Document Loader Script for RAG Assistant Knowledge Base

This script loads documents from data/sample/ into the vector database with:
- Document format detection (PDF, TXT, DOCX)
- Role prefix extraction (hr_*, finance_*)
- Version extraction from filenames
- Embedding generation
- Storage in PostgreSQL + pgvector

Usage:
    python scripts/load_documents.py
    python scripts/load_documents.py --data-dir custom/path
    python scripts/load_documents.py --clear  # Clear existing documents first
"""

import os
import sys
import argparse
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Tuple

# Add src directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config.settings import Settings
from src.db.database import init_db, get_db
from src.db.vector_store import VectorStore
from src.services.document_loader import DocumentLoader
from src.services.chunker import SectionAwareChunker
from src.services.embeddings import EmbeddingService
from src.models.document import DocumentChunk

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DocumentProcessor:
    """Process and load documents into vector database"""
    
    VALID_ROLES = ["hr", "finance"]
    
    def __init__(self, data_dir: str = None):
        self.settings = Settings()
        self.data_dir = Path(data_dir) if data_dir else Path("data/sample")
        self.vector_store = VectorStore()
        self.chunker = SectionAwareChunker()
        self.loader = DocumentLoader()
        self.embedding_service = EmbeddingService()
        
    def extract_role_from_filename(self, filename: str) -> str:
        """Extract role (hr/finance) from document filename.
        
        Examples:
            - hr_policy_v1.txt -> "hr"
            - finance_guidelines_v2.pdf -> "finance"
        """
        for role in self.VALID_ROLES:
            if filename.lower().startswith(f"{role}_"):
                return role
        return None
    
    def extract_version_from_filename(self, filename: str) -> str:
        """Extract version from filename.
        
        Examples:
            - hr_policy_v1.txt -> "v1"
            - finance_guidelines_2024-01-15.pdf -> "2024-01-15"
        """
        # Try v-prefixed version (v1, v2, etc.)
        import re
        match = re.search(r'v(\d+)', filename)
        if match:
            return f"v{match.group(1)}"
        
        # Try date format (YYYY-MM-DD)
        match = re.search(r'(\d{4}-\d{2}-\d{2})', filename)
        if match:
            return match.group(1)
        
        # Default: use current date
        return datetime.now().strftime("%Y-%m-%d")
    
    def process_document(self, filepath: Path) -> Dict:
        """Process a single document file.
        
        Returns:
            dict with keys: status, filename, role, version, chunks_count, error
        """
        filename = filepath.name
        logger.info(f"Processing: {filename}")
        
        try:
            # Extract role
            role = self.extract_role_from_filename(filename)
            if not role:
                return {
                    "status": "skipped",
                    "filename": filename,
                    "error": f"Unknown role prefix. Expected: {', '.join(self.VALID_ROLES)}"
                }
            
            # Extract version
            version = self.extract_version_from_filename(filename)
            
            # Load document content
            logger.info(f"  Loading document content...")
            content = self.loader.load_document(filepath)
            
            if not content or len(content.strip()) == 0:
                return {
                    "status": "skipped",
                    "filename": filename,
                    "role": role,
                    "version": version,
                    "error": "Document is empty"
                }
            
            # Chunk document
            logger.info(f"  Chunking document...")
            chunks = self.chunker.chunk_document(
                content=content,
                document_name=filename,
                document_prefix=role,
                metadata={
                    "role": role,
                    "version": version,
                    "original_file": filename,
                    "loaded_at": datetime.now().isoformat()
                }
            )
            
            if not chunks:
                return {
                    "status": "skipped",
                    "filename": filename,
                    "role": role,
                    "version": version,
                    "error": "No chunks created from document"
                }
            
            logger.info(f"  Generated {len(chunks)} chunks")
            
            # Generate embeddings
            logger.info(f"  Generating embeddings ({len(chunks)} chunks)...")
            texts = [chunk.content for chunk in chunks]
            embeddings = self.embedding_service.generate_embeddings_batch(texts)
            
            # Attach embeddings to chunks
            for chunk, embedding in zip(chunks, embeddings):
                chunk.embedding = embedding
            
            # Store in vector database
            logger.info(f"  Storing chunks in vector database...")
            stored_count = self.vector_store.insert_chunks_batch(chunks)
            
            logger.info(f"  ✓ Successfully loaded: {filename} ({stored_count} chunks)")
            
            return {
                "status": "loaded",
                "filename": filename,
                "role": role,
                "version": version,
                "chunks_count": stored_count
            }
            
        except Exception as e:
            logger.error(f"  ✗ Error processing {filename}: {str(e)}")
            return {
                "status": "error",
                "filename": filename,
                "error": str(e)
            }
    
    def load_all_documents(self, clear_existing: bool = False) -> None:
        """Load all documents from data directory."""
        
        # Initialize database
        logger.info("Initializing database...")
        try:
            init_db()
            logger.info("✓ Database initialized")
        except Exception as e:
            logger.error(f"✗ Database initialization failed: {e}")
            raise
        
        # Verify data directory exists
        if not self.data_dir.exists():
            logger.error(f"✗ Data directory not found: {self.data_dir}")
            sys.exit(1)
        
        # Clear existing documents if requested
        if clear_existing:
            logger.warning("Clearing existing documents from vector database...")
            try:
                self.vector_store.clear_all()
                logger.info("✓ Cleared existing documents")
            except Exception as e:
                logger.warning(f"Could not clear existing documents: {e}")
        
        # Find all document files
        supported_extensions = {".txt", ".pdf", ".docx", ".doc"}
        document_files = [
            f for f in self.data_dir.iterdir()
            if f.is_file() and f.suffix.lower() in supported_extensions
        ]
        
        if not document_files:
            logger.warning(f"No document files found in {self.data_dir}")
            return
        
        logger.info(f"Found {len(document_files)} document(s) to process")
        
        # Process each document
        results = []
        for filepath in sorted(document_files):
            result = self.process_document(filepath)
            results.append(result)
        
        # Print summary
        print("\n" + "="*70)
        print("DOCUMENT LOADING SUMMARY")
        print("="*70)
        
        loaded_count = sum(1 for r in results if r["status"] == "loaded")
        skipped_count = sum(1 for r in results if r["status"] == "skipped")
        error_count = sum(1 for r in results if r["status"] == "error")
        
        for result in results:
            if result["status"] == "loaded":
                role = result.get("role", "?")
                version = result.get("version", "?")
                chunks = result.get("chunks_count", 0)
                print(f"✓ {result['filename']:40} ({role}, v{version}, {chunks} chunks)")
            elif result["status"] == "skipped":
                reason = result.get("error", "Unknown reason")
                print(f"⊘ {result['filename']:40} (Skipped: {reason})")
            elif result["status"] == "error":
                reason = result.get("error", "Unknown error")
                print(f"✗ {result['filename']:40} (Error: {reason})")
        
        print("="*70)
        print(f"Summary: {loaded_count} loaded, {skipped_count} skipped, {error_count} error(s)")
        print("="*70)
        
        # Verify storage
        try:
            stats = self.vector_store.get_storage_stats()
            print(f"\nVector Database Stats:")
            print(f"  Total chunks: {stats.get('total_chunks', 'N/A')}")
            print(f"  Embedding dimension: {stats.get('embedding_dim', 'N/A')}")
            print(f"  Storage size: {stats.get('storage_size', 'N/A')}")
        except Exception as e:
            logger.warning(f"Could not retrieve storage stats: {e}")
        
        if error_count > 0:
            sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Load documents into RAG Assistant vector database"
    )
    parser.add_argument(
        "--data-dir",
        default="data/sample",
        help="Path to documents directory (default: data/sample)"
    )
    parser.add_argument(
        "--clear",
        action="store_true",
        help="Clear existing documents before loading"
    )
    
    args = parser.parse_args()
    
    processor = DocumentProcessor(data_dir=args.data_dir)
    processor.load_all_documents(clear_existing=args.clear)


if __name__ == "__main__":
    main()
