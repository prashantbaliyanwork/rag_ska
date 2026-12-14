"""
Seed/Ingestion Script for RAG Assistant
Incremental document loading with versioning and embedding generation
Uses DocumentLoader and SectionAwareChunker for robust document processing
"""

import os
import sys
import logging
import json
from datetime import datetime
from pathlib import Path
from typing import Optional
import hashlib

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sentence_transformers import SentenceTransformer
import pgvector.sqlalchemy as sqlvector
from pgvector.psycopg2 import register_vector

from src.services.document_loader import DocumentLoader
from src.services.chunker import SectionAwareChunker

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Environment
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://rag_user:rag_password@localhost:5433/rag_assistant")
DATA_DIR = Path("data/sample")
INGESTED_DIR = Path("data/ingested")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
EMBEDDING_DIMENSION = int(os.getenv("EMBEDDING_DIMENSION", "384"))
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "512"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "100"))
MIN_CHUNK_SIZE = int(os.getenv("MIN_CHUNK_SIZE", "100"))
DOCUMENT_VERSION_PREFIX = os.getenv("DOCUMENT_VERSION_PREFIX", "v")
EMBEDDING_VERSION = os.getenv("EMBEDDING_VERSION", "1")

class DocumentIngester:
    def __init__(self):
        self.engine = create_engine(DATABASE_URL)
        self.SessionLocal = sessionmaker(bind=self.engine)
        
        # Register pgvector type with psycopg2
        with self.engine.connect() as conn:
            register_vector(conn.connection.dbapi_connection)
        
        self.embedder = SentenceTransformer(EMBEDDING_MODEL)
        self.document_loader = DocumentLoader()
        self.chunker = SectionAwareChunker(
            min_chunk_size=MIN_CHUNK_SIZE,
            max_chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP
        )
        INGESTED_DIR.mkdir(parents=True, exist_ok=True)
        
    def get_file_hash(self, filepath: Path) -> str:
        """Generate SHA256 hash of file for change detection"""
        sha256_hash = hashlib.sha256()
        with open(filepath, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()
    
    def generate_embeddings(self, texts: list) -> list:
        """Generate embeddings for chunks"""
        logger.info(f"Generating embeddings for {len(texts)} chunks...")
        embeddings = self.embedder.encode(texts)
        logger.info("Embeddings generated")
        return embeddings.tolist()
    
    def should_reingest(self, filepath: Path, role: str) -> bool:
        """Check if document needs reingest based on hash"""
        # Extract base document name without version (e.g., hr_policy from hr_policy_v1.txt)
        filename_without_ext = filepath.stem  # e.g., hr_policy_v1
        base_name = '_'.join(filename_without_ext.split('_')[:-1]) if '_v' in filename_without_ext else filename_without_ext
        
        ingested_meta_file = INGESTED_DIR / f"{base_name}_meta.json"
        
        if not ingested_meta_file.exists():
            logger.info(f"No ingestion metadata for {filepath.name}, will ingest")
            return True
        
        try:
            with open(ingested_meta_file, 'r') as f:
                meta = json.load(f)
            
            current_hash = self.get_file_hash(filepath)
            
            if meta.get('file_hash') != current_hash:
                logger.info(f"{filepath.name} has changed (hash mismatch), will re-ingest")
                return True
            
            logger.info(f"{filepath.name} unchanged, skipping re-ingestion")
            return False
            
        except Exception as e:
            logger.warning(f"Could not read metadata for {filepath.name}: {e}, will re-ingest")
            return True
    
    def save_ingestion_metadata(self, filepath: Path, file_hash: str, role: str, chunk_count: int):
        """Save ingestion metadata for incremental updates"""
        meta = {
            'filename': filepath.name,
            'file_hash': file_hash,
            'role': role,
            'chunk_count': chunk_count,
            'ingested_at': datetime.utcnow().isoformat(),
            'embedding_version': EMBEDDING_VERSION,
            'embedding_model': EMBEDDING_MODEL
        }
        
        meta_file = INGESTED_DIR / f"{filepath.stem}_meta.json"
        with open(meta_file, 'w') as f:
            json.dump(meta, f, indent=2)
    
    def ingest_document(self, filepath: Path):
        """Ingest a single document"""
        logger.info(f"\n{'='*60}")
        logger.info(f"Processing: {filepath.name}")
        logger.info(f"{'='*60}")
        
        filename = filepath.name
        
        try:
            # Extract metadata from filename
            role = self.document_loader.extract_role_from_filename(filename)
            version = self.document_loader.extract_version_from_filename(filename)
            base_name = self.document_loader.extract_base_name(filename)
            
            # Check if should re-ingest
            if not self.should_reingest(filepath, role):
                logger.info(f"Skipping {filename} - no changes detected")
                return 0
            
            # Load document with format detection
            content, file_format = self.document_loader.load_document(filepath)
            logger.info(f"Loaded document as {file_format.upper()} format")
            
            # Chunk document
            chunks = self.chunker.chunk_document(
                content=content,
                document_name=filename,
                document_prefix=role,
                version=version,
                allowed_roles=[role],
                file_format=file_format
            )
            
            if not chunks:
                logger.warning(f"No chunks extracted from {filename}")
                return 0
            
            # Extract chunk texts for embedding
            chunk_texts = [chunk.content for chunk in chunks]
            
            # Generate embeddings
            embeddings = self.generate_embeddings(chunk_texts)
            
            # Insert into database
            session = self.SessionLocal()
            try:
                # For new versions, mark old versions as inactive (optional)
                # This ensures only latest version is used for retrieval
                session.execute(
                    text("""
                    UPDATE document_chunks 
                    SET is_active = FALSE
                    WHERE chunk_id LIKE :pattern AND is_active = TRUE
                    """),
                    {"pattern": f"{base_name}_%"}
                )
                
                # Insert document record
                doc_id = session.execute(
                    text("""
                    INSERT INTO documents (document_name, document_prefix, role, version, file_path, chunk_count)
                    VALUES (:name, :prefix, :role, :version, :path, :count)
                    ON CONFLICT (document_name) DO UPDATE SET 
                        version = :version, 
                        chunk_count = :count, 
                        upload_date = NOW()
                    RETURNING id
                    """),
                    {
                        "name": filename,
                        "prefix": role,
                        "role": role,
                        "version": version,
                        "path": str(filepath),
                        "count": len(chunks)
                    }
                ).scalar()
                
                session.commit()
                
                # Insert chunks with embeddings
                for idx, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                    session.execute(
                        text("""
                        INSERT INTO document_chunks 
                        (chunk_id, document_id, section_title, content, embedding, allowed_roles, document_prefix, version, is_active, metadata)
                        VALUES (:chunk_id, :doc_id, :section, :content, :embedding, :roles, :prefix, :version, TRUE, :metadata)
                        """),
                        {
                            "chunk_id": chunk.chunk_id,
                            "doc_id": doc_id,
                            "section": chunk.section_title,
                            "content": chunk.content,
                            "embedding": embedding,  # Pass list directly, psycopg2 will handle it
                            "roles": chunk.allowed_roles,
                            "prefix": chunk.document_prefix,
                            "version": chunk.version,
                            "metadata": json.dumps(chunk.metadata)
                        }
                    )
                
                session.commit()
                logger.info(f"✓ Ingested {len(chunks)} chunks from {filename} ({version})")
                
                # Save ingestion metadata
                file_hash = self.get_file_hash(filepath)
                self.save_ingestion_metadata(filepath, file_hash, role, len(chunks))
                
                return len(chunks)
                
            finally:
                session.close()
                
        except ValueError as e:
            logger.error(f"✗ Validation error processing {filename}: {str(e)}", exc_info=True)
            return 0
        except Exception as e:
            logger.error(f"✗ Error ingesting {filename}: {str(e)}", exc_info=True)
            return 0
    
    def run(self):
        """Run ingestion for all documents"""
        logger.info("Starting Document Ingestion and Seed Process")
        logger.info(f"Data directory: {DATA_DIR}")
        logger.info(f"Embedding model: {EMBEDDING_MODEL}")
        logger.info(f"Embedding dimension: {EMBEDDING_DIMENSION}")
        
        if not DATA_DIR.exists():
            logger.warning(f"Data directory does not exist: {DATA_DIR}")
            return
        
        # Find all text files
        documents = list(DATA_DIR.glob("*.txt")) + list(DATA_DIR.glob("*.pdf"))
        
        if not documents:
            logger.warning(f"No documents found in {DATA_DIR}")
            return
        
        logger.info(f"Found {len(documents)} documents to process")
        
        total_chunks = 0
        for doc_path in sorted(documents):
            chunks = self.ingest_document(doc_path)
            total_chunks += chunks
        
        logger.info(f"\n{'='*60}")
        logger.info(f"Ingestion Complete")
        logger.info(f"Total chunks created/updated: {total_chunks}")
        logger.info(f"{'='*60}\n")

if __name__ == "__main__":
    ingester = DocumentIngester()
    ingester.run()
