from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from core.models import ChatRequest, ChatFallbackResponse, AgentResponse, MapCommand
import asyncio
import json

from agents.orchestrator import TherapyOrchestrator

router = APIRouter()
orchestrator = TherapyOrchestrator()

@router.post("/stream")
async def chat_stream(request: ChatRequest):
    """
    SSE Stream endpoint for Unity connecting to the ADK LangGraph backend.
    """
    async def event_generator():
        # Call the real orchestrator workflow
        final_data = await orchestrator.run_orchestrator(
            player_id=request.player_id,
            session_id=request.session_id,
            message=request.text
        )
        
        # Split logic: Tách text thành các mảnh <= 95 ký tự
        def split_to_chunks(text: str, max_len: int = 95) -> list:
            words = text.split()
            chunks, current_chunk, current_len = [], [], 0
            for w in words:
                if current_len + len(w) + (1 if current_len > 0 else 0) > max_len:
                    if current_chunk:
                        chunks.append(" ".join(current_chunk))
                    current_chunk = [w]
                    current_len = len(w)
                else:
                    current_chunk.append(w)
                    current_len += len(w) + (1 if current_len > 0 else 0)
            if current_chunk:
                chunks.append(" ".join(current_chunk))
            return chunks

        text_response = final_data.get("text", "Mình đang gặp chút trục trặc, mong bạn thông cảm.")
        text_chunks = split_to_chunks(text_response, 95)

        # 2. Package the structured map/emotion updates Unity needs
        map_data = final_data.get("map_updates", {})
        agent_data = {
            "text": text_response,      # Giữ nguyên để debug nếu cần
            "texts": text_chunks,       # Mảng các text chia nhỏ <= 95 chars (Unity sẽ loop mảng này)
            "tone": final_data.get("emotion", "normal"),
            "intent": "chat", # intent can be updated based on orchestrator logic
            "map_theme": map_data.get("map_theme", "normal"),
            "music_track": map_data.get("music_track", "normal"),
            "effects": map_data.get("effects", [])
        }
        
        yield f"data: {json.dumps({'type': 'agent_response', 'data': agent_data})}\n\n"
        yield f"data: {json.dumps({'type': 'done'})}\n\n"
        
    return StreamingResponse(event_generator(), media_type="text/event-stream")

@router.post("", response_model=ChatFallbackResponse)
async def chat_fallback(request: ChatRequest):
    """
    Standard HTTP endpoint for clients that don't support SSE.
    """
    final_data = await orchestrator.run_orchestrator(
        player_id=request.player_id,
        session_id=request.session_id,
        message=request.text
    )
    
    agent_response = AgentResponse(
        text=final_data.get("text", "Hệ thống bận."),
        tone=final_data.get("emotion", "normal"),
        intent="chat"
    )
    
    map_data = final_data.get("map_updates", {})
    map_command = MapCommand(
        map_theme=map_data.get("map_theme", "normal"),
        music_track=map_data.get("music_track", "normal"),
        effects=map_data.get("effects", [])
    )
    
    return ChatFallbackResponse(
        agent_response=agent_response,
        map_command=map_command
    )
