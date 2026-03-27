from fastapi import FastAPI, HTTPException, Depends
from fastapi.responses import RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from pydantic import BaseModel, HttpUrl
from typing import Optional
from datetime import datetime

import models
from database import engine, get_db

# This creates all tables in PostgreSQL when the app starts
# It reads our models.py and builds the SQL schema automatically
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="URL Shortener")

# CORS allows your Vercel frontend (a different domain) to call this API
# Without this, browsers block cross-origin requests for security
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # In production: replace * with your Vercel URL
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- SHORT CODE GENERATION ---
# Base62 uses digits + lowercase + uppercase = 62 characters
# We avoid + and / (used in base64) because / breaks URLs
BASE62 = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"

def encode_base62(num: int) -> str:
    """
    Converts a database integer ID into a short alphanumeric string.
    
    Example: ID 1000 → "g8" (just 2 chars!)
    This is the "counter approach" from the system design doc.
    We use the auto-increment DB primary key as our counter —
    no Redis needed for a beginner project.
    
    Why base62 and not just the raw number?
    - Raw: ID 1000000 = 7 characters
    - Base62: ID 1000000 = "4c92" = 4 characters  ← shorter!
    """
    if num == 0:
        return BASE62[0]
    result = []
    while num:
        result.append(BASE62[num % 62])
        num //= 62
    return "".join(reversed(result))


# --- REQUEST/RESPONSE SCHEMAS ---
# Pydantic validates incoming JSON automatically. If a field is wrong type
# or missing, FastAPI returns a 422 error before your code even runs.
class URLCreate(BaseModel):
    long_url: str                           # Required
    custom_alias: Optional[str] = None      # Optional custom short code
    expiration_date: Optional[datetime] = None  # Optional expiry

class URLResponse(BaseModel):
    short_code: str
    short_url: str
    long_url: str


# --- ENDPOINTS ---

@app.get("/")
def health_check():
    """Simple health check — lets you verify the server is running."""
    return {"status": "ok", "message": "URL Shortener API is live"}


@app.post("/urls", response_model=URLResponse)
def create_short_url(url_data: URLCreate, db: Session = Depends(get_db)):
    """
    Creates a new short URL.
    
    Flow:
    1. Validate custom alias isn't taken (if provided)
    2. Insert a row in the DB → get auto-increment ID
    3. Base62-encode that ID to make the short code
    4. Update the row with the final short code
    5. Return the short URL to the client
    
    Why insert first then update?
    We need the DB-generated ID *before* we can compute the short code.
    db.flush() sends the INSERT to the DB but doesn't commit yet,
    so we can read the ID back and update in the same transaction.
    """
    # Block duplicate custom aliases
    if url_data.custom_alias:
        existing = db.query(models.URL).filter(
            models.URL.short_code == url_data.custom_alias
        ).first()
        if existing:
            raise HTTPException(status_code=400, detail="Custom alias already taken")

    # Step 1: Insert with a placeholder short code
    db_url = models.URL(
        long_url=url_data.long_url,
        expiration_date=url_data.expiration_date,
        short_code="__temp__"
    )
    db.add(db_url)
    db.flush()  # Sends INSERT, assigns db_url.id, but not committed yet

    # Step 2: Compute final short code
    short_code = url_data.custom_alias if url_data.custom_alias else encode_base62(db_url.id)
    db_url.short_code = short_code

    db.commit()
    db.refresh(db_url)

    return URLResponse(
        short_code=short_code,
        short_url=f"https://YOUR_EC2_IP/{short_code}",  # ← update after deploy
        long_url=db_url.long_url
    )


@app.get("/{short_code}")
def redirect_url(short_code: str, db: Session = Depends(get_db)):
    """
    Looks up a short code and redirects to the original URL.
    
    HTTP 302 (temporary redirect) is used instead of 301 (permanent) because:
    - 301 gets cached by browsers forever → we lose control
    - 302 hits our server every time → we can expire/update links
    
    HTTP 410 (Gone) is returned for expired URLs instead of 404
    because 410 specifically means "it existed but is gone" — more accurate.
    """
    url = db.query(models.URL).filter(models.URL.short_code == short_code).first()

    if not url:
        raise HTTPException(status_code=404, detail="Short URL not found")

    if url.expiration_date and url.expiration_date < datetime.utcnow():
        raise HTTPException(status_code=410, detail="This link has expired")

    # 302 redirect — browser follows this automatically
    return RedirectResponse(url=url.long_url, status_code=302)
