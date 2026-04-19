"""
test_chat_agent.py
─────────────────────────────────────────────────────────────────────────────
Interactive Agent Chat Test — Thấu Cảm

1. Enter your name and age from the keyboard
2. Type any message → the system will:
   • Run EmotionAnalysisAgent   → auto-calculate Plutchik emotion scores
   • Run DirectorAgent          → generate a therapeutic reply
   • Run VerifiedAgent          → safety check
   • Display the final response + full emotion breakdown

Commands:
  /quit   — Exit the test

Run:  python test_chat_agent.py
─────────────────────────────────────────────────────────────────────────────
"""
import sys
import os
import asyncio
import uuid
import json
import warnings
import logging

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


# ── Colors ───────────────────────────────────────────────────────────────────
class C:
    BOLD    = "\033[1m"
    DIM     = "\033[2m"
    CYAN    = "\033[36m"
    GREEN   = "\033[32m"
    YELLOW  = "\033[33m"
    MAGENTA = "\033[35m"
    RED     = "\033[31m"
    BLUE    = "\033[34m"
    WHITE   = "\033[97m"
    RESET   = "\033[0m"


def header(text):
    print(f"\n{C.CYAN}{'═' * 65}{C.RESET}")
    print(f"{C.CYAN}{C.BOLD}  {text}{C.RESET}")
    print(f"{C.CYAN}{'═' * 65}{C.RESET}")


def section(text):
    print(f"\n  {C.MAGENTA}{C.BOLD}── {text} ──{C.RESET}")


def info(text):
    print(f"  {C.DIM}ℹ️  {text}{C.RESET}")


def success(text):
    print(f"  {C.GREEN}✅ {text}{C.RESET}")


def warn(text):
    print(f"  {C.YELLOW}⚠️  {text}{C.RESET}")


def error(text):
    print(f"  {C.RED}❌ {text}{C.RESET}")


def print_emotion_card(emotion_data: dict):
    """Pretty-print the Plutchik emotion scores as a visual card."""
    section("Emotion Analysis")

    plutchik = emotion_data.get("plutchik_scores", {})
    dominant = emotion_data.get("dominant_emotion", "?")
    intensity = emotion_data.get("intensity", 0.0)
    red_flag = emotion_data.get("is_red_flag", False)
    distortion = emotion_data.get("cognitive_distortion")
    topic = emotion_data.get("context_topic", "?")
    implicit = emotion_data.get("implicit_facts", [])

    # Emotion bar chart
    bar_width = 20
    emojis = {
        "joy": "😊", "trust": "🤝", "fear": "😨", "surprise": "😲",
        "sadness": "😢", "disgust": "🤮", "anger": "😡", "anticipation": "🔮"
    }
    for emo in ["joy", "trust", "fear", "surprise", "sadness", "disgust", "anger", "anticipation"]:
        score = plutchik.get(emo, 0.0)
        filled = int(score * bar_width)
        bar = f"{'█' * filled}{'░' * (bar_width - filled)}"
        emoji = emojis.get(emo, "•")
        color = C.GREEN if score < 0.3 else (C.YELLOW if score < 0.6 else C.RED)
        print(f"    {emoji} {emo:<14} {color}{bar}{C.RESET}  {score:.2f}")

    print()
    print(f"    {C.BOLD}Dominant:{C.RESET}         {C.CYAN}{dominant}{C.RESET}")
    print(f"    {C.BOLD}Intensity:{C.RESET}        {intensity:.2f}")
    flag_color = C.RED if red_flag else C.GREEN
    flag_text = "⚠️  YES — Crisis Detected!" if red_flag else "✅ No"
    print(f"    {C.BOLD}Red Flag:{C.RESET}         {flag_color}{flag_text}{C.RESET}")
    if distortion:
        print(f"    {C.BOLD}Cog. Distortion:{C.RESET} {C.YELLOW}{distortion}{C.RESET}")
    print(f"    {C.BOLD}Topic:{C.RESET}            {topic}")
    if implicit:
        print(f"    {C.BOLD}Implicit Facts:{C.RESET}  {', '.join(implicit)}")


def print_agent_reply(final_response: dict):
    """Pretty-print the agent's reply and map updates."""
    section("Agent Reply")

    text = final_response.get("text", "(no reply)")
    emotion = final_response.get("emotion", "normal")
    map_updates = final_response.get("map_updates", {})

    # Reply bubble
    print(f"\n    {C.CYAN}┌{'─' * 58}┐{C.RESET}")
    # Word-wrap the text to fit the box
    words = text.split()
    lines = []
    current_line = ""
    for w in words:
        if len(current_line) + len(w) + 1 <= 56:
            current_line += (" " if current_line else "") + w
        else:
            lines.append(current_line)
            current_line = w
    if current_line:
        lines.append(current_line)

    for line in lines:
        padded = line.ljust(56)
        print(f"    {C.CYAN}│{C.RESET} {C.WHITE}{padded}{C.RESET} {C.CYAN}│{C.RESET}")
    print(f"    {C.CYAN}└{'─' * 58}┘{C.RESET}")

    # Metadata
    print(f"\n    {C.BOLD}Guardian Emotion:{C.RESET}  {emotion}")
    if map_updates:
        theme = map_updates.get("map_theme", "normal")
        music = map_updates.get("music_track", "normal")
        effects = map_updates.get("effects", [])
        theme_emojis = {"rainy": "🌧️", "bit_sunny": "⛅", "normal": "🌤️", "dark": "🌑"}
        music_emojis = {"sad_that_tinh": "💔", "sad_general": "😢", "joy": "🎉", "normal": "🎵", "motivated": "🔥"}
        print(f"    {C.BOLD}Map Theme:{C.RESET}         {theme_emojis.get(theme, '🗺️')}  {theme}")
        print(f"    {C.BOLD}Music Track:{C.RESET}       {music_emojis.get(music, '🎵')}  {music}")
        if effects:
            print(f"    {C.BOLD}Effects:{C.RESET}           {', '.join(effects) if isinstance(effects, list) else effects}")


# ── Main ─────────────────────────────────────────────────────────────────────
async def main():
    header("THẤU CẢM — Interactive Agent Chat Test")
    print(f"""
  {C.DIM}This test runs the FULL agent pipeline for every message:{C.RESET}
    {C.YELLOW}EmotionAnalysisAgent{C.RESET} → {C.YELLOW}DirectorAgent{C.RESET} → {C.YELLOW}VerifiedAgent{C.RESET}
  {C.DIM}You will see the emotion breakdown + agent reply after each message.{C.RESET}
""")

    # ── Step 1: Connect to Supabase ──────────────────────────────────────────
    print(f"  {C.DIM}Connecting to Supabase...{C.RESET}")
    from core.database import get_supabase, connect_db
    await connect_db()
    sb = get_supabase()
    success("Supabase connected")

    # ── Step 2: Initialize Mem0 ──────────────────────────────────────────────
    print(f"  {C.DIM}Initializing Mem0 MemoryService...{C.RESET}")
    from core.memory_service import MemoryService
    MemoryService._instance = None
    MemoryService._initialized = False
    ms = MemoryService()
    success("MemoryService ready")

    # ── Step 3: Initialize the Orchestrator ──────────────────────────────────
    print(f"  {C.DIM}Compiling TherapyOrchestrator (LangGraph)...{C.RESET}")
    from agents.orchestrator import TherapyOrchestrator
    orchestrator = TherapyOrchestrator()
    success("TherapyOrchestrator compiled & ready")

    # Keep a reference to the emotion agent for displaying raw analysis
    emotion_agent = orchestrator.emotion_agent

    # ── Step 4: Player Setup ─────────────────────────────────────────────────
    header("Player Setup")
    print()
    nickname = input(f"  {C.BOLD}👤 Enter your name:{C.RESET} ").strip()
    if not nickname:
        nickname = "Minh"
        info(f"Using default name: {nickname}")

    age_str = input(f"  {C.BOLD}🎂 Enter your age:{C.RESET}  ").strip()
    age = int(age_str) if age_str.isdigit() else 20
    if not age_str.isdigit():
        info(f"Using default age: {age}")

    # Create account + player in Supabase
    print()
    info("Creating account & player in Supabase...")
    acc_res = await sb.table("accounts").insert({
        "username": f"test_{nickname.lower()}_{uuid.uuid4().hex[:6]}",
        "password_hash": "test_hash_not_real"
    }).execute()
    player_id = acc_res.data[0]["player_id"]

    await sb.table("players").insert({
        "player_id": player_id,
        "nickname": nickname,
        "age": age,
        "preferred_pronoun": "bạn",
        "psychological_profile": {
            "pronoun": "bạn",
            "description": f"{nickname}, {age} tuổi",
        }
    }).execute()
    success(f"Player created → {C.BOLD}{nickname}{C.RESET}, {age} tuổi  (ID: {player_id[:8]}...)")

    # Store profile in Mem0
    info("Saving profile facts to Mem0...")
    ms.add_persistent_fact(player_id, f"Người chơi tên là {nickname}, {age} tuổi.")
    success("Profile facts stored")

    # Create therapy session
    sess_res = await sb.table("therapy_sessions").insert({
        "player_id": player_id,
        "session_summary": "Interactive agent chat test",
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

    # ── Step 5: Chat Loop ────────────────────────────────────────────────────
    header("Chat Mode")
    print(f"""
  {C.DIM}Type any message in Vietnamese or English.
  The full agent pipeline will process it and respond.{C.RESET}
    {C.YELLOW}/quit{C.RESET}  — Exit the test
""")

    msg_count = 0

    while True:
        try:
            user_input = input(f"\n  {C.GREEN}{C.BOLD}🗣️  {nickname}{C.RESET} › ").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if not user_input:
            continue

        if user_input.lower() in ("/quit", "/exit", "/q"):
            break

        msg_count += 1
        print(f"\n  {C.DIM}{'─' * 60}{C.RESET}")
        info(f"Processing message #{msg_count}...")

        # ── A) Run Emotion Analysis separately to display ─────────────────
        print(f"  {C.DIM}  → Running EmotionAnalysisAgent...{C.RESET}")
        try:
            emotion_data = await emotion_agent.analyze(
                player_id=player_id,
                session_id=session_id,
                user_message=user_input
            )
        except Exception as e:
            error(f"Emotion analysis failed: {e}")
            emotion_data = {
                "plutchik_scores": {k: 0.0 for k in ["joy","trust","fear","surprise","sadness","disgust","anger","anticipation"]},
                "dominant_emotion": "error",
                "intensity": 0.0,
                "is_red_flag": False,
                "context_topic": "error"
            }

        # Display the emotion card
        print_emotion_card(emotion_data)

        # ── B) Log emotion to Supabase ────────────────────────────────────
        try:
            await sb.table("emotion_and_crisis_logs").insert({
                "session_id": session_id,
                "player_id": player_id,
                "plutchik_scores": emotion_data.get("plutchik_scores", {}),
                "crisis_level": "high" if emotion_data.get("is_red_flag") else "none",
                "trigger_event": user_input[:200],
            }).execute()
            info("Emotion logged to Supabase ✓")
        except Exception as e:
            warn(f"Failed to log emotion to Supabase: {e}")

        # ── C) Run Director Agent with the emotion ────────────────────────
        print(f"\n  {C.DIM}  → Running DirectorAgent + VerifiedAgent...{C.RESET}")
        try:
            from core.models import EmotionAnalysis
            emotion_obj = EmotionAnalysis(**emotion_data)
            director_result = await orchestrator.director_agent.generate_therapy_response(
                player_id=player_id,
                session_id=session_id,
                emotion=emotion_obj,
                user_message=user_input
            )

            # Build final response like the orchestrator does
            dialogue = director_result.get("dialogue", {})
            from agents.orchestrator import _map_tone_to_emotion
            final_response = {
                "text": dialogue.get("text", "Mình đang lắng nghe bạn..."),
                "emotion": _map_tone_to_emotion(dialogue.get("tone", "normal")),
                "map_updates": director_result.get("map_updates", {
                    "map_theme": "normal",
                    "music_track": "normal",
                    "effects": []
                })
            }
        except Exception as e:
            error(f"Director agent failed: {e}")
            final_response = {
                "text": "Mình ở đây, bạn cứ chia sẻ thêm nhé...",
                "emotion": "normal",
                "map_updates": {"map_theme": "normal", "music_track": "normal", "effects": []}
            }

        # Display the agent reply
        print_agent_reply(final_response)
        print(f"\n  {C.DIM}{'─' * 60}{C.RESET}")

    # ── Cleanup ──────────────────────────────────────────────────────────────
    header("Session Complete")
    print(f"""
  {C.BOLD}Player:{C.RESET}          {nickname}, {age} tuổi
  {C.BOLD}Messages sent:{C.RESET}   {msg_count}
  {C.BOLD}Player ID:{C.RESET}       {player_id}
  {C.BOLD}Session ID:{C.RESET}      {session_id}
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
            success("Test data deleted from Supabase")
        except Exception as e:
            error(f"Cleanup failed: {e}")
    else:
        info("Data kept in Supabase. You can view it in the dashboard.")

    print(f"\n  {C.DIM}Goodbye! 👋{C.RESET}\n")


if __name__ == "__main__":
    asyncio.run(main())
