"""
db/player_repo.py
─────────────────
Player & Account CRUD operations via Supabase async client.
"""

import json
from core.database import get_supabase


async def create_player(username: str, password_hash: str, age: int = None, gender: str = None, preferred_pronoun: str = None) -> str:
    sb = get_supabase()

    initial_profile = {
        "pronoun": None,
        "description": None,
        "hobbies": None,
        "education": None,
        "occupation": None,
        "dislikes": None,
        "color": None,
        "family": None,
    }

    account_result = (
        await sb.table("accounts")
        .insert({"username": username, "password_hash": password_hash})
        .execute()
    )
    player_id = account_result.data[0]["player_id"]

    row_data = {
        "player_id": player_id,
        "nickname": username,
        "psychological_profile": initial_profile,
    }
    if age is not None:
        row_data["age"] = age
    if gender is not None:
        row_data["Gender"] = gender
    if preferred_pronoun is not None:
        row_data["preferred_pronoun"] = preferred_pronoun

    await sb.table("players").insert(row_data).execute()

    return str(player_id)


async def get_player_by_username(username: str) -> dict | None:
    sb = get_supabase()
    result = (
        await sb.table("accounts")
        .select('player_id, username, password_hash, players(nickname, age, "Gender", preferred_pronoun, healing_goal, bonding_level, psychological_profile, implicit_facts)')
        .eq("username", username)
        .maybe_single()
        .execute()
    )
    if result is None or not getattr(result, "data", None):
        return None

    row = result.data
    player_data = row.pop("players", {}) or {}
    row.update(player_data)
    return row


async def get_player_by_id(player_id: str) -> dict | None:
    sb = get_supabase()
    result = (
        await sb.table("accounts")
        .select('player_id, username, password_hash, last_login, players(nickname, age, "Gender", preferred_pronoun, healing_goal, bonding_level, psychological_profile, implicit_facts, created_at, updated_at)')
        .eq("player_id", player_id)
        .maybe_single()
        .execute()
    )
    if result is None or not getattr(result, "data", None):
        return None

    row = result.data
    player_data = row.pop("players", {}) or {}
    row.update(player_data)
    return row


async def get_player_psychological_profile(player_id: str) -> dict:
    sb = get_supabase()
    result = (
        await sb.table("players")
        .select("psychological_profile")
        .eq("player_id", player_id)
        .maybe_single()
        .execute()
    )
    if result is None or not getattr(result, "data", None):
        return {}
    return result.data.get("psychological_profile") or {}


ALLOWED_PROFILE_FIELDS = {
    "nickname", "age", "Gender", "preferred_pronoun", "healing_goal", "bonding_level"
}

PSYCHOLOGICAL_PROFILE_FIELDS = {
    "pronoun", "description", "hobbies", "education",
    "occupation", "dislikes", "color", "family"
}


async def update_player_field(player_id: str, field: str, value) -> bool:
    if field not in ALLOWED_PROFILE_FIELDS:
        raise ValueError(f"Field '{field}' is not an allowed profile field")

    sb = get_supabase()
    result = (
        await sb.table("players")
        .update({field: value, "updated_at": "now()"})
        .eq("player_id", player_id)
        .execute()
    )
    return bool(result and getattr(result, "data", None))


async def update_psychological_profile_field(player_id: str, field: str, value: str) -> bool:
    if field not in PSYCHOLOGICAL_PROFILE_FIELDS:
        raise ValueError(f"Field '{field}' is not a valid psychological profile field")

    sb = get_supabase()

    current = await get_player_psychological_profile(player_id)
    current[field] = value

    result = (
        await sb.table("players")
        .update({"psychological_profile": current})
        .eq("player_id", player_id)
        .execute()
    )
    return bool(result and getattr(result, "data", None))


async def update_implicit_facts(player_id: str, facts: dict) -> bool:
    sb = get_supabase()

    player = await get_player_by_id(player_id)
    current_facts = (player or {}).get("implicit_facts") or {}
    current_facts.update(facts)

    result = (
        await sb.table("players")
        .update({"implicit_facts": current_facts})
        .eq("player_id", player_id)
        .execute()
    )
    return bool(result and getattr(result, "data", None))
