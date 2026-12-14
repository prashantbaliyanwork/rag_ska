"""
Database initialization and session management
"""

import logging
import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import NullPool

from src.config.settings import settings

logger = logging.getLogger(__name__)

# Create database engine
engine = create_engine(
    settings.DATABASE_URL,
    poolclass=NullPool,
    echo=False
)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db() -> Session:
    """Get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    """Initialize database schema and extensions"""
    logger.info("Initializing database...")
    
    try:
        with engine.begin() as connection:
            # Enable pgvector extension
            connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            logger.info("✓ pgvector extension enabled")
            
            # Enable pg_trgm for text search
            connection.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
            logger.info("✓ pg_trgm extension enabled")
        
        # Run schema initialization from SQL file if it exists
        schema_path = 'migrations/schema.sql'
        if os.path.exists(schema_path):
            with engine.begin() as connection:
                with open(schema_path, 'r') as f:
                    schema_sql = f.read()
                    statements = schema_sql.split(';')
                    for statement in statements:
                        statement = statement.strip()
                        if statement and not statement.startswith('--'):
                            try:
                                connection.execute(text(statement))
                            except Exception as e:
                                if "already exists" not in str(e):
                                    logger.warning(f"Statement warning: {e}")
            logger.info("✓ Schema initialized from file")
        else:
            logger.info("✓ Schema file not found (assumed already initialized by PostgreSQL)")
        
        logger.info("✓ Database initialization complete")
        
    except Exception as e:
        logger.error(f"✗ Database initialization failed: {e}")
        raise

def close_db():
    """Close database connection"""
    engine.dispose()
