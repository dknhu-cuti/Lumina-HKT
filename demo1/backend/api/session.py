# Placeholder — Dev C: POST /player/{id}/session-end
from fastapi import APIRouter, HTTPException
from core.models import SessionStartRequest
from db.session_repo import create_session, end_session
from db.memory_repo import write_therapy_session

router = APIRouter()

@router.post("/start")
async def start_session(request: SessionStartRequest):
    """
    Start a new therapy session.
    
    Returns: {"session_id": <UUID>}
    """
    try:
        session_id = await create_session(request.player_id)
        return {"session_id": session_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/player/{player_id}/session-end")
async def session_end_endpoint(player_id: str, body: dict):
    """
    End a therapy session and archive its data.
    
    Body should include:
    - session_id: UUID of session to end
    - session_summary (optional): Text summary of session
    - outcome_status (optional): Status like 'COMPLETED', 'TERMINATED'
    - is_successful (optional): Boolean indicating therapeutic success
    """
    session_id = body.get("session_id")
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id is required")
    
    try:
        # End the session in database
        await end_session(session_id, player_id)
        
        # Archive session summary if provided
        session_summary = body.get("session_summary")
        outcome_status = body.get("outcome_status", "COMPLETED")
        is_successful = body.get("is_successful")
        
        if session_summary or outcome_status:
            await write_therapy_session(
                player_id=player_id,
                session_id=session_id,
                method=body.get("method", "CASUAL_COMFORT"),
                outcome_status=outcome_status,
                session_summary=session_summary,
                is_successful=is_successful,
                duration_seconds=body.get("duration_seconds")
            )
        
        return {
            "status": "Session ended successfully",
            "session_id": session_id,
            "summary": "Session data archived. Daily memory summarization triggered by MemoryAgent."
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
