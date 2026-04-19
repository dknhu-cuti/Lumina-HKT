import asyncio
import uuid
import pytest

from core.models import PlayerMessage, StateTransition, AgentResponse
from core.enums import InputMode, FSMState
from agents.orchestrator import Orchestrator

@pytest.mark.asyncio
async def test_orchestrator_onboarding():
    """Test registration to casual chat flow."""
    orchestrator = Orchestrator()
    session_id = uuid.uuid4()
    player_id = uuid.uuid4()
    
    message = PlayerMessage(text="Xin chào", input_mode=InputMode.TEXT)
    stream = orchestrator.process_message(session_id, player_id, message)
    async for chunk in stream:
        pass
            
    state = await orchestrator.get_state(session_id)
    assert state == FSMState.CASUAL_CHAT

@pytest.mark.asyncio
async def test_orchestrator_comfort_deep_transition():
    """Test if sadness causes a transition to COMFORT_DEEP."""
    orchestrator = Orchestrator()
    session_id = uuid.uuid4()
    player_id = uuid.uuid4()
    
    orchestrator.session_states[session_id] = FSMState.CASUAL_CHAT
    
    # 'buồn' -> intensity 0.7 -> COMFORT_DEEP
    message = PlayerMessage(text="Tui thấy buồn quá", input_mode=InputMode.TEXT)
    stream = orchestrator.process_message(session_id, player_id, message)
    async for chunk in stream:
        pass
        
    state = await orchestrator.get_state(session_id)
    assert state == FSMState.COMFORT_DEEP

@pytest.mark.asyncio
async def test_orchestrator_crisis_transition():
    """Test if a red flag causes a transition to CRISIS."""
    orchestrator = Orchestrator()
    session_id = uuid.uuid4()
    player_id = uuid.uuid4()
    
    orchestrator.session_states[session_id] = FSMState.CASUAL_CHAT
    
    # 'tự tử' -> is_red_flag = True -> CRISIS
    message = PlayerMessage(text="Tôi muốn tự tử", input_mode=InputMode.TEXT)
    stream = orchestrator.process_message(session_id, player_id, message)
    async for chunk in stream:
        pass
            
    state = await orchestrator.get_state(session_id)
    assert state == FSMState.CRISIS
