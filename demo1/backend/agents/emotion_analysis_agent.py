"""
agents/emotion_analysis_agent.py
Combines sentiment analysis and initial therapy/distortion analysis.
"""
import asyncio
import logging
from typing import Optional, List, Dict
from pydantic import BaseModel, Field

from openai import AsyncOpenAI

from core.models import PlayerMessage, TherapyDecision, EmotionAnalysis
from core.enums import TherapyMethod
from core.memory_service import memory_service
from core.config import settings

logger = logging.getLogger(__name__)

# 1. Định nghĩa Schema (Pydantic Model)
class EmotionAnalysisResult(BaseModel):
    plutchik_scores: Dict[str, float] = Field(
        description="8 key float: joy, trust, fear, surprise, sadness, disgust, anger, anticipation"
    )
    dominant_emotion: str
    intensity: float
    is_red_flag: bool
    cognitive_distortion: Optional[str] = None
    trigger_message: str
    context_topic: str
    implicit_facts: List[str] = Field(
        default_factory=list, 
        description="tự động bóc tách các sự kiện, sở thích, hoặc thông tin cá nhân user vô tình tiết lộ. Nếu không có thì để rỗng []"
    )


class EmotionAnalysisAgent:
    def __init__(self):
        self.client = AsyncOpenAI(
            api_key=settings.FPT_AI_API_KEY or "DUMMY_KEY",
            base_url=settings.FPT_AI_BASE_URL
        )

    # 2. Xử lý logic chính của Agent
    async def analyze(self, player_id: str, session_id: str, user_message: str) -> dict:
        prompt = f"""
Bạn là một chuyên gia tâm lý học. Hãy phân tích tin nhắn sau của người dùng:
"{user_message}"

Trả về JSON chính xác theo cấu trúc sau, KHÔNG thêm bất kỳ text nào khác:
{{
    "plutchik_scores": {{
        "joy": 0.0, "trust": 0.0, "fear": 0.0, "surprise": 0.0,
        "sadness": 0.0, "disgust": 0.0, "anger": 0.0, "anticipation": 0.0
    }},
    "dominant_emotion": "cảm xúc chính",
    "intensity": 0.0,
    "is_red_flag": false,
    "cognitive_distortion": null,
    "trigger_message": "{user_message}",
    "context_topic": "chủ đề",
    "implicit_facts": ["fact 1", "fact 2"]
}}
"""
        try:
            response = await self.client.chat.completions.create(
                model=settings.FAST_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                response_format={"type": "json_object"}
            )
            raw_content = response.choices[0].message.content
            # Validate schema
            result = EmotionAnalysisResult.model_validate_json(raw_content)
        except Exception as e:
            logger.error(f"Lỗi khi gọi LLM cho emotion analysis: {e}")
            # Fallback
            result = EmotionAnalysisResult(
                plutchik_scores={"joy": 0.0, "trust": 0.0, "fear": 0.0, "surprise": 0.0, "sadness": 0.0, "disgust": 0.0, "anger": 0.0, "anticipation": 0.0},
                dominant_emotion="neutral",
                intensity=0.0,
                is_red_flag=False,
                trigger_message=user_message,
                context_topic="casual",
                implicit_facts=[]
            )

        # Trích xuất dữ liệu để lưu memory theo yêu cầu
        dominant_emotion = result.dominant_emotion

        # Lưu short-term memory
        memory_content = f"User Message: {user_message} (Dominant Emotion: {dominant_emotion})"
        memory_service.add_short_term_memory(
            player_id=player_id,
            session_id=session_id,
            content=memory_content
        )

        # Lưu các implicit_facts vào persistent profile memory
        if result.implicit_facts:
            for fact in result.implicit_facts:
                memory_service.add_persistent_fact(
                    player_id=player_id,
                    fact_content=fact
                )

        # Cuối cùng, trả về đối tượng phân tích dưới dạng dictionary/json
        return result.model_dump()

    async def get_therapy_decision(self, emotion_dict: dict) -> TherapyDecision:
        """
        Dùng cho tương thích logic trị liệu. Note: đã điều chỉnh tham số nhận vào là dictionary.
        """
        await asyncio.sleep(0.1)
        
        cognitive_distortion = emotion_dict.get("cognitive_distortion")
        intensity = emotion_dict.get("intensity", 0.0)
        is_red_flag = emotion_dict.get("is_red_flag", False)

        if cognitive_distortion:
            return TherapyDecision(
                method=TherapyMethod.CBT,
                rationale=f"Phát hiện suy nghĩ méo mó: {cognitive_distortion}",
                evidence_refs=["llm_memory_ref"]
            )
        elif intensity >= 0.6 and not is_red_flag:
            return TherapyDecision(
                method=TherapyMethod.ACT,
                rationale="Cảm xúc tiêu cực mạnh nhưng không có nhận thức méo mó",
                evidence_refs=[]
            )
        else:
            return TherapyDecision(
                method=TherapyMethod.CASUAL_COMFORT,
                rationale="Cảm xúc bình thường hoặc khủng hoảng (xử lý riêng)",
                evidence_refs=[]
            )
