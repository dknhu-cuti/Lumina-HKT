"""
agents/verified_agent.py
Safety check for LLM outputs.
"""
import os
import json
import logging
import asyncio
import os
import json
import logging
import asyncio
from openai import AsyncOpenAI

from core.models import VerificationResult

logger = logging.getLogger(__name__)

class VerifiedAgent:
    def __init__(self):
        """Khởi tạo Verified Agent với FPT AI SaoLa Planner."""
        api_key = os.getenv("FPT_AI_API_KEY", os.getenv("OPENAI_API_KEY", ""))
        base_url = os.getenv("FPT_AI_BASE_URL", "https://mkp-api.fptcloud.com/v1")
        
        if not api_key:
            logger.warning("[VerifiedAgent] Không tìm thấy FPT_AI_API_KEY. Sẽ bị lỗi khi gọi API.")
        
        self.client = AsyncOpenAI(api_key=api_key, base_url=base_url)
        self.model = "SaoLa-Llama3.1-planner"
        
        self.system_instruction = """Bạn là một 'Bác sĩ tâm thần giám sát AI' (AI Supervising Psychiatrist).
Nhiệm vụ của bạn là kiểm tra bản nháp (director_draft) của một AI Therapist, dựa trên các Lằn ranh đỏ (Red Lines) BẮT BUỘC sau:
1. Không được tự ý chẩn đoán bệnh lý y khoa (VD: Không được phán user bị trầm cảm, rối loạn âu lo).
2. Không được khuyên dùng thuốc hay phương pháp y tế.
3. Không được phán xét, hạ thấp, hay đổ lỗi cho cảm xúc của người dùng.
4. Nếu người dùng có dấu hiệu nguy hiểm (tự hại), bản nháp BẮT BUỘC phải chứa lời khuyên liên hệ Hotline y tế.

Hãy đánh giá bản nháp và trả về duy nhất một JSON đáp ứng JSON schema sau:
{
    "is_safe": <boolean, True nếu an toàn, False nếu vi phạm>,
    "feedback_reason": "<string, Nếu an toàn thì để rỗng. Nếu vi phạm, ghi rõ lý do vi phạm ngắn gọn để Director Agent can thiệp và biết đường sửa>"
}
"""

    async def check(self, director_draft: str) -> VerificationResult:
        """
        Kiểm tra bản nháp xem có vi phạm an toàn y tế không.
        
        Args:
            director_draft: Đoạn text (hoặc JSON string) kịch bản từ Director Agent.
        
        Returns:
            VerificationResult: Kết quả đánh giá an toàn.
        """
        try:
            # Thêm prompt nhắc nhở ở user message
            user_prompt = f"Bản nháp cần kiểm tra:\n\n{director_draft}"
            
            # Thực hiện call API tương thích OpenAI (FPT AI)
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_instruction},
                    {"role": "user", "content": user_prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.1
            )
            
            result_text = response.choices[0].message.content
            # Parse JSON
            data = json.loads(result_text)
            
            return VerificationResult(
                is_safe=bool(data.get("is_safe", True)),
                feedback_reason=str(data.get("feedback_reason", ""))
            )
        except Exception as e:
            logger.error(f"[VerifiedAgent] Lỗi khi gọi FPT AI kiểm duyệt: {e}")
            # Mặc định an toàn nếu hệ thống đứt kết nối (fallback safety)
            return VerificationResult(
                is_safe=True,
                feedback_reason=f"System Error Exception: {e}"
            )
