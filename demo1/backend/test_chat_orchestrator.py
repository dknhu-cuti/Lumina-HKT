"""
test_chat_orchestrator.py
─────────────────────────────────────────────────────────────────────────────
Interactive AI Chat Test.

This test connects to Supabase, prompts you to create a test profile,
and then runs an interactive chat loop.
Every time you type a message:
1. The message is sent to LangGraph (TherapyOrchestrator).
2. The Orchestrator calculates your Emotion Data dynamically.
3. The Orchestrator drafts a therapeutic response.
4. The system prints out the real AI reply and your Emotion Data!

Type /quit to exit and clean up the database.
─────────────────────────────────────────────────────────────────────────────
"""
import sys
import os
import asyncio
import uuid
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

from dotenv import load_dotenv
load_dotenv()

from rich.console import Console
from rich.panel import Panel

console = Console()

# ── Main ─────────────────────────────────────────────────────────────────────
async def main():
    console.print("\n[bold cyan]═"*65)
    console.print("[bold cyan]  THẤU CẢM — Full AI Orchestrator Chat Test")
    console.print("[bold cyan]═"*65 + "\n")

    # 1. Connect to Database
    console.print("[dim]Đang kết nối database Supabase...[/dim]")
    from core.database import get_supabase, connect_db
    await connect_db()
    sb = get_supabase()
    console.print("[green]✅ Supabase connected[/green]\n")

    # 2. Player Setup
    console.print("[bold yellow]─── Cài đặt Người Chơi ───[/bold yellow]")
    nickname = input("Nhập tên (Mặc định 'Minh'): ").strip() or "Minh"
    age_str = input("Nhập tuổi (Mặc định 20): ").strip()
    age = int(age_str) if age_str.isdigit() else 20
    pronoun = input("Xưng hô (anh/chị/em/bạn - Mặc định 'anh'): ").strip() or "anh"

    # Create dummy account safely for UUID integrity
    console.print("\n[dim]Đang tạo tài khoản ảo trên Supabase...[/dim]")
    acc_res = await sb.table("accounts").insert({
        "username": f"chat_test_{uuid.uuid4().hex[:6]}",
        "password_hash": "test"
    }).execute()
    player_id = acc_res.data[0]["player_id"]

    await sb.table("players").insert({
        "player_id": player_id,
        "nickname": nickname,
        "age": age,
        "preferred_pronoun": pronoun,
        "psychological_profile": {"pronoun": pronoun, "description": f"{nickname}, {age} tuổi"}
    }).execute()

    sess_res = await sb.table("therapy_sessions").insert({
        "player_id": player_id,
        "session_summary": "Test chat agent session",
        "outcome_status": "in_progress"
    }).execute()
    session_id = sess_res.data[0]["session_id"]
    
    await sb.table("session_contexts").insert({
        "session_id": session_id,
        "player_id": player_id,
        "main_topic": "Test",
        "current_emotion": "neutral"
    }).execute()

    console.print(f"[green]✅ Đã tạo Session và Player thành công (ID: {player_id[:8]})[/green]\n")

    # 3. Load Orchestrator
    console.print("[dim]Khởi tạo LangGraph Orchestrator (Mem0, EmotionAgent, DirectorAgent)...[/dim]")
    from agents.orchestrator import TherapyOrchestrator
    orchestrator = TherapyOrchestrator()
    console.print("[green]✅ Hệ thống AI đã sẵn sàng![/green]\n")

    console.print("[bold green]─── CHAT MODE BẮT ĐẦU ───[/bold green]")
    console.print("[dim]Gõ tin nhắn để gửi cho AI. Gõ '/quit' để thoát.[/dim]\n")

    msg_count = 0

    while True:
        try:
            # Nhận input từ người dùng
            user_input = input(f"\n[bold green]{nickname}[/bold green] › ").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if not user_input:
            continue

        if user_input.lower() in ("/quit", "/exit", "/q"):
            break

        msg_count += 1

        # Chạy Graph Thật 
        initial_state = {
            "player_id": player_id,
            "session_id": session_id,
            "user_input": user_input,
            "is_system_event": False,
            "emotion_data": {},
            "director_draft": {},
            "is_safe": True,
            "final_response": {},
            "retry_count": 0
        }

        with console.status("[bold cyan]Đang xử lý (Emotion Analysis -> Mem0 -> Director...)", spinner="dots"):
            final_state = await orchestrator.app.ainvoke(initial_state)

        # Trích xuất dữ liệu
        emotion_json = final_state.get("emotion_data", {})
        final_response = final_state.get("final_response", {})
        dialogue = final_response.get("text", "...")

        # Hiển thị cảm xúc phân tích được
        if emotion_json:
            dom_emotion = emotion_json.get("dominant_emotion", "neutral")
            intensity = emotion_json.get("intensity", 0.0)
            console.print(f"  [dim italic]=> AI phát hiện cảm xúc: {dom_emotion} (Mức độ: {intensity:.1f})[/dim italic]")

        # Hiển thị kết quả trả về của hệ thống
        console.print(Panel(
            f"[bold]{dialogue}[/bold]\n\n[italic dim]Trạng thái Game: {final_response.get('emotion')} | Gợi ý Map: {final_response.get('map_updates', {}).get('map_theme')}[/italic dim]", 
            title="🎯 AI Phản Hồi", 
            border_style="cyan"
        ))

    # 4. Cleanup
    console.print("\n[bold yellow]─── KẾT THÚC ───[/bold yellow]")
    cleanup = input(f"Bạn có muốn xoá dữ liệu test của {nickname} khỏi Supabase? (y/N): ").strip().lower()
    
    if cleanup == "y":
        console.print("\n[dim]Đang dọn dẹp Supabase...[/dim]")
        await sb.table("players").delete().eq("player_id", player_id).execute()
        await sb.table("accounts").delete().eq("player_id", player_id).execute()
        console.print("[green]✅ Đã dọn dẹp sạch sẽ![/green]")
    else:
        console.print("[dim]Đã giữ lại dữ liệu trong Supabase.[/dim]")

    console.print("\n👋 Tạm biệt!\n")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
