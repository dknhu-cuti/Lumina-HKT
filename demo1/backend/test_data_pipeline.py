"""
test_data_pipeline.py
─────────────────────────────────────────────────────────────────────────────
End-to-end test: Import data into Supabase + Mem0, then retrieve it.

Tests:
  Part A — Supabase Direct (REST API via supabase-py)
    1. Write to players table (existing table)
    2. Read back from players table

  Part B — Mem0 (Vector Memory)
    3. Write persistent facts + therapy events + short-term memories
    4. Retrieve all memories + semantic search
    5. Build working context (what the LLM sees in its prompt)

Run: python test_data_pipeline.py
─────────────────────────────────────────────────────────────────────────────
"""
import sys
import os
import asyncio
import uuid
import json
import warnings
from datetime import date

# Ensure UTF-8 output on Windows
sys.stdout.reconfigure(encoding="utf-8")

# Suppress HuggingFace and PyTorch irrelevant warnings to make output totally clean
warnings.filterwarnings("ignore")
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"

# Add backend to path
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

# Disable mem0 telemetry and set a UNIQUE test qdrant path to bypass locking errors
os.environ["MEM0_TELEMETRY"] = "false"
os.environ["QDRANT_PATH"] = os.path.join(current_dir, ".qdrant_test_storage")

from dotenv import load_dotenv
load_dotenv()

# ─────────────────────────────────────────────────────────────────────────────
# Helper: Print with separator
# ─────────────────────────────────────────────────────────────────────────────
def banner(title: str):
    print("\n" + "═" * 70)
    print(f"  {title}")
    print("═" * 70)

def step(msg: str):
    print(f"\n  ▶ {msg}")

def ok(msg: str):
    print(f"    ✅ {msg}")

def fail(msg: str):
    print(f"    ❌ {msg}")

def info(msg: str):
    print(f"    ℹ️  {msg}")


# ─────────────────────────────────────────────────────────────────────────────
# Test Data
# ─────────────────────────────────────────────────────────────────────────────


MEM0_PERSISTENT_FACTS = [
    "Người chơi tên là Minh, 20 tuổi, sinh viên đại học FPT.",
    "Minh thích chơi guitar và nghe nhạc lofi khi buồn.",
    "Minh sống xa nhà, ở ký túc xá, thường nhớ mẹ vào buổi tối.",
]

MEM0_THERAPY_EVENTS = [
    "Phiên trị liệu ngày 15/04: Minh nhận ra rằng áp lực thi cử là tạm thời và mình từng vượt qua nhiều kỳ thi khó trước đó.",
    "Phiên trị liệu ngày 16/04: Minh chia sẻ kỷ niệm đẹp với gia đình và cảm thấy ấm áp, bớt cô đơn hơn.",
]

MEM0_SHORT_TERM = [
    "Minh vừa nói: 'Hôm nay mình cảm thấy hơi mệt vì thức khuya ôn thi.'",
    "Minh vừa hỏi: 'Làm sao để bớt lo lắng trước kỳ thi?'",
]


# ═══════════════════════════════════════════════════════════════════════════
# PART A: SUPABASE DIRECT (REST API)
# ═══════════════════════════════════════════════════════════════════════════

async def test_supabase_crud():
    banner("PART A: SUPABASE DIRECT — Write & Read via REST API")

    step("Connecting to Supabase...")
    from core.database import get_supabase, connect_db
    await connect_db()
    sb = get_supabase()
    ok("Supabase client connected")

    # --- List existing tables by attempting a select on known tables ---
    step("Checking which tables exist in Supabase...")
    tables_to_check = ["accounts", "players", "therapy_sessions",
                       "emotion_and_crisis_logs", "session_contexts", "vector_memories"]
    existing_tables = []
    for table in tables_to_check:
        try:
            res = await sb.table(table).select("*").limit(0).execute()
            existing_tables.append(table)
            ok(f"✓ {table}")
        except Exception as e:
            err_msg = str(e)
            if "PGRST205" in err_msg:
                fail(f"✗ {table} — NOT FOUND")
            else:
                fail(f"✗ {table} — Error: {err_msg[:60]}")

    # --- Write a test account + player ---
    step("Creating a test account...")
    test_username = f"test_pipeline_{uuid.uuid4().hex[:8]}"
    try:
        acc_res = await sb.table("accounts").insert({
            "username": test_username,
            "password_hash": "test_hash_pipeline_123"
        }).execute()
        player_id_from_db = acc_res.data[0]["player_id"]
        ok(f"Account created → player_id: {player_id_from_db}")
    except Exception as e:
        fail(f"Account creation failed: {e}")
        return

    step("Creating a player profile...")
    try:
        await sb.table("players").insert({
            "player_id": player_id_from_db,
            "nickname": "Minh Supabase Test",
            "age": 20,
            "preferred_pronoun": "anh",
            "psychological_profile": {
                "pronoun": "anh",
                "description": "Sinh viên FPT, thích guitar",
                "hobbies": "guitar, lofi music",
            }
        }).execute()
        ok("Player profile created")
    except Exception as e:
        fail(f"Player creation failed: {e}")

    step("Creating a Therapy Session & Context...")
    try:
        session_res = await sb.table("therapy_sessions").insert({
            "player_id": player_id_from_db,
            "session_summary": "Khởi đầu giao tiếp, tìm hiểu Minh",
            "outcome_status": "in_progress"
        }).execute()
        sess_id = session_res.data[0]["session_id"]
        ok(f"Session created → session_id: {sess_id}")
        
        await sb.table("session_contexts").insert({
            "session_id": sess_id,
            "player_id": player_id_from_db,
            "main_topic": "Thi cử áp lực đại học FPT",
            "current_emotion": "lo_lang"
        }).execute()
        ok("Session context created")
        
        await sb.table("emotion_and_crisis_logs").insert({
            "session_id": sess_id,
            "player_id": player_id_from_db,
            "plutchik_scores": {"joy": 0.1, "fear": 0.8, "trust": 0.4},
            "crisis_level": "low",
            "trigger_event": "Kỳ thi tới gần",
            "cognitive_distortion": "catastrophizing"
        }).execute()
        ok("Emotion and Crisis Log created")
    except Exception as e:
        fail(f"Relational data creation failed: {e}")

    # --- Read back ---
    step("Reading back player profile...")
    try:
        res = await sb.table("players").select("*").eq("player_id", player_id_from_db).maybe_single().execute()
        if res and res.data:
            p = res.data
            ok(f"Nickname: {p.get('nickname')}")
            ok(f"Age: {p.get('age')}")
            ok(f"Pronoun: {p.get('preferred_pronoun')}")
            ok(f"Psych Profile: {json.dumps(p.get('psychological_profile', {}), ensure_ascii=False)[:80]}")
        else:
            fail("No data returned")
    except Exception as e:
        fail(f"Read failed: {e}")

    step("Notice: Skipping cleanup. Data is permanently saved to Supabase.")

    return player_id_from_db, sess_id


# ═══════════════════════════════════════════════════════════════════════════
# PART B: MEM0 (Vector Memory — pgvector)
# ═══════════════════════════════════════════════════════════════════════════

def test_mem0_write(player_id, sess_id):
    banner("PART B-1: MEM0 — Write Memories")

    step("Initializing MemoryService...")
    from core.memory_service import MemoryService
    # Force new instance for clean test
    MemoryService._instance = None
    MemoryService._initialized = False
    ms = MemoryService()
    ok("MemoryService singleton ready")

    # Persistent facts
    step("Writing PERSISTENT FACTS (profile info)...")
    for fact in MEM0_PERSISTENT_FACTS:
        info(f'"{fact[:55]}..."')
        try:
            res = ms.add_persistent_fact(
                player_id=player_id,
                fact_content=fact,
            )
            result_keys = list(res.keys()) if isinstance(res, dict) else type(res).__name__
            ok(f"  → Stored ({result_keys})")
        except Exception as e:
            fail(f"  → Failed: {e}")

    # Therapy events
    step("Writing THERAPY EVENTS (long-term archival)...")
    for event in MEM0_THERAPY_EVENTS:
        info(f'"{event[:55]}..."')
        try:
            res = ms.add_long_term_event(
                player_id=player_id,
                event_summary=event,
            )
            result_keys = list(res.keys()) if isinstance(res, dict) else type(res).__name__
            ok(f"  → Stored ({result_keys})")
        except Exception as e:
            fail(f"  → Failed: {e}")

    # Short-term (session)
    step(f"Writing SHORT-TERM memories (session: {sess_id[:8]}...)...")
    for msg in MEM0_SHORT_TERM:
        info(f'"{msg[:55]}..."')
        try:
            res = ms.add_short_term_memory(
                player_id=player_id,
                session_id=sess_id,
                content=msg,
            )
            result_keys = list(res.keys()) if isinstance(res, dict) else type(res).__name__
            ok(f"  → Stored ({result_keys})")
        except Exception as e:
            fail(f"  → Failed: {e}")

    return ms


def test_mem0_read(ms, player_id):
    banner("PART B-2: MEM0 — Retrieve All Memories + Semantic Search")

    # Get all
    step(f"Fetching ALL memories for player {player_id[:8]}...")
    all_mems = ms.get_all_memories(player_id=player_id)
    ok(f"Total memories found: {len(all_mems)}")
    for i, mem in enumerate(all_mems):
        text = mem.get("memory") or mem.get("text") or mem.get("content") or str(mem)
        meta = mem.get("metadata", {})
        mem_type = meta.get("type", "short-term") if isinstance(meta, dict) else "unknown"
        info(f"  {i+1}. [{mem_type}] {str(text)[:70]}...")

    # Semantic search: therapy evidence
    step('Semantic search: "thi cử áp lực thất bại" (counter-evidence CBT)...')
    evidence = ms.search_therapeutic_evidence(
        player_id=player_id,
        query="thi cử áp lực thất bại",
        top_k=3,
    )
    ok(f"Found {len(evidence)} therapeutic evidence(s)")
    for i, ev in enumerate(evidence):
        info(f"  {i+1}. {str(ev)[:80]}...")


def test_mem0_working_context(ms, player_id, sess_id):
    banner("PART B-3: MEM0 — Working Context (what LLM sees in its prompt)")

    step(f"Building working context for session {sess_id[:8]}...")
    context = ms.get_working_context(
        player_id=player_id,
        session_id=sess_id,
        query="Minh đang lo lắng về kỳ thi",
    )
    ok("Working context generated. This is what the LLM would receive:\n")
    print("    ┌" + "─" * 62 + "┐")
    for line in context.split("\n"):
        # Truncate long lines
        display = line[:60]
        print(f"    │ {display:<60} │")
    print("    └" + "─" * 62 + "┘")


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────
async def main():
    print("🧪 THẤU CẢM DATA PIPELINE TEST")
    print(f"   SUPABASE_DB_PASSWORD set: {'YES' if os.getenv('SUPABASE_DB_PASSWORD') else 'NO (will use Qdrant)'}")

    # Part A: Supabase direct
    player_id, sess_id = await test_supabase_crud()
    
    print(f"   Using real DB Player ID:  {player_id}")
    print(f"   Using real DB Session ID: {sess_id}")

    # Part B: Mem0
    ms = test_mem0_write(player_id, sess_id)
    test_mem0_read(ms, player_id)
    test_mem0_working_context(ms, player_id, sess_id)

    banner("ALL TESTS COMPLETE ✨")
    print("  Review the output above to verify data flows correctly.\n")


if __name__ == "__main__":
    asyncio.run(main())
