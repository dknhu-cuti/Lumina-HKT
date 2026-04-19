import asyncio
import os
import sys

from dotenv import load_dotenv

sys.path.append(os.getcwd())
load_dotenv()

from core.database import get_supabase, connect_db

async def check():
    await connect_db()
    sb = get_supabase()
    res = await sb.table("players").select("*").limit(1).execute()
    if res.data:
        print(res.data[0].keys())
    else:
        print("No players found")

if __name__ == "__main__":
    asyncio.run(check())
