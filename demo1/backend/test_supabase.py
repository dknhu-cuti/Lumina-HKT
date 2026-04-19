import asyncio
from core.database import connect_db, disconnect_db, get_supabase
from db.player_repo import create_player, get_player_by_username

async def main():
    await connect_db()
    
    print("\n--- Test 1: Fetching non-existent user ---")
    user = await get_player_by_username("test_user_xyz_123")
    print("User found:", user)
    
    print("\n--- Test 2: Creating a new user ---")
    try:
        player_id = await create_player("test_user_xyz_123", "dummy_hash_123", age=25)
        print("Created player_id:", player_id)
        
        print("\n--- Test 3: Fetching newly created user ---")
        user = await get_player_by_username("test_user_xyz_123")
        print("User data:", user)
    except Exception as e:
        print("Create user failed:", e)
        
    await disconnect_db()

if __name__ == "__main__":
    asyncio.run(main())
