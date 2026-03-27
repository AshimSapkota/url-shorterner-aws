from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os

# DATABASE_URL is read from an environment variable.
# NEVER hardcode credentials in source code — they'd end up on GitHub.
# Format: postgresql://username:password@host:port/database_name
# 
# Locally:    postgresql://postgres:password@localhost:5432/urlshortener
# On AWS RDS: postgresql://admin:yourpw@your-rds-endpoint.rds.amazonaws.com:5432/urlshortener
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:password@localhost:5432/urlshortener"  # local dev default
)

# create_engine sets up the connection pool.
# SQLAlchemy keeps a pool of open connections so every request
# doesn't pay the cost of opening a new TCP connection to Postgres.
engine = create_engine(DATABASE_URL)

# SessionLocal is a factory — calling SessionLocal() gives you a new DB session.
# autocommit=False means we control when transactions commit (safer).
# autoflush=False means SQLAlchemy won't auto-flush changes (we do it manually).
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base is the parent class for all our models.
# When we write `class URL(Base)`, SQLAlchemy registers it.
Base = declarative_base()

def get_db():
    """
    FastAPI dependency that provides a DB session per request.
    
    The try/finally ensures the session is always closed,
    even if the request throws an exception. This returns
    the connection back to the pool — critical for avoiding
    connection leaks at scale.
    
    Usage in endpoints:
        def my_endpoint(db: Session = Depends(get_db)):
            ...
    """
    db = SessionLocal()
    try:
        yield db      # 'yield' makes this a generator — FastAPI handles the lifecycle
    finally:
        db.close()
