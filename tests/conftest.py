"""
Pytest configuration and fixtures
Handles database setup and teardown for tests
"""

import pytest
import logging
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

logger = logging.getLogger(__name__)


def pytest_configure(config):
    """Configure pytest"""
    # Set up logging for tests
    logging.basicConfig(level=logging.INFO)


def pytest_configure(config):
    """Configure pytest"""
    # Set up logging for tests
    logging.basicConfig(level=logging.INFO)


@pytest.fixture(scope="session")
def test_db_engine():
    """
    Create test database engine
    Uses SQLite for unit tests if PostgreSQL is not available
    """
    from src.config.settings import settings
    
    # Try to use PostgreSQL if available
    try:
        engine = create_engine(settings.DATABASE_URL, echo=False, pool_pre_ping=True)
        # Test connection
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        
        # Initialize pgvector extension
        with engine.begin() as connection:
            try:
                connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
                logger.info("✓ Using PostgreSQL with pgvector for tests")
            except Exception as e:
                logger.warning(f"Could not create pgvector extension: {e}")
        
        return engine
    
    except Exception as e:
        logger.warning(f"PostgreSQL not available: {e}")
        logger.info("Falling back to SQLite for tests")
        
        # Fall back to SQLite for local testing
        # Note: SQLite doesn't support pgvector, so vector store tests will be skipped
        engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            echo=False
        )
        
        return engine


@pytest.fixture
def test_db_session(test_db_engine):
    """
    Create a fresh test database session for each test
    """
    # Initialize schema for test
    from src.db.session_store import Base
    Base.metadata.create_all(test_db_engine)
    
    SessionLocal = sessionmaker(bind=test_db_engine)
    session = SessionLocal()
    
    # Clear tables before each test (if using PostgreSQL)
    try:
        with test_db_engine.begin() as connection:
            # Try PostgreSQL syntax first
            try:
                connection.execute(text("DELETE FROM turns CASCADE"))
                connection.execute(text("DELETE FROM sessions CASCADE"))
            except Exception:
                # Fall back to SQLite syntax if needed
                try:
                    connection.execute(text("DELETE FROM turns"))
                    connection.execute(text("DELETE FROM sessions"))
                except Exception:
                    pass  # Tables might not exist
    except Exception as e:
        logger.debug(f"Could not clear tables: {e}")
    
    yield session
    
    session.close()


@pytest.fixture
def db_with_schema(test_db_engine):
    """
    Create test database with schema initialized
    """
    # Only works with PostgreSQL
    if "postgresql" in str(test_db_engine.url):
        try:
            with test_db_engine.begin() as connection:
                # Read and execute schema
                try:
                    with open('migrations/schema.sql', 'r') as f:
                        schema_sql = f.read()
                        statements = schema_sql.split(';')
                        for statement in statements:
                            statement = statement.strip()
                            if statement and not statement.startswith('--'):
                                try:
                                    connection.execute(text(statement))
                                except Exception as e:
                                    if "already exists" not in str(e):
                                        logger.debug(f"Schema statement warning: {e}")
                except Exception as e:
                    logger.warning(f"Could not read schema: {e}")
        except Exception as e:
            logger.warning(f"Could not initialize schema: {e}")
    
    return test_db_engine


# Markers for conditional test execution
def pytest_collection_modifyitems(config, items):
    """Add markers for tests that require specific backends"""
    for item in items:
        # Mark tests that require PostgreSQL
        if "vector_store" in item.nodeid:
            item.add_marker(pytest.mark.postgres_required)
        
        # Mark integration tests
        if "integration" in item.nodeid or "_vector_store" in item.nodeid:
            item.add_marker(pytest.mark.integration)
