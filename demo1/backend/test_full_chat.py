"""
test_full_chat.py
─────────────────────────────────────────────────────────────────────────────
Interactive CLI test for the Thấu Cảm healing system.

You type your name and age, then chat freely. For each message:
  1. EmotionAnalysisAgent analyzes your emotion (Plutchik wheel)
  2. DirectorAgent generates a therapeutic reply
  3. VerifiedAgent checks safety
  4. Emotion data is logged to Supabase
  5. Everything is displayed in real-time

Commands:
  /context   — Show the full Working Context the LLM sees
  /memories  — List all stored memories for this player
  /emotion   — Show the last emotion analysis result
  /quit      — Exit the test

Run: python test_full_chat.py
─────────────────────────────────────────────────────────────────────────────
"""
import sys
import os
import asyncio
import uuid
import json
import warnings
import logging
import time

# ── Setup ────────────────────────────────────────────────────────────────────
sys.stdout.reconfigure(encoding="utf-8")
sys.stdin.reconfigure(encoding="utf-8")
warnings.filterwarnings("ignore")
logging.disable(logging.WARNING)

os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["MEM0_TELEMETRY"] = "false"

current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

os.environ["QDRANT_PATH"] = os.path.join(current_dir, ".qdrant_test_storage")

from dotenv import load_dotenv
load_dotenv()

# Force Mem0 to use Qdrant instead of pgvector for tests
# os.environ["SUPABASE_DB_PASSWORD"] = ""

# ── Colors ───────────────────────────────────────────────────────────────────
class C:
    BOLD    = "\033[1m"
    DIM     = "\033[2m"
    ITALIC  = "\033[3m"
    CYAN    = "\033[36m"
    GREEN   = "\033[32m"
    YELLOW  = "\033[33m"
    MAGENTA = "\033[35m"
    RED     = "\033[31m"
    BLUE    = "\033[34m"
    WHITE   = "\033[97m"
    RESET   = "\033[0m"
    BG_BLUE = "\033[44m"
    BG_MAG  = "\033[45m"


def header(text):
    print(f"\n{C.CYAN}{'═' * 65}{C.RESET}")
    print(f"{C.CYAN}{C.BOLD}  {text}{C.RESET}")
    print(f"{C.CYAN}{'═' * 65}{C.RESET}")


def sub_header(text):
    print(f"\n  {C.MAGENTA}{'─' * 60}{C.RESET}")
    print(f"  {C.MAGENTA}{C.BOLD}  {text}{C.RESET}")
    print(f"  {C.MAGENTA}{'─' * 60}{C.RESET}")


def info(text):
    print(f"  {C.DIM}ℹ️  {text}{C.RESET}")


def success(text):
    print(f"  {C.GREEN}✅ {text}{C.RESET}")


def warn(text):
    print(f"  {C.YELLOW}⚠️  {text}{C.RESET}")


def error(text):
    print(f"  {C.RED}❌ {text}{C.RESET}")


def print_emotion_bar(label, value, max_width=30):
    """Render a colored bar for an emotion value (0.0 - 1.0)."""
    filled = int(value * max_width)
    bar = "█" * filled + "░" * (max_width - filled)
    
    # Color based on intensity
    if value >= 0.7:
        color = C.RED
    elif value >= 0.4:
        color = C.YELLOW
    elif value > 0.0:
        color = C.GREEN
    else:
        color = C.DIM
    
    print(f"    {label:>14}: {color}{bar}{C.RESET} {value:.2f}")


def display_emotion_data(emotion_data: dict):
    """Pretty-print the full emotion analysis result."""
    sub_header("🎭 EMOTION ANALYSIS")
    
    # Plutchik wheel scores
    plutchik = emotion_data.get("plutchik_scores", {})
    emotion_order = ["joy", "trust", "fear", "surprise", "sadness", "disgust", "anger", "anticipation"]
    
    print(f"\n  {C.BOLD}  Plutchik Wheel Scores:{C.RESET}")
    for emo in emotion_order:
        val = plutchik.get(emo, 0.0)
        print_emotion_bar(emo.capitalize(), val)
    
    # Dominant emotion
    dominant = emotion_data.get("dominant_emotion", "neutral")
    intensity = emotion_data.get("intensity", 0.0)
    is_red_flag = emotion_data.get("is_red_flag", False)
    distortion = emotion_data.get("cognitive_distortion")
    context = emotion_data.get("context_topic", "")
    implicit_facts = emotion_data.get("implicit_facts", [])
    
    print()
    print(f"    {C.BOLD}Dominant Emotion:{C.RESET} {C.CYAN}{dominant}{C.RESET}")
    print(f"    {C.BOLD}      Intensity:{C.RESET} {C.CYAN}{intensity:.2f}{C.RESET}")
    
    if is_red_flag:
        print(f"    {C.RED}{C.BOLD}  🚨 RED FLAG:{C.RESET} {C.RED}YES — Crisis intervention may be needed{C.RESET}")
    else:
        print(f"    {C.BOLD}      Red Flag:{C.RESET} {C.GREEN}No{C.RESET}")
    
    if distortion:
        print(f"    {C.YELLOW}{C.BOLD}   Distortion:{C.RESET} {C.YELLOW}{distortion}{C.RESET}")
    
    if context:
        print(f"    {C.BOLD}  Context Topic:{C.RESET} {context}")
    
    if implicit_facts:
        print(f"\n    {C.BOLD}  Implicit Facts Discovered:{C.RESET}")
        for fact in implicit_facts:
            print(f"      {C.DIM}• {fact}{C.RESET}")


def display_agent_reply(reply: dict):
    """Pretty-print the agent's therapeutic response."""
    sub_header("🌿 FOREST GUARDIAN REPLY")
    
    text = reply.get("text", "...")
    emotion = reply.get("emotion", "normal")
    map_updates = reply.get("map_updates", {})
    
    # Display the reply text with nice formatting
    print()
    print(f"  {C.GREEN}{C.BOLD}  Guardian:{C.RESET}")
    # Word-wrap long replies
    words = text.split()
    line = "    "
    for word in words:
        if len(line) + len(word) + 1 > 70:
            print(f"  {C.WHITE}{line}{C.RESET}")
            line = "    " + word
        else:
            line += " " + word if line.strip() else "    " + word
    if line.strip():
        print(f"  {C.WHITE}{line}{C.RESET}")
    
    # Map/Music updates
    print()
    theme = map_updates.get("map_theme", "normal")
    music = map_updates.get("music_track", "normal")
    effects = map_updates.get("effects", [])
    
    theme_emoji = {"rainy": "🌧️", "bit_sunny": "🌤️", "normal": "🌿", "dark": "🌑"}.get(theme, "🌿")
    music_emoji = {"sad_general": "🎵😢", "sad_that_tinh": "🎵💔", "joy": "🎵😊", "normal": "🎵", "motivated": "🎵💪"}.get(music, "🎵")
    
    print(f"    {C.DIM}Map Theme:{C.RESET}   {theme_emoji} {theme}")
    print(f"    {C.DIM}Music:{C.RESET}       {music_emoji} {music}")
    print(f"    {C.DIM}Tone:{C.RESET}        {emotion}")
    if effects:
        print(f"    {C.DIM}Effects:{C.RESET}     {', '.join(effects) if isinstance(effects, list) else effects}")


# ── Main ─────────────────────────────────────────────────────────────────────
async def main():
    header("THẤU CẢM — Full Agent Chat Test")
    print(f"""
  {C.DIM}This test lets you chat with the Forest Guardian AI.
  Every message you send will be automatically analyzed for emotions,
  and the agent will generate a therapeutic response.{C.RESET}
""")

    # ── Step 1: Collect player info from keyboard first (to avoid DB timeout) ─
    header("👤 Player Setup")
    print()
    
    name = input(f"  {C.BOLD}{C.CYAN}Enter your name:{C.RESET} ").strip()
    if not name:
        name = "Minh"
        info(f"Using default name: {name}")
    
    age_str = input(f"  {C.BOLD}{C.CYAN}Enter your age:{C.RESET} ").strip()
    age = int(age_str) if age_str.isdigit() else 20
    if not age_str.isdigit():
        info(f"Using default age: {age}")
    
    password = input(f"  {C.BOLD}{C.CYAN}Enter your password:{C.RESET} ").strip()
    if not password:
        password = "test_password"
        info("Using default test password")
        
    pronoun = "bạn"  # Default pronoun for internal generation context

    # ── Step 2: Connect to Supabase ──────────────────────────────────────────
    print(f"\n  {C.DIM}Connecting to Supabase...{C.RESET}")
    import core.database as db
    await db.connect_db()
    sb = db.get_supabase()
    success("Supabase connected")

    # ── Step 3: Initialize Memory + Orchestrator ─────────────────────────────
    print(f"  {C.DIM}Initializing MemoryService...{C.RESET}")
    from core.memory_service import memory_service
    ms = memory_service
    success("MemoryService ready")

    print(f"  {C.DIM}Initializing TherapyOrchestrator (LangGraph)...{C.RESET}")
    
    from agents.orchestrator import TherapyOrchestrator
    orchestrator = TherapyOrchestrator()
    success("Orchestrator ready (EmotionAgent + DirectorAgent + VerifiedAgent)")

    # Import the emotion agent directly so we can get raw emotion data
    from agents.emotion_analysis_agent import EmotionAnalysisAgent
    emotion_agent = EmotionAnalysisAgent()

    # ── Step 4: Create player in Supabase ────────────────────────────────────
    print()
    info("Creating account & player in Supabase...")
    try:
        username = f"test_{name.lower()}_{uuid.uuid4().hex[:6]}"
        acc_res = await sb.table("accounts").insert({
            "username": username,
            "password_hash": password
        }).execute()
        player_id = acc_res.data[0]["player_id"]

        await sb.table("players").insert({
            "player_id": player_id,
            "nickname": name,
            "age": age,
            "preferred_pronoun": pronoun,
            "psychological_profile": {
                "pronoun": pronoun,
                "description": f"{name}, {age} tuổi",
            }
        }).execute()
        success(f"Player created → {C.BOLD}{name}{C.RESET}{C.GREEN}, {age} tuổi (ID: {player_id[:8]}...)")
    except Exception as e:
        error(f"Failed to create player: {e}")
        return

    # Store profile in Mem0
    info("Saving profile to Mem0...")
    ms.add_persistent_fact(player_id, f"Người chơi tên là {name}, {age} tuổi.")
    ms.add_persistent_fact(player_id, f"Xưng hô: {pronoun}.")
    success("Profile facts stored in Mem0")

    # Create therapy session
    sess_res = await sb.table("therapy_sessions").insert({
        "player_id": player_id,
        "session_summary": "Interactive full chat test",
        "outcome_status": "in_progress"
    }).execute()
    session_id = sess_res.data[0]["session_id"]

    await sb.table("session_contexts").insert({
        "session_id": session_id,
        "player_id": player_id,
        "main_topic": "Interactive test",
        "current_emotion": "neutral"
    }).execute()
    success(f"Session created → {session_id[:8]}...")

    # ── Step 5: Interactive Chat Loop ────────────────────────────────────────
    header("💬 Chat Mode")
    print(f"""
  {C.DIM}Type any message to chat with the Forest Guardian.
  The system will automatically analyze your emotions and reply.{C.RESET}

  {C.YELLOW}Commands:{C.RESET}
    {C.YELLOW}/context{C.RESET}    — Show Working Context (what LLM sees)
    {C.YELLOW}/memories{C.RESET}   — List all stored memories
    {C.YELLOW}/emotion{C.RESET}    — Re-display last emotion analysis
    {C.YELLOW}/quit{C.RESET}       — Exit
""")

    msg_count = 0
    last_emotion_data = None

    while True:
        try:
            user_input = input(f"\n  {C.GREEN}{C.BOLD}{name}{C.RESET} › ").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if not user_input:
            continue

        # ── /quit ────────────────────────────────────────────────────────
        if user_input.lower() in ("/quit", "/exit", "/q"):
            break

        # ── /context ─────────────────────────────────────────────────────
        elif user_input.lower() == "/context":
            print()
            info("Building Working Context...")
            ctx = ms.get_working_context(
                player_id=player_id,
                session_id=session_id,
                query=f"{name} đang trò chuyện",
            )
            print(f"\n  {C.CYAN}┌{'─' * 62}┐{C.RESET}")
            for line in ctx.split("\n"):
                truncated = line[:60].ljust(60)
                print(f"  {C.CYAN}│{C.RESET} {truncated} {C.CYAN}│{C.RESET}")
            print(f"  {C.CYAN}└{'─' * 62}┘{C.RESET}")

        # ── /memories ────────────────────────────────────────────────────
        elif user_input.lower() == "/memories":
            print()
            info("Fetching all memories...")
            all_mems = ms.get_all_memories(player_id=player_id)
            success(f"Total: {len(all_mems)} memories")
            for i, mem in enumerate(all_mems, 1):
                text = mem.get("memory") or mem.get("text") or str(mem)
                meta = mem.get("metadata", {})
                mtype = meta.get("type", "short-term") if isinstance(meta, dict) else "?"
                print(f"    {C.DIM}{i:2d}. [{mtype}]{C.RESET} {text[:70]}")

        # ── /emotion ─────────────────────────────────────────────────────
        elif user_input.lower() == "/emotion":
            if last_emotion_data:
                display_emotion_data(last_emotion_data)
            else:
                warn("No emotion data yet. Send a message first!")

        # ── Regular message → Full pipeline ──────────────────────────────
        else:
            msg_count += 1
            print()
            info(f"Processing message #{msg_count}...")
            start_time = time.time()

            # ── Phase 1: Emotion Analysis (standalone call for display) ──
            print(f"  {C.DIM}  ▸ Running EmotionAnalysisAgent...{C.RESET}")
            try:
                emotion_data = await emotion_agent.analyze(
                    player_id=player_id,
                    session_id=session_id,
                    user_message=user_input
                )
                last_emotion_data = emotion_data
            except Exception as e:
                error(f"Emotion analysis failed: {e}")
                emotion_data = None

            # ── Phase 2: Full Orchestrator (Director + Verify + Final) ──
            print(f"  {C.DIM}  ▸ Running TherapyOrchestrator...{C.RESET}")
            try:
                agent_reply = await orchestrator.run_orchestrator(
                    player_id=player_id,
                    session_id=session_id,
                    message=user_input
                )
            except Exception as e:
                error(f"Orchestrator failed: {e}")
                agent_reply = {
                    "text": "Xin lỗi, mình gặp lỗi. Bạn thử lại nhé...",
                    "emotion": "normal",
                    "map_updates": {}
                }

            elapsed = time.time() - start_time

            # ── Phase 3: Log emotion to Supabase ────────────────────────
            if emotion_data:
                try:
                    await sb.table("emotion_and_crisis_logs").insert({
                        "session_id": session_id,
                        "player_id": player_id,
                        "plutchik_scores": emotion_data.get("plutchik_scores", {}),
                        "crisis_level": "high" if emotion_data.get("is_red_flag") else "none",
                        "trigger_event": user_input[:200],
                    }).execute()
                except Exception as e:
                    warn(f"Failed to log emotion to Supabase: {e}")

            # ── Display Results ──────────────────────────────────────────
            if emotion_data:
                display_emotion_data(emotion_data)
            
            display_agent_reply(agent_reply)
            
            print(f"\n  {C.DIM}  ⏱  Total processing time: {elapsed:.2f}s{C.RESET}")

    # ── Cleanup ──────────────────────────────────────────────────────────────
    header("📊 Session Summary")
    print(f"""
  {C.BOLD}Player:{C.RESET}       {name}, {age} tuổi
  {C.BOLD}Messages:{C.RESET}     {msg_count}
  {C.BOLD}Player ID:{C.RESET}    {player_id}
  {C.BOLD}Session ID:{C.RESET}   {session_id}
""")

    cleanup = input(f"  {C.YELLOW}Delete test data from Supabase? (y/N):{C.RESET} ").strip().lower()
    if cleanup == "y":
        info("Cleaning up...")
        try:
            await sb.table("emotion_and_crisis_logs").delete().eq("session_id", session_id).execute()
            await sb.table("session_contexts").delete().eq("session_id", session_id).execute()
            await sb.table("therapy_sessions").delete().eq("session_id", session_id).execute()
            await sb.table("players").delete().eq("player_id", player_id).execute()
            await sb.table("accounts").delete().eq("player_id", player_id).execute()
            success("All test data deleted from Supabase")
        except Exception as e:
            error(f"Cleanup failed: {e}")
    else:
        info("Data kept in Supabase. You can view it in the dashboard.")

    print(f"\n  {C.DIM}Goodbye, {name}! 👋{C.RESET}\n")


if __name__ == "__main__":
    asyncio.run(main())
