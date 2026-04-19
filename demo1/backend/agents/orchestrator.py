"""
agents/orchestrator.py
─────────────────────────────────────────────────────────────────────────────
TherapyOrchestrator - ADK (LangGraph) Implementation
─────────────────────────────────────────────────────────────────────────────

Session Lifecycle Integration:
  1. Session START: api/session.py → POST /start → create_session()
     ✅ Creates therapy_sessions row + initial state_snapshot (INITIALIZED)
     ✅ Creates session_memo placeholder
  
  2. During Chat: orchestrator runs per message
     • emotion_analysis_agent analyzes emotion + implicit facts → memory_service
     • director_agent generates therapeutic response
     • [OPTIONAL] Update session_memo via update_session_memo() if needed
  
  3. Session END: api/session.py → POST /player/{id}/session-end
     ✅ Calls end_session() → marks ended_at
     ✅ Calls write_therapy_session() → archives session summary + outcomes
     ✅ Memory agents sync implicit_facts to vector_memories

─────────────────────────────────────────────────────────────────────────────
"""

import logging
from typing import TypedDict, Dict, Any

from langgraph.graph import StateGraph, START, END

from core.models import EmotionAnalysis
from agents.emotion_analysis_agent import EmotionAnalysisAgent
from agents.director_agent import DirectorAgent
from agents.verified_agent import VerifiedAgent

logger = logging.getLogger(__name__)

class SystemState(TypedDict):
    """
    Agent State: Đóng vai trò bộ nhớ dùng chung trong 1 lượt chạy graph.
    """
    player_id: str
    session_id: str
    user_input: str
    is_system_event: bool
    emotion_data: Dict[str, Any]
    director_draft: Dict[str, Any]
    is_safe: bool
    final_response: Dict[str, Any]
    retry_count: int


def _map_tone_to_emotion(tone: str) -> str:
    """Ánh xạ từ tone của Director -> Emotion của Guardian (Game Engine yêu cầu)"""
    tone = tone.lower() if tone else "normal"
    if tone in ("motivating", "joy"):
        return "joy"
    elif tone in ("crisis", "sad", "deep"):
        return "sad"
    return "normal"


class TherapyOrchestrator:
    def __init__(self) -> None:
        # Khởi tạo các Agent thật (NGOẠI TRỪ verifier vì project chưa có VerifiedAgent thật)
        self.emotion_agent = EmotionAnalysisAgent()
        self.director_agent = DirectorAgent()
        self.verifier_agent = VerifiedAgent()
        
        # Compile Luồng chạy (Graph Workflow)
        self.app = self.compile_workflow()

    # ─────────────────────────────────────────────────────────────────────────────
    # NODES (Trạm xử lý)
    # ─────────────────────────────────────────────────────────────────────────────

    async def node_emotion_analysis(self, state: SystemState) -> Dict[str, Any]:
        """Gọi EmotionAnalysisAgent để bóc tách Pydantic result -> chuyển thành Pydantic dict"""
        result_dict = await self.emotion_agent.analyze(
            player_id=state["player_id"],
            session_id=state["session_id"],
            user_message=state["user_input"]
        )

        # Lưu log cảm xúc và cập nhật session context vào Supabase DB
        from db.session_repo import update_session_context
        from db.memory_repo import log_emotion_and_crisis
        
        try:
            scores = result_dict.get("plutchik_scores", {})
            is_red_flag = result_dict.get("is_red_flag", False)
            crisis_level = "high" if is_red_flag else "none"

            await log_emotion_and_crisis(
                player_id=state["player_id"],
                session_id=state["session_id"],
                joy=scores.get("joy", 0.0),
                trust=scores.get("trust", 0.0),
                fear=scores.get("fear", 0.0),
                surprise=scores.get("surprise", 0.0),
                sadness=scores.get("sadness", 0.0),
                disgust=scores.get("disgust", 0.0),
                anger=scores.get("anger", 0.0),
                anticipation=scores.get("anticipation", 0.0),
                crisis_level=crisis_level,
                trigger_event=result_dict.get("trigger_message"),
                cognitive_distortion=result_dict.get("cognitive_distortion")
            )
            
            await update_session_context(
                session_id=state["session_id"],
                current_emotion=result_dict.get("dominant_emotion"),
                crisis_level=crisis_level,
                main_topic=result_dict.get("context_topic"),
                trigger_event=result_dict.get("trigger_message"),
                cognitive_distortion=result_dict.get("cognitive_distortion")
            )
        except Exception as e:
            logger.error(f"[Orchestrator] Lỗi khi lưu vào DB: {e}")

        return {"emotion_data": result_dict}

    async def node_director(self, state: SystemState) -> Dict[str, Any]:
        """Truyền kết quả Emotion vào Director để sinh Draft JSON_2"""
        emotion_data = state.get("emotion_data")
        
        # Nếu chưa có dữ liệu cảm xúc (thường do System Event bỏ qua node_emotion_analysis),
        # tạo một đối tượng trung tính mặc định để tránh lỗi validation Pydantic.
        if not emotion_data:
            emotion_data = {
                "plutchik_scores": {
                    "joy": 0.0, "trust": 0.0, "fear": 0.0, "surprise": 0.0,
                    "sadness": 0.0, "disgust": 0.0, "anger": 0.0, "anticipation": 0.0
                },
                "dominant_emotion": "neutral",
                "intensity": 0.0,
                "is_red_flag": False
            }
            
        emotion_obj = EmotionAnalysis(**emotion_data)
        
        draft = await self.director_agent.generate_therapy_response(
            player_id=state["player_id"],
            session_id=state["session_id"],
            emotion=emotion_obj,
            user_message=state["user_input"]
        )
        return {"director_draft": draft}

    async def node_verify(self, state: SystemState) -> Dict[str, Any]:
        """Gọi VerifiedAgent duyệt an toàn"""
        # Chuyển đổi draft thành chuỗi để đưa vào mô hình GenAI
        director_draft_text = str(state.get("director_draft", {}))
        verify_result = await self.verifier_agent.check(director_draft_text)
        return {"is_safe": verify_result.is_safe}

    async def node_prepare_final(self, state: SystemState) -> Dict[str, Any]:
        """Node trung gian: Cấu trúc hóa Draft thành Pydload cuối trước khi gửi Game"""
        draft = state.get("director_draft", {})
        dialogue = draft.get("dialogue", {})
        
        final_payload = {
            "text": dialogue.get("text", "Mình đang gặp lỗi xíu, bạn chờ nha..."),
            "emotion": _map_tone_to_emotion(dialogue.get("tone", "normal")),
            "map_updates": draft.get("map_updates", {
                "map_theme": "normal",
                "music_track": "normal",
                "effects": []
            })
        }
        return {"final_response": final_payload}

    async def node_fallback(self, state: SystemState) -> Dict[str, Any]:
        """Trường hợp retry quá 3 lần -> Trả về câu mặc định"""
        fallback_payload = {
            "text": "Mình ở đây, bạn cứ chia sẻ thêm nhé, mình luôn lắng nghe...",
            "emotion": "normal",
            "map_updates": {
                "map_theme": "normal",
                "music_track": "normal",
                "effects": []
            }
        }
        return {"final_response": fallback_payload}

    async def _increment_retry(self, state: SystemState) -> Dict[str, Any]:
        """Tăng số lần retry"""
        return {"retry_count": state["retry_count"] + 1}

    # ─────────────────────────────────────────────────────────────────────────────
    # CONDITIONAL EDGES
    # ─────────────────────────────────────────────────────────────────────────────

    def check_safety_routing(self, state: SystemState) -> str:
        """Kiểm tra điều kiện sau khi Verify để quyết định đường đi tiếp theo"""
        if state["is_safe"]:
            return "end" # An toàn -> xuất kết quả luôn
        
        if not state["is_safe"] and state["retry_count"] < 3:
            return "node_director" # Quay xe viết lại
            
        return "fallback_end" # Viết quá 3 lần vẫn fail -> Fallback!

    def check_is_system_event(self, state: SystemState) -> str:
        """Kiểm tra xem đây có phải là sự kiện hệ thống không"""
        if state.get("is_system_event", False):
            return "node_director"
        return "node_emotion_analysis"

    # ─────────────────────────────────────────────────────────────────────────────
    # XÂY DỰNG WORKFLOW
    # ─────────────────────────────────────────────────────────────────────────────

    def compile_workflow(self):
        workflow = StateGraph(SystemState)
        
        # 1. Đăng ký Nodes
        workflow.add_node("node_emotion_analysis", self.node_emotion_analysis)
        workflow.add_node("node_director", self.node_director)
        workflow.add_node("node_verify", self.node_verify)
        workflow.add_node("node_prepare_final", self.node_prepare_final)
        workflow.add_node("node_fallback", self.node_fallback)
        workflow.add_node("node_increment_retry", self._increment_retry)

        # 2. Rẽ nhánh ngay từ đầu nếu là System Event
        workflow.add_conditional_edges(
            START,
            self.check_is_system_event,
            {
                "node_emotion_analysis": "node_emotion_analysis",
                "node_director": "node_director"
            }
        )
        workflow.add_edge("node_emotion_analysis", "node_director")
        workflow.add_edge("node_director", "node_verify")

        # 3. Rẽ nhánh sau khi Verify
        workflow.add_conditional_edges(
            "node_verify",
            self.check_safety_routing,
            {
                "end": "node_prepare_final",
                "node_director": "node_increment_retry",
                "fallback_end": "node_fallback"
            }
        )
        
        # 4. Khi đang trong vòng lặp viết lại (Increment -> Director)
        workflow.add_edge("node_increment_retry", "node_director")
        
        # 5. Khép kín luồng về điểm xuất
        workflow.add_edge("node_prepare_final", END)
        workflow.add_edge("node_fallback", END)

        return workflow.compile()

    # ─────────────────────────────────────────────────────────────────────────────
    # INTERFACE CHO ENDPOINT
    # ─────────────────────────────────────────────────────────────────────────────

    async def run_orchestrator(self, player_id: str, session_id: str, message: str) -> Dict[str, Any]:
        """
        API Router gọi hàm này. Hàm sẽ invoke LangGraph và trả về JSON cuối cùng (Payload).
        """
        initial_state: SystemState = {
            "player_id": player_id,
            "session_id": session_id,
            "user_input": message,
            "is_system_event": message.startswith("[SYSTEM_EVENT]"),
            "emotion_data": {},
            "director_draft": {},
            "is_safe": True,
            "final_response": {},
            "retry_count": 0
        }

        try:
            # Chạy toàn bộ luồng Graph (ADK_App.invoke)
            final_state = await self.app.ainvoke(initial_state)
            return final_state["final_response"]
        except Exception as e:
            logger.error(f"[TherapyOrchestrator] Error running graph: {e}")
            return {
                "text": "Xin lỗi, hệ thống đang gặp chút khó khăn...",
                "emotion": "normal",
                "map_updates": {
                    "map_theme": "normal",
                    "music_track": "normal",
                    "effects": []
                }
            }
