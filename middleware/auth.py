import sqlite3
import logging
from fastapi import HTTPException, Header
from typing import Optional

from database import get_db_connection

logger = logging.getLogger(__name__)

async def verify_api_key(x_api_key: Optional[str] = Header(None)) -> str:
    """
    Verify API key from X-API-Key header.
    """
    if not x_api_key:
        raise HTTPException(
            status_code=401,
            detail="Missing X-API-Key header"
        )
    
    with get_db_connection() as conn:
        cursor = conn.execute("""
            SELECT key_id, name, is_active 
            FROM api_keys 
            WHERE key_hash = ? AND is_active = TRUE
        """, (x_api_key,))
        
        row = cursor.fetchone()
        
        if not row:
            logger.warning(f"Invalid API key attempted")
            raise HTTPException(
                status_code=401,
                detail="Invalid API key"
            )
        
        logger.debug(f"API key validated: {row['name']}")
        return x_api_key