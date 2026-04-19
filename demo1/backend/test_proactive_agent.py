import sys
import os
import asyncio
import json
import uuid
import traceback
import aioconsole
import warnings
import logging

from rich.console import Console
from rich import print as rprint
from rich.panel import Panel

# Đảm bảo in được tiếng Việt trên console Windows
sys.stdout.reconfigure(encoding='utf-8')
sys.stdin.reconfigure(encoding='utf-8')
warnings.filterwarnings("ignore")
logging.disable(logging.WARNING)

# Thêm thư mục hiện tại (backend) vào path để import được agents and core
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

os.environ["MEM0_TELEMETRY"] = "false"

from dotenv import load_dotenv
load_dotenv()

from core.database import get_supabase, connect_db
from agents.orchestrator import TherapyOrchestrator

console = Console()

async def process_turn(orchestrator, user_input: str, is_system_event: bool, player_id: str, session_id: str):
    """
    Sử dụng TherapyOrchestrator thật để xử lý tin nhắn
    """
    try:
        # [1] FRONTEND REQUEST
        frontend_req = {
            "user_input": user_input,
            "is_system_event": is_system_event,
            "player_id": player_id,
            "session_id": session_id
        }
        console.print("\n[bold cyan]─── [1] FRONTEND REQUEST (REAL SYSTEM) ───[/bold cyan]")
        console.print_json(data=frontend_req)

        initial_state = {
            "player_id": player_id,
            "session_id": session_id,
            "user_input": user_input,
            "is_system_event": is_system_event,
            "emotion_data": {},
            "director_draft": {},
            "is_safe": True,
            "final_response": {},
            "retry_count": 0
        }

        # [CHẠY GRAPH THẬT]
        final_state = await orchestrator.app.ainvoke(initial_state)

        # [2] EMOTION ANALYSIS STATE
        emotion_json = final_state.get("emotion_data", {})
        console.print("\n[bold magenta]─── [2] EMOTION ANALYSIS STATE (REAL AGENT) ───[/bold magenta]")
        if emotion_json:
            console.print_json(data=emotion_json)
        else:
            console.print("[yellow]Không có dữ liệu Emotion (có thể Node Director chạy thẳng do System Event)[/yellow]")

        # [3] DIRECTOR DRAFT STATE
        director_json = final_state.get("director_draft", {})
        console.print("\n[bold yellow]─── [3] DIRECTOR DRAFT STATE (REAL AGENT) ───[/bold yellow]")
        console.print_json(data=director_json)

        # [4] FINAL RESPONSE TO FRONTEND
        final_response = final_state.get("final_response", {})
        dialogue = final_response.get("text", "...")
        console.print("\n[bold green]─── [4] FINAL RESPONSE TO FRONTEND ───[/bold green]")
        
        console.print(Panel(
            f"[bold]{dialogue}[/bold]\n\n[italic dim]Emotion: {final_response.get('emotion')} | Map Theme: {final_response.get('map_updates', {}).get('map_theme')}[/italic dim]", 
            title="🎯 System Orchestrator Response", 
            border_style="green"
        ))
        
    except Exception as e:
        console.print(f"[bold red]Lỗi hệ thống thật: {e}[/bold red]")
        traceback.print_exc()


async def main():
    console.print("[bold black on white] === KHỞI ĐỘNG REAL SYSTEM AGENT TEST (PROACTIVE) === [/bold black on white]\n")
    
    console.print("[dim]Đang kết nối database Supabase...[/dim]")
    await connect_db()
    sb = get_supabase()

    # Create dummy account safely for UUID integrity
    acc_res = await sb.table("accounts").insert({
        "username": f"batman_{uuid.uuid4().hex[:6]}",
        "password_hash": "test"
    }).execute()
    player_id = acc_res.data[0]["player_id"]

    await sb.table("players").insert({
        "player_id": player_id,
        "nickname": "Batman Test",
        "age": 30,
        "preferred_pronoun": "anh",
        "psychological_profile": {"pronoun": "anh"}
    }).execute()

    sess_res = await sb.table("therapy_sessions").insert({
        "player_id": player_id,
        "session_summary": "Test proactive agent session",
        "outcome_status": "in_progress"
    }).execute()
    session_id = sess_res.data[0]["session_id"]
    
    await sb.table("session_contexts").insert({
        "session_id": session_id,
        "player_id": player_id,
        "main_topic": "Test",
        "current_emotion": "neutral"
    }).execute()

    console.print(f"[green]Đã khởi tạo Session và Player thật (ID: {player_id[:8]})[/green]\n")

    # Load agent
    orchestrator = TherapyOrchestrator()

    # 5.1 Khởi động tự động sự kiện SESSION_START
    await process_turn(orchestrator, "[SYSTEM_EVENT]: SESSION_START", True, player_id, session_id)
    
    while True:
        try:
            console.print("\n[dim]Đang đợi bạn (60s idle sẽ kích hoạt Agent...)[/dim]")
            
            task1 = asyncio.create_task(aioconsole.ainput("Bạn: "))
            task2 = asyncio.create_task(asyncio.sleep(60))
            
            done, pending = await asyncio.wait(
                [task1, task2],
                return_when=asyncio.FIRST_COMPLETED
            )
            
            if task1 in done:
                user_text = task1.result().strip()
                if user_text.lower() in ['exit', 'quit']:
                    task2.cancel()
                    break
                if user_text:
                    task2.cancel()
                    await process_turn(orchestrator, user_text, False, player_id, session_id)
                else:
                    task2.cancel()
            elif task2 in done:
                task1.cancel()
                console.print("\n[dim]... (Người dùng không phản hồi trong 60 giây) ...[/dim]")
                await process_turn(orchestrator, "[SYSTEM_EVENT]: PLAYER_IDLE_60S", True, player_id, session_id)
                
        except Exception as e:
            console.print(f"[bold red]Lỗi vòng lặp: {e}[/bold red]")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
