from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.sql import func
from database import Base

class URL(Base):
    """
    This Python class maps directly to a PostgreSQL table called 'urls'.
    SQLAlchemy translates it to:

        CREATE TABLE urls (
            id              SERIAL PRIMARY KEY,
            short_code      VARCHAR UNIQUE NOT NULL,
            long_url        TEXT NOT NULL,
            expiration_date TIMESTAMP,
            created_at      TIMESTAMP DEFAULT NOW()
        );

    The 'index=True' on short_code tells SQLAlchemy to create a DB index.
    
    WHY INDEX short_code?
    Without an index, every redirect lookup does a full table scan —
    PostgreSQL reads every row until it finds a match. O(n) time.
    With a B-tree index, lookups are O(log n). At 1B rows, that's the
    difference between checking 1,000,000,000 rows vs ~30 comparisons.
    This is why our non-functional requirement of <100ms redirects is achievable.
    """
    __tablename__ = "urls"

    id = Column(Integer, primary_key=True, index=True)
    # unique=True enforces no two rows share a short code (DB-level safety net)
    short_code = Column(String, unique=True, index=True, nullable=False)
    long_url = Column(String, nullable=False)
    expiration_date = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
