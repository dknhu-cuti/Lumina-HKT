"""
agents/director_agent.py
Combines dialog generation (Echo), Map updating, and Referral logic.
"""
import asyncio
import json
import logging
import os
from typing import AsyncGenerator, Dict, Any

from openai import AsyncOpenAI
from core.models import AgentResponse, MapCommand, HotlineReferral, CenterInfo, EmotionAnalysis, TherapyDecision
from core.enums import MapTheme, MusicTrack
from core.memory_service import MemoryService, memory_service

logger = logging.getLogger(__name__)

class DirectorAgent:
    def __init__(self):
        # Thiết lập LLM client (dựa trên FPT AI endpoint theo mặc định hoặc OpenAI)
        api_key = os.getenv("FPT_AI_API_KEY", os.getenv("OPENAI_API_KEY", ""))
        base_url = os.getenv("FPT_AI_BASE_URL", "https://mkp-api.fptcloud.com/v1")
        self.model = os.getenv("FAST_MODEL", "Llama-3.3-70B-Instruct")
        
        self.client = AsyncOpenAI(api_key=api_key, base_url=base_url)
        self.memory = memory_service

    async def generate_therapy_response(
        self,
        player_id: str,
        session_id: str,
        emotion: EmotionAnalysis,
        user_message: str = ""
    ) -> Dict[str, Any]:
        """
        Hàm sinh câu trả lời trị liệu (JSON_2 chứa Dialogue và Map updates).
        """
        # 1. Lấy working context (ngữ cảnh chat gần đây + hồ sơ)
        try:
            working_context = self.memory.get_working_context(player_id, session_id, query=user_message)
        except Exception as e:
            logger.warning(f"[DirectorAgent] Lỗi khi lấy working context: {e}")
            working_context = "(Không có ngữ cảnh)"

        # 2. Xử lý Counter-Evidence nếu user bị suy nghĩ tiêu cực
        counter_evidence_block = ""
        if emotion.cognitive_distortion:
            try:
                # Gọi tìm kiếm bằng chứng để giúp người dùng tự tin lên
                evidence_list = self.memory.search_therapeutic_evidence(
                    player_id, 
                    query="thành công, tích cực, nỗ lực"
                )
                if evidence_list:
                    formatted_evidence = "\n".join(f"- {ev}" for ev in evidence_list)
                    counter_evidence_block = (
                        f"\n\n[BẰNG CHỨNG PHẢN BÁC - COUNTER-EVIDENCE CHO '{emotion.cognitive_distortion}']:\n"
                        f"{formatted_evidence}"
                    )
            except Exception as e:
                logger.warning(f"[DirectorAgent] Lỗi khi lấy evidence: {e}")

        # 3. Gộp toàn bộ vào System Prompt
        if user_message == "[SYSTEM_EVENT]: SESSION_START":
            system_prompt = f"""You are the Forest Guardian, an empathetic AI therapist in the Healing Forest.
Your goal is to provide comforting and therapeutic responses.

[WORKING CONTEXT]
{working_context}

Người dùng vừa mở ứng dụng. Dựa vào trí nhớ dài hạn, hãy chủ động chào hỏi, gọi tên họ, và hỏi thăm về những sự kiện họ đã kể lần trước để tạo sự gắn kết. Đừng hỏi chung chung.
"""
        elif user_message == "[SYSTEM_EVENT]: PLAYER_IDLE_60S":
            system_prompt = f"""You are the Forest Guardian, an empathetic AI therapist in the Healing Forest.
Your goal is to provide comforting and therapeutic responses.

[WORKING CONTEXT]
{working_context}

Người dùng đã im lặng 1 phút. Dựa vào bối cảnh cuộc trò chuyện vừa diễn ra (và cảm xúc hiện tại của họ), hãy sinh ra một lời hỏi thăm nhẹ nhàng, không tạo áp lực. Có thể gợi ý một hành động an ủi như cùng nghe nhạc, hít thở sâu, hoặc nói rằng bạn vẫn đang ở đây chờ họ sẵn sàng.
"""
        else:
            system_prompt = f"""You are the Forest Guardian, an empathetic AI therapist in the Healing Forest.
Your goal is to provide comforting and therapeutic responses.

[WORKING CONTEXT]
{working_context}
"""

        if counter_evidence_block:
            system_prompt += counter_evidence_block

        system_prompt += f"""

[EMOTION ANALYSIS]
Dominant Emotion: {emotion.dominant_emotion}
Intensity: {emotion.intensity:.2f}
Red Flag: {emotion.is_red_flag}
Cognitive Distortion: {emotion.cognitive_distortion or 'None'}

Please respond strictly in JSON format representing JSON_2 (Dialogue and Map updates):
{{
    "dialogue": {{
        "text": "Câu trả lời an ủi/trị liệu của bạn dành cho user...",
        "tone": "empathetic | calm | motivating | crisis",
        "intent": "validate_emotion | challenge_distortion | support"
    }},
    "map_updates": {{
        "map_theme": "rainy | bit_sunny | normal | dark",
        "music_track": "sad_general | joy | normal | motivated | sad_that_tinh",
        "effects": "j97"
    }}
}}
Return only valid JSON.
"""
        user_prompt = f"User message: {user_message}"

        # 4. Gọi LLM sinh câu trả lời
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.7
            )
            
            result_text = response.choices[0].message.content
            json_2 = json.loads(result_text)
            return json_2
            
        except Exception as e:
            logger.error(f"[DirectorAgent] Lỗi khi gọi LLM: {e}")
            # Fallback an toàn
            return {
                "dialogue": {
                    "text": "Mình ở đây, bạn cứ chia sẻ nếu muốn nhé...",
                    "tone": "empathetic",
                    "intent": "chat"
                },
                "map_updates": {
                    "map_theme": "normal",
                    "music_track": "normal",
                    "effects": []
                }
            }



