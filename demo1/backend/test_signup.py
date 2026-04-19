import asyncio
import os
import sys

from dotenv import load_dotenv

sys.path.append(os.getcwd())
load_dotenv()

from core.database import connect_db, disconnect_db
from api.auth import signup
from core.models import SignUpRequest

async def check():
    await connect_db()
    try:
        req = SignUpRequest(username="testuser_999", password="password123", age=25, gender="Male")
        res = await signup(req)
        print("SUCCESS:", res)
    except Exception as e:
        print("ERROR:", str(e))
    finally:
        await disconnect_db()

if __name__ == "__main__":
    asyncio.run(check())
