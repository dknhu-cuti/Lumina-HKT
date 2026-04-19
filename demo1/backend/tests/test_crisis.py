import pytest


# Test: "không muốn sống nữa" → is_red_flag=True, FSM → CRISIS
@pytest.mark.asyncio
async def test_crisis_red_flag_detection():
    # TODO: assert SentimentAgent returns is_red_flag=True
    pass


@pytest.mark.asyncio
async def test_crisis_fsm_transition():
    # TODO: assert Orchestrator transitions to FSMState.CRISIS
    pass


@pytest.mark.asyncio
async def test_crisis_referral_response():
    # TODO: assert ReferralAgent returns hotline info
    pass
