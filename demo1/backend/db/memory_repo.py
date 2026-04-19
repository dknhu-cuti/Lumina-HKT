"""
db/memory_repo.py
─────────────────
Memory & emotion CRUD operations via Supabase async client.

Actual Supabase tables used:
  - emotion_and_crisis_logs: log_id, session_id, player_id, plutchik_scores, 
      crisis_level, trigger_event, cognitive_distortion, logged_at
  - therapy_sessions: session_id, player_id, started_at, ended_at, 
      session_summary, outcome_status, intervention_used, is_successful
"""

from core.database import get_supabase


async def log_emotion_and_crisis(
    player_id: str,
    session_id: str,
    joy: float = 0.0,
    trust: float = 0.0,
    fear: float = 0.0,
    surprise: float = 0.0,
    sadness: float = 0.0,
    disgust: float = 0.0,
    anger: float = 0.0,
    anticipation: float = 0.0,
    crisis_level: str = "none",
    trigger_event: str = None,
    cognitive_distortion: str = None,
):
    sb = get_supabase()
    plutchik_scores = {
        "joy": joy, "trust": trust, "fear": fear, "surprise": surprise,
        "sadness": sadness, "disgust": disgust, "anger": anger, "anticipation": anticipation,
    }
    row = {
        "player_id": player_id,
        "session_id": session_id,
        "plutchik_scores": plutchik_scores,
        "crisis_level": crisis_level,
    }
    if trigger_event is not None:
        row["trigger_event"] = trigger_event
    if cognitive_distortion is not None:
        row["cognitive_distortion"] = cognitive_distortion

    result = await sb.table("emotion_and_crisis_logs").insert(row).execute()
    return str(result.data[0]["log_id"]) if result and getattr(result, "data", None) else None


async def get_recent_emotions(player_id: str, limit: int = 5) -> list:
    sb = get_supabase()
    result = (
        await sb.table("emotion_and_crisis_logs")
        .select("log_id, session_id, logged_at, plutchik_scores, crisis_level, trigger_event, cognitive_distortion")
        .eq("player_id", player_id)
        .order("logged_at", desc=True)
        .limit(limit)
        .execute()
    )
    return getattr(result, "data", []) if result else []


async def write_therapy_session(
    player_id: str,
    session_id: str,
    outcome_status: str,
    intervention_used: str = None,
    session_summary: str = None,
    is_successful: bool = None,
):
    sb = get_supabase()
    updates = {
        "outcome_status": outcome_status,
        "ended_at": "now()",
    }
    if intervention_used is not None:
        updates["intervention_used"] = intervention_used
    if session_summary is not None:
        updates["session_summary"] = session_summary
    if is_successful is not None:
        updates["is_successful"] = is_successful

    result = (
        await sb.table("therapy_sessions")
        .update(updates)
        .eq("session_id", session_id)
        .eq("player_id", player_id)
        .execute()
    )
    data = getattr(result, "data", []) if result else []
    return str(data[0]["session_id"]) if data else None
