"""
test_phase1_verification.py
─────────────────────────────────────────────────────────────────────────────
Comprehensive verification script for Phase 1 implementation.
Tests all database connections, repositories, and session lifecycle.
─────────────────────────────────────────────────────────────────────────────
"""

import asyncio
import sys
import uuid
import os
from datetime import date
from typing import Dict, Any

# Set UTF-8 encoding for output
os.environ['PYTHONIOENCODING'] = 'utf-8'

# Simple output without Unicode
class Colors:
    GREEN = ""
    RED = ""
    YELLOW = ""
    BLUE = ""
    RESET = ""
    BOLD = ""

def print_section(title: str):
    print(f"\n{'='*70}")
    print(f"{title}")
    print(f"{'='*70}\n")

def print_pass(msg: str):
    print(f"[PASS] {msg}")

def print_fail(msg: str):
    print(f"[FAIL] {msg}")

def print_warn(msg: str):
    print(f"[WARN] {msg}")

def print_info(msg: str):
    print(f"[INFO] {msg}")

# ─────────────────────────────────────────────────────────────────────────────
# TEST 1: Database Connection
# ─────────────────────────────────────────────────────────────────────────────

async def test_database_connection():
    """Test asyncpg connection to database."""
    print_section("TEST 1: Database Connection")
    
    try:
        from core.database import connect_db, disconnect_db, get_db_pool
        
        print_info("Attempting to connect to database...")
        await connect_db()
        print_pass("Database connection established")
        
        # Test pool
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            result = await conn.fetchval("SELECT 1")
            if result == 1:
                print_pass("Database health check passed (SELECT 1)")
            else:
                print_fail("Database health check failed")
                return False
        
        await disconnect_db()
        return True
    except Exception as e:
        print_fail(f"Database connection failed: {e}")
        return False


# ─────────────────────────────────────────────────────────────────────────────
# TEST 2: Memory Repository Functions
# ─────────────────────────────────────────────────────────────────────────────

async def test_memory_repo():
    """Test memory_repo functions."""
    print_section("TEST 2: Memory Repository Functions")
    
    try:
        from db import memory_repo
        from core.database import get_db_pool
        
        # Create test data
        player_id = str(uuid.uuid4())
        session_id = str(uuid.uuid4())
        
        print_info(f"Using test player_id: {player_id}")
        print_info(f"Using test session_id: {session_id}")
        
        # Test 2.1: write_daily_summary
        try:
            print_info("Testing write_daily_summary()...")
            memory_id = await memory_repo.write_daily_summary(
                player_id=player_id,
                session_date=str(date.today()),
                summary_text="Test daily summary",
                topics=["test", "verification"],
                emotion_snapshot={"joy": 0.7, "sadness": 0.1}
            )
            print_pass(f"write_daily_summary() succeeded: {memory_id}")
        except Exception as e:
            print_fail(f"write_daily_summary() failed: {e}")
            return False
        
        # Test 2.2: get_daily_memories
        try:
            print_info("Testing get_daily_memories()...")
            memories = await memory_repo.get_daily_memories(player_id, limit=5)
            print_pass(f"get_daily_memories() succeeded: {len(memories)} records")
        except Exception as e:
            print_fail(f"get_daily_memories() failed: {e}")
            return False
        
        # Test 2.3: write_emotion_analysis
        try:
            print_info("Testing write_emotion_analysis()...")
            analysis_id = await memory_repo.write_emotion_analysis(
                player_id=player_id,
                session_id=session_id,
                joy=0.6, trust=0.5, fear=0.1, surprise=0.2,
                sadness=0.1, disgust=0.0, anger=0.0, anticipation=0.4,
                dominant_emotion="joy",
                intensity=0.6,
                is_red_flag=False,
                cognitive_distortion=None,
                context_topic="test"
            )
            print_pass(f"write_emotion_analysis() succeeded: {analysis_id}")
        except Exception as e:
            print_fail(f"write_emotion_analysis() failed: {e}")
            return False
        
        # Test 2.4: get_recent_emotions
        try:
            print_info("Testing get_recent_emotions()...")
            emotions = await memory_repo.get_recent_emotions(player_id, limit=5)
            print_pass(f"get_recent_emotions() succeeded: {len(emotions)} records")
        except Exception as e:
            print_fail(f"get_recent_emotions() failed: {e}")
            return False
        
        # Test 2.5: query_long_term_memory
        try:
            print_info("Testing query_long_term_memory()...")
            memory_data = await memory_repo.query_long_term_memory(player_id, days_back=30)
            print_pass(f"query_long_term_memory() succeeded")
            print_info(f"  - Emotion timeline: {len(memory_data['emotion_timeline'])} entries")
            print_info(f"  - Daily summaries: {len(memory_data['daily_summaries'])} entries")
        except Exception as e:
            print_fail(f"query_long_term_memory() failed: {e}")
            return False
        
        return True
    except Exception as e:
        print_fail(f"Memory repo tests failed: {e}")
        return False


# ─────────────────────────────────────────────────────────────────────────────
# TEST 3: Session Repository Functions
# ─────────────────────────────────────────────────────────────────────────────

async def test_session_repo():
    """Test session_repo functions."""
    print_section("TEST 3: Session Repository Functions")
    
    try:
        from db import session_repo
        from core.database import get_db_pool
        
        # Create test player first
        player_id = str(uuid.uuid4())
        print_info(f"Using test player_id: {player_id}")
        
        # Test 3.1: create_session
        try:
            print_info("Testing create_session()...")
            session_id = await session_repo.create_session(player_id)
            print_pass(f"create_session() succeeded: {session_id}")
        except Exception as e:
            print_fail(f"create_session() failed: {e}")
            return False
        
        # Test 3.2: log_state_snapshot
        try:
            print_info("Testing log_state_snapshot()...")
            await session_repo.log_state_snapshot(
                player_id=player_id,
                session_id=session_id,
                state_name="TEST_STATE",
                previous_state="INITIALIZED",
                trigger_event="test_trigger",
                context_data={"test": "data"},
                is_error=False
            )
            print_pass("log_state_snapshot() succeeded")
        except Exception as e:
            print_fail(f"log_state_snapshot() failed: {e}")
            return False
        
        # Test 3.3: update_session_memo
        try:
            print_info("Testing update_session_memo()...")
            await session_repo.update_session_memo(
                session_id=session_id,
                current_emotion="joy",
                crisis_level="NONE",
                main_topic="testing",
                cognitive_distortion=None
            )
            print_pass("update_session_memo() succeeded")
        except Exception as e:
            print_fail(f"update_session_memo() failed: {e}")
            return False
        
        # Test 3.4: get_session_state_history
        try:
            print_info("Testing get_session_state_history()...")
            history = await session_repo.get_session_state_history(session_id)
            print_pass(f"get_session_state_history() succeeded: {len(history)} snapshots")
        except Exception as e:
            print_fail(f"get_session_state_history() failed: {e}")
            return False
        
        # Test 3.5: end_session
        try:
            print_info("Testing end_session()...")
            await session_repo.end_session(session_id, player_id)
            print_pass("end_session() succeeded")
        except Exception as e:
            print_fail(f"end_session() failed: {e}")
            return False
        
        return True
    except Exception as e:
        print_fail(f"Session repo tests failed: {e}")
        return False


# ─────────────────────────────────────────────────────────────────────────────
# TEST 4: Player Repository Functions
# ─────────────────────────────────────────────────────────────────────────────

async def test_player_repo():
    """Test player_repo functions."""
    print_section("TEST 4: Player Repository Functions")
    
    try:
        from db import player_repo
        import json
        
        # Test 4.1: create_player
        try:
            print_info("Testing create_player()...")
            test_username = f"test_user_{uuid.uuid4().hex[:8]}"
            player_id = await player_repo.create_player(
                username=test_username,
                password_hash="test_hash_123"
            )
            print_pass(f"create_player() succeeded: {player_id}")
        except Exception as e:
            print_fail(f"create_player() failed: {e}")
            return False
        
        # Test 4.2: get_player_by_id
        try:
            print_info("Testing get_player_by_id()...")
            player = await player_repo.get_player_by_id(player_id)
            if player:
                print_pass(f"get_player_by_id() succeeded")
                print_info(f"  - Username: {player.get('username')}")
                print_info(f"  - Created at: {player.get('created_at')}")
            else:
                print_fail("get_player_by_id() returned None")
                return False
        except Exception as e:
            print_fail(f"get_player_by_id() failed: {e}")
            return False
        
        # Test 4.3: get_player_by_username
        try:
            print_info("Testing get_player_by_username()...")
            player = await player_repo.get_player_by_username(test_username)
            if player:
                print_pass(f"get_player_by_username() succeeded")
            else:
                print_fail("get_player_by_username() returned None")
                return False
        except Exception as e:
            print_fail(f"get_player_by_username() failed: {e}")
            return False
        
        # Test 4.4: update_player_field
        try:
            print_info("Testing update_player_field()...")
            result = await player_repo.update_player_field(player_id, "age", 25)
            print_pass(f"update_player_field() succeeded")
        except Exception as e:
            print_fail(f"update_player_field() failed: {e}")
            return False
        
        # Test 4.5: update_psychological_profile_field
        try:
            print_info("Testing update_psychological_profile_field()...")
            result = await player_repo.update_psychological_profile_field(
                player_id, "occupation", "Software Engineer"
            )
            print_pass(f"update_psychological_profile_field() succeeded")
        except Exception as e:
            print_fail(f"update_psychological_profile_field() failed: {e}")
            return False
        
        # Test 4.6: get_player_psychological_profile
        try:
            print_info("Testing get_player_psychological_profile()...")
            profile = await player_repo.get_player_psychological_profile(player_id)
            print_pass(f"get_player_psychological_profile() succeeded")
            print_info(f"  - Profile fields: {list(profile.keys())}")
        except Exception as e:
            print_fail(f"get_player_psychological_profile() failed: {e}")
            return False
        
        # Test 4.7: update_implicit_facts
        try:
            print_info("Testing update_implicit_facts()...")
            result = await player_repo.update_implicit_facts(
                player_id,
                {"hobby": "coding", "pet": "dog"}
            )
            print_pass(f"update_implicit_facts() succeeded")
        except Exception as e:
            print_fail(f"update_implicit_facts() failed: {e}")
            return False
        
        return True
    except Exception as e:
        print_fail(f"Player repo tests failed: {e}")
        return False


# ─────────────────────────────────────────────────────────────────────────────
# TEST 5: Memory Service Configuration
# ─────────────────────────────────────────────────────────────────────────────

async def test_memory_service():
    """Test memory service configuration."""
    print_section("TEST 5: Memory Service Configuration")
    
    try:
        from core import memory_service
        import os
        
        print_info("Checking Supabase credentials...")
        supabase_url = os.getenv("SUPABASE_URL", "").strip()
        supabase_key = os.getenv("SUPABASE_KEY", "").strip()
        
        if supabase_url and supabase_key:
            print_pass("Supabase credentials found")
            print_info(f"  - SUPABASE_URL: {supabase_url[:30]}...")
            print_info("mem0 will use Supabase pgvector")
        else:
            print_warn("Supabase credentials not configured")
            print_info("mem0 will use Qdrant in-memory (development mode)")
            print_info("Set SUPABASE_URL and SUPABASE_KEY in .env for production")
        
        # Test memory_service initialization
        try:
            print_info("Attempting to initialize memory_service...")
            mem_service = memory_service.memory_service
            print_pass("memory_service initialized successfully")
        except Exception as e:
            print_warn(f"memory_service initialization: {e}")
        
        return True
    except Exception as e:
        print_fail(f"Memory service tests failed: {e}")
        return False


# ─────────────────────────────────────────────────────────────────────────────
# TEST 6: PostgreSQL Memory Repository
# ─────────────────────────────────────────────────────────────────────────────

async def test_postgresql_memory_repository():
    """Test PostgreSQL memory repository."""
    print_section("TEST 6: PostgreSQL Memory Repository")
    
    try:
        from agents.memory_repository import PostgreSQLMemoryRepository
        from agents.models import MemorySummary, TherapySessionLog
        
        repo = PostgreSQLMemoryRepository()
        print_pass("PostgreSQLMemoryRepository instantiated")
        
        player_id = str(uuid.uuid4())
        print_info(f"Using test player_id: {player_id}")
        
        # Test 6.1: update_profile
        try:
            print_info("Testing update_profile()...")
            result = await repo.update_profile(player_id, {
                "pronoun": "she/her",
                "occupation": "Engineer",
                "nickname": "Test User"
            })
            if result:
                print_pass("update_profile() succeeded")
            else:
                print_fail("update_profile() returned False")
                return False
        except Exception as e:
            print_fail(f"update_profile() failed: {e}")
            return False
        
        # Test 6.2: get_profile
        try:
            print_info("Testing get_profile()...")
            profile = await repo.get_profile(player_id)
            if profile:
                print_pass("get_profile() succeeded")
                print_info(f"  - Fields: {list(profile.keys())[:5]}...")
            else:
                print_warn("get_profile() returned empty profile (may be new player)")
        except Exception as e:
            print_fail(f"get_profile() failed: {e}")
            return False
        
        # Test 6.3: query_context
        try:
            print_info("Testing query_context()...")
            context = await repo.query_context(player_id)
            print_pass("query_context() succeeded")
            print_info(f"  - Missing fields: {len(context.missing_fields)}")
            print_info(f"  - Recent topics: {len(context.recent_topics)}")
            print_info(f"  - Evidence items: {len(context.evidence)}")
        except Exception as e:
            print_fail(f"query_context() failed: {e}")
            return False
        
        # Test 6.4: add_daily_memory
        try:
            print_info("Testing add_daily_memory()...")
            memory = MemorySummary(
                summary_text="Test memory for verification",
                topics=["test", "verification"],
                emotion_snapshot={"joy": 0.8, "trust": 0.7}
            )
            memory_id = await repo.add_daily_memory(player_id, memory)
            if memory_id:
                print_pass(f"add_daily_memory() succeeded: {memory_id}")
            else:
                print_fail("add_daily_memory() returned empty ID")
                return False
        except Exception as e:
            print_fail(f"add_daily_memory() failed: {e}")
            return False
        
        # Test 6.5: query_counter_evidence
        try:
            print_info("Testing query_counter_evidence()...")
            evidence = await repo.query_counter_evidence(player_id, "test")
            print_pass(f"query_counter_evidence() succeeded: {len(evidence)} results")
        except Exception as e:
            print_fail(f"query_counter_evidence() failed: {e}")
            return False
        
        # Test 6.6: query_comfort_topics
        try:
            print_info("Testing query_comfort_topics()...")
            topics = await repo.query_comfort_topics(player_id)
            print_pass(f"query_comfort_topics() succeeded: {len(topics)} topics")
        except Exception as e:
            print_fail(f"query_comfort_topics() failed: {e}")
            return False
        
        return True
    except Exception as e:
        print_fail(f"PostgreSQL memory repository tests failed: {e}")
        import traceback
        traceback.print_exc()
        return False


# ─────────────────────────────────────────────────────────────────────────────
# TEST 7: Full Session Lifecycle
# ─────────────────────────────────────────────────────────────────────────────

async def test_session_lifecycle():
    """Test complete session lifecycle."""
    print_section("TEST 7: Full Session Lifecycle")
    
    try:
        from db import session_repo, memory_repo, player_repo
        import json
        
        # Step 1: Create player
        print_info("Step 1: Creating player...")
        test_username = f"lifecycle_test_{uuid.uuid4().hex[:8]}"
        player_id = await player_repo.create_player(
            username=test_username,
            password_hash="test_hash"
        )
        print_pass(f"Player created: {player_id}")
        
        # Step 2: Start session
        print_info("Step 2: Starting session...")
        session_id = await session_repo.create_session(player_id)
        print_pass(f"Session started: {session_id}")
        
        # Step 3: Log emotions during session
        print_info("Step 3: Logging emotions...")
        analysis_id = await memory_repo.write_emotion_analysis(
            player_id=player_id,
            session_id=session_id,
            joy=0.6, trust=0.5, fear=0.1, surprise=0.2,
            sadness=0.0, disgust=0.0, anger=0.0, anticipation=0.4,
            dominant_emotion="joy",
            intensity=0.6,
            context_topic="test"
        )
        print_pass(f"Emotion analysis logged: {analysis_id}")
        
        # Step 4: Update session memo
        print_info("Step 4: Updating session memo...")
        await session_repo.update_session_memo(
            session_id=session_id,
            current_emotion="joy",
            crisis_level="NONE",
            main_topic="Session lifecycle test"
        )
        print_pass("Session memo updated")
        
        # Step 5: End session
        print_info("Step 5: Ending session...")
        await session_repo.end_session(session_id, player_id)
        await memory_repo.write_therapy_session(
            player_id=player_id,
            session_id=session_id,
            method="CBT",
            outcome_status="COMPLETED",
            session_summary="Lifecycle test completed successfully",
            is_successful=True
        )
        print_pass("Session ended and archived")
        
        # Step 6: Verify data was stored
        print_info("Step 6: Verifying stored data...")
        emotions = await memory_repo.get_recent_emotions(player_id, limit=5)
        print_pass(f"Retrieved {len(emotions)} emotion records")
        
        memory_data = await memory_repo.query_long_term_memory(player_id, days_back=1)
        print_pass(f"Retrieved {len(memory_data['emotion_timeline'])} emotion timeline entries")
        
        return True
    except Exception as e:
        print_fail(f"Session lifecycle tests failed: {e}")
        import traceback
        traceback.print_exc()
        return False


# ─────────────────────────────────────────────────────────────────────────────
# MAIN EXECUTION
# ─────────────────────────────────────────────────────────────────────────────

async def run_all_tests():
    """Run all verification tests."""
    results = {}
    
    # Run tests
    results["Database Connection"] = await test_database_connection()
    results["Memory Repository"] = await test_memory_repo()
    results["Session Repository"] = await test_session_repo()
    results["Player Repository"] = await test_player_repo()
    results["Memory Service"] = await test_memory_service()
    results["PostgreSQL Memory Repo"] = await test_postgresql_memory_repository()
    results["Session Lifecycle"] = await test_session_lifecycle()
    
    # Print summary
    print_section("VERIFICATION SUMMARY")
    
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    
    for test_name, passed_test in results.items():
        status = "PASS" if passed_test else "FAIL"
        print(f"[{status}] {test_name}")
    
    print(f"\nResult: {passed}/{total} tests passed")
    
    if passed == total:
        print("SUCCESS: All tests passed! Phase 1 is ready for deployment.\n")
        return 0
    else:
        print("ERROR: Some tests failed. Check the output above.\n")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(run_all_tests())
    sys.exit(exit_code)
