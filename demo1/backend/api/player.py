# API: GET/PATCH /player/{id}/profile, GET /player/{id}/map-state
from fastapi import APIRouter, HTTPException
from core.models import PlayerProfile, ProfileUpdate, MapCommand
from db.player_repo import get_player_by_id, update_player_field

router = APIRouter()


@router.get("/{player_id}/profile", response_model=PlayerProfile)
async def get_player_profile(player_id: str):
    """Fetch full player profile by player_id."""
    user = await get_player_by_id(player_id)
    if not user:
        raise HTTPException(status_code=404, detail="Player not found")

    return PlayerProfile(
        player_id=str(user["player_id"]),
        username=user["username"],
        nickname=user.get("nickname"),
        age=user.get("age"),
        gender=user.get("Gender"),
        preferred_pronoun=user.get("preferred_pronoun"),
        healing_goal=user.get("healing_goal"),
        bonding_level=user.get("bonding_level"),
        psychological_profile=user.get("psychological_profile"),
        implicit_facts=user.get("implicit_facts"),
    )


@router.patch("/{player_id}/profile")
async def update_player_profile(player_id: str, update_data: ProfileUpdate):
    """Update a single player profile field."""
    user = await get_player_by_id(player_id)
    if not user:
        raise HTTPException(status_code=404, detail="Player not found")
    try:
        success = await update_player_field(player_id, update_data.field, update_data.value)
        return {"success": success}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{player_id}/map-state", response_model=MapCommand)
async def get_map_state(player_id: str):
    """Returns the default map state; Dev B's MapAgent will update this dynamically."""
    return MapCommand(map_theme="normal", music_track="normal", effects=[])
