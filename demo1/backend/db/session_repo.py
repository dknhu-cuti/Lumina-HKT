"""
db/session_repo.py
──────────────────
Session lifecycle & context tracking via Supabase async client.
"""
import logging
from core.database import get_supabase

logger = logging.getLogger(__name__)


async def create_session(player_id: str) -> str:
    logger.info(f"[session_repo] Bắt đầu create_session cho player_id={player_id}")
    print(f"[session_repo] create_session | player_id={player_id}")
    
    sb = get_supabase()

    # Bước 1: Tạo therapy_session
    try:
        session_result = (
            await sb.table("therapy_sessions")
            .insert({"player_id": player_id})
            .execute()
        )
        session_id = session_result.data[0]["session_id"]
        print(f"[session_repo] ✅ therapy_sessions created | session_id={session_id}")
    except Exception as e:
        print(f"[session_repo] ❌ FAIL therapy_sessions INSERT: {e}")
        raise e

    # Bước 2: Tạo session_contexts (short-term memory)
    try:
        await sb.table("session_contexts").insert({
            "session_id": session_id,
            "player_id": player_id,
        }).execute()
        print(f"[session_repo] ✅ session_contexts created")
    except Exception as e1:
        # Không dừng hẳn chương trình — session ID vẫn dùng được cho chat
        print(f"[session_repo] ⚠️  session_contexts failed ({e1}) — bỏ qua, session vẫn hoạt động")

    print(f"[session_repo] 🎉 create_session DONE | session_id={session_id}")
    return str(session_id)


async def update_session_context(
    session_id: str,
    current_emotion: str = None,
    crisis_level: str = None,
    main_topic: str = None,
    key_entities: dict = None,
    trigger_event: str = None,
    user_intent: str = None,
    cognitive_distortion: str = None,
):
    sb = get_supabase()

    updates = {}
    if current_emotion is not None:
        updates["current_emotion"] = current_emotion
    if crisis_level is not None:
        updates["crisis_level"] = crisis_level
    if main_topic is not None:
        updates["main_topic"] = main_topic
    if key_entities is not None:
        updates["key_entities"] = key_entities
    if trigger_event is not None:
        updates["trigger_event"] = trigger_event
    if user_intent is not None:
        updates["user_intent"] = user_intent
    if cognitive_distortion is not None:
        updates["cognitive_distortion"] = cognitive_distortion

    if not updates:
        return

    await (
        sb.table("session_contexts")
        .update(updates)
        .eq("session_id", session_id)
        .execute()
    )


# Backward-compatible alias (tên cũ session_memo → session_contexts)
update_session_memo = update_session_context


async def end_session(session_id: str, player_id: str):
    sb = get_supabase()
    await (
        sb.table("therapy_sessions")
        .update({"ended_at": "now()"})
        .eq("session_id", session_id)
        .eq("player_id", player_id)
        .execute()
    )
