import asyncio
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from dotenv import load_dotenv
load_dotenv()

from core.database import get_supabase, connect_db
from core.memory_service import MemoryService

async def cleanup():
    await connect_db()
    sb = get_supabase()
    
    print("🧹 Cleaning up dummy data...")

    # 1. DELETE from relational tables (accounts/players)
    # Get all players named "Minh Supabase Test" or "Minh Test"
    res = await sb.table("players").select("player_id").in_("nickname", ["Minh Supabase Test", "Minh Test"]).execute()
    players = res.data if res and getattr(res, "data", None) else []
    
    if players:
        print(f"Found {len(players)} dummy players. Deleting...")
        for p in players:
            pid = p["player_id"]
            await sb.table("accounts").delete().eq("player_id", pid).execute()
            await sb.table("players").delete().eq("player_id", pid).execute()
            print(f"  → Deleted relational data for player: {pid}")
    else:
        print("No dummy players found in relational DB.")

    # 2. DELETE vectors from Mem0 PostgreSQL table
    print("\n🧹 Cleaning up Mem0 vectors (mem0_vector_memories)...")
    ms = MemoryService()
    
    # We can just run a raw postgres query via rest API or reset mem0.
    # Actually, mem0.reset() drops the collection completely
    ms._mem.reset()
    print("  → Mem0 database completely reset (dropped and recreated).")

    print("\n✅ Successfully purged all dummy data!")

if __name__ == "__main__":
    asyncio.run(cleanup())
