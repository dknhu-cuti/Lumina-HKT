"""
core/database.py
────────────────
Supabase async client singleton.

Uses supabase-py AsyncClient (acreate_client) for all DB operations.
Initialized during FastAPI lifespan, accessed via get_supabase().
"""

import os
from typing import Optional

from dotenv import load_dotenv
from supabase import acreate_client, AsyncClient

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "")

_supabase: Optional[AsyncClient] = None


async def connect_db():
    """Initialize the Supabase async client and verify connectivity."""
    global _supabase
    print("Connecting to Supabase...")

    if not SUPABASE_URL or not SUPABASE_KEY:
        raise RuntimeError(
            "SUPABASE_URL and SUPABASE_KEY must be set in .env"
        )

    try:
        _supabase = await acreate_client(SUPABASE_URL, SUPABASE_KEY)

        # Health check — try to read from accounts table
        result = await _supabase.table("accounts").select("player_id").limit(1).execute()
        print(f"Supabase connection successful. Health check passed (accounts table accessible).")
    except Exception as e:
        print(f"Failed to connect to Supabase: {e}")
        raise e


async def disconnect_db():
    """Cleanup — supabase-py manages its own connections."""
    global _supabase
    print("Supabase client cleanup done.")
    _supabase = None


def get_supabase() -> AsyncClient:
    """Get the initialized Supabase async client."""
    if _supabase is None:
        raise RuntimeError("Supabase client is not initialized. Call connect_db() first.")
    return _supabase
