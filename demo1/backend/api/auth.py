# API: POST /auth/signup, POST /auth/signin
from fastapi import APIRouter, HTTPException, status
from core.models import SignUpRequest, SignInRequest, PlayerProfile
from core.security import get_password_hash, verify_password
from db.player_repo import create_player, get_player_by_username

router = APIRouter()


@router.post("/signup")
async def signup(request: SignUpRequest):
    """Register a new player account."""
    try:
        # Check if user exists
        existing = await get_player_by_username(request.username)
        if existing:
            raise HTTPException(status_code=400, detail="Username already registered")

        hashed_pwd = get_password_hash(request.password)
        player_id = await create_player(
            username=request.username, 
            password_hash=hashed_pwd, 
            age=request.age, 
            gender=request.gender
        )
        return {"player_id": player_id}
    except HTTPException as he:
        raise he
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/signin", response_model=PlayerProfile)
async def signin(request: SignInRequest):
    """Sign in and return player profile."""
    user = await get_player_by_username(request.username)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if not verify_password(request.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")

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
