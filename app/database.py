from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os
import logging
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

logger = logging.getLogger(__name__)

# Database Configuration - MySQL Only
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

if not DATABASE_URL:
    raise ValueError(
        "DATABASE_URL environment variable is required!\n"
        "Please set DATABASE_URL in .env file.\n"
        "Example: DATABASE_URL=mysql+pymysql://root:password@localhost:3306/bisindo?charset=utf8mb4"
    )

logger.info(f"[INFO] Connecting to MySQL database...")

try:
    # MySQL/MariaDB configuration (ONLY option)
    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        pool_recycle=3600,
        pool_size=10,
        max_overflow=20,
        echo=False,
        connect_args={"charset": "utf8mb4"}
    )
    
    # Test connection
    with engine.connect() as conn:
        pass  # Just test if connection works
    
    logger.info(f"[OK] Connected to MySQL database successfully")
    
except Exception as e:
    logger.error(f"[ERROR] Failed to connect to MySQL database: {str(e)}")
    raise RuntimeError(f"Cannot connect to MySQL. Please verify DATABASE_URL in .env file: {str(e)}")

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    """Get database session with error handling."""
    db = SessionLocal()
    try:
        yield db
    except Exception as e:
        logger.error(f"[ERROR] Database session error: {e}")
        db.rollback()
        raise
    finally:
        db.close()