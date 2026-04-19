import pytest
from httpx import AsyncClient


# Test: signup → signin → session start
@pytest.mark.asyncio
async def test_signup_returns_user_id():
    # POST /auth/signup → assert response has user_id
    pass


@pytest.mark.asyncio
async def test_signin_existing_user():
    # POST /auth/signin with known credentials → success
    pass


@pytest.mark.asyncio
async def test_session_start():
    # POST /session/start → returns session_id
    pass
