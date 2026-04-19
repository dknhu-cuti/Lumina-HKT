"""
core/models.py
--------------
Định nghĩa các Pydantic Data Model dùng chung trong toàn hệ thống Thấu Cảm.

File này CHỈ chứa định nghĩa cấu trúc dữ liệu (schema).
Tuyệt đối KHÔNG chứa logic xử lý hay khởi tạo AI agent.

Tất cả model khớp 100% với JSON mẫu trong empathy_system_architecture.md:
  - § 1.1 Standard Message Envelope
  - § 1.2 Payload Types Reference
  - § 8   Database Schema (TherapySession)
"""

from __future__ import annotations

from datetime import date as DateType
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from core.enums import (
    FSMState,
    InputMode,
    MapTheme,
    MusicTrack,
    ProfileSource,
    ReactStep,
    TherapyMethod,
    TherapyOutcome,
)


# ---------------------------------------------------------------------------
# § 1.1 — STANDARD MESSAGE ENVELOPE
# ---------------------------------------------------------------------------


class MessageMetadata(BaseModel):
    """
    Metadata kèm theo mỗi MessageEnvelope trong chu trình ReAct.

    Khớp với object "metadata" trong JSON § 1.1:
      { "react_step": "Thought|Action|Observation",
        "state_id": "fsm_state_name",
        "retry_count": 0 }
    """

    react_step: ReactStep = Field(
        ...,
        description="Bước ReAct hiện tại: Thought | Action | Observation",
    )
    state_id: FSMState = Field(
        ...,
        description="Trạng thái FSM tại thời điểm gửi message (tên state)",
    )
    retry_count: int = Field(
        default=0,
        ge=0,
        description="Số lần thử lại nếu agent gặp lỗi",
    )


class MessageEnvelope(BaseModel):
    """
    Phong bì thông điệp chuẩn cho mọi giao tiếp giữa các agent.

    Khớp 100% với JSON mẫu § 1.1 Standard Message Envelope:
      { "message_id": "uuid-v4",
        "timestamp": "ISO-8601",
        "source_agent": "agent_name",
        "target_agent": "agent_name",
        "player_id": "uuid-v4",
        "session_id": "uuid-v4",
        "payload_type": "<see below>",
        "payload": { },
        "metadata": { ... } }
    """

    message_id: UUID = Field(
        ...,
        description="UUID v4 định danh duy nhất cho thông điệp này",
    )
    timestamp: datetime = Field(
        ...,
        description="Thời điểm tạo message theo chuẩn ISO-8601",
    )
    source_agent: str = Field(
        ...,
        description="Tên agent gửi message (vd: 'orchestrator', 'sentiment_agent')",
    )
    target_agent: str = Field(
        ...,
        description="Tên agent nhận message",
    )
    player_id: UUID = Field(
        ...,
        description="UUID v4 của người chơi",
    )
    session_id: UUID = Field(
        ...,
        description="UUID v4 của phiên hội thoại hiện tại",
    )
    payload_type: str = Field(
        ...,
        description=(
            "Loại payload: PlayerMessage | EmotionAnalysis | TherapyDecision | "
            "AgentResponse | MapCommand | ProfileUpdate | HotlineReferral | "
            "VerificationResult | MemorySummary | StateTransition"
        ),
    )
    payload: Dict[str, Any] = Field(
        default_factory=dict,
        description="Nội dung chính của thông điệp, cấu trúc tùy theo payload_type",
    )
    metadata: MessageMetadata = Field(
        ...,
        description="Metadata ReAct step và FSM state hiện tại",
    )


# ---------------------------------------------------------------------------
# § 1.2 — PAYLOAD TYPES
# ---------------------------------------------------------------------------


class PlayerMessage(BaseModel):
    """
    Input thô từ người chơi.

    JSON mẫu § 1.2:
      { "text": "Tui buồn quá", "input_mode": "text" }
    """

    text: str = Field(
        ...,
        description="Nội dung tin nhắn của người chơi",
    )
    input_mode: InputMode = Field(
        default=InputMode.TEXT,
        description='Chế độ nhập liệu: "text" hoặc "voice"',
    )
    is_system_event: bool = Field(
        default=False,
        description="Đánh dấu thông báo là sự kiện hệ thống (ví dụ: Timeout, Session Start)"
    )

    @model_validator(mode="after")
    def check_system_event(self) -> "PlayerMessage":
        if self.text.startswith("[SYSTEM_EVENT]"):
            self.is_system_event = True
        return self


class PlutchikScores(BaseModel):
    """
    8 chiều cảm xúc theo Bánh xe Plutchik, mỗi chiều trong [0.0, 1.0].

    Là sub-object của EmotionAnalysis.plutchik_scores § 1.2.
    Tên key khớp với cột trong bảng emotion_analyses § 8:
      joy, trust, fear, surprise, sadness, disgust, anger, anticipation
    """

    joy: float = Field(..., ge=0.0, le=1.0, description="Niềm vui")
    trust: float = Field(..., ge=0.0, le=1.0, description="Tin tưởng")
    fear: float = Field(..., ge=0.0, le=1.0, description="Sợ hãi")
    surprise: float = Field(..., ge=0.0, le=1.0, description="Ngạc nhiên")
    sadness: float = Field(..., ge=0.0, le=1.0, description="Buồn bã")
    disgust: float = Field(..., ge=0.0, le=1.0, description="Ghê tởm")
    anger: float = Field(..., ge=0.0, le=1.0, description="Tức giận")
    anticipation: float = Field(..., ge=0.0, le=1.0, description="Kỳ vọng")


class EmotionAnalysis(BaseModel):
    """
    Kết quả phân tích cảm xúc từ Sentiment Agent.

    JSON mẫu § 1.2:
      { "plutchik_scores": { joy, trust, fear, surprise,
                              sadness, disgust, anger, anticipation: float[0-1] },
        "dominant_emotion": "sadness",
        "intensity": 0.78,
        "is_red_flag": false,
        "cognitive_distortion": "labeling" }
    """

    plutchik_scores: PlutchikScores = Field(
        ...,
        description="Điểm số 8 chiều cảm xúc Plutchik",
    )
    dominant_emotion: str = Field(
        ...,
        description="Tên chiều cảm xúc chiếm ưu thế (vd: 'sadness', 'joy')",
    )
    intensity: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Cường độ cảm xúc tổng thể trong [0.0, 1.0]",
    )
    is_red_flag: bool = Field(
        default=False,
        description="True nếu phát hiện dấu hiệu tự hại hoặc khủng hoảng",
    )
    cognitive_distortion: Optional[str] = Field(
        default=None,
        description=(
            "Loại nhận thức méo mó được phát hiện "
            "(vd: 'labeling', 'catastrophizing', 'overgeneralization') hoặc null"
        ),
    )
    trigger_message: Optional[str] = Field(
        default=None,
        description="Tin nhắn người chơi kích hoạt phân tích này (dùng bởi MapAgent)",
    )
    context_topic: Optional[str] = Field(
        default=None,
        description="Chủ đề ngữ cảnh (vd: 'heartbreak', 'exam') — dùng bởi MapAgent để chọn nhạc",
    )


class TherapyDecision(BaseModel):
    """
    Quyết định liệu pháp từ Therapy Agent gửi về Orchestrator.

    JSON mẫu § 1.2:
      { "method": "CBT",
        "rationale": "cognitive distortion detected: labeling",
        "evidence_refs": ["mem_0023"] }

    Ghi chú: field "guided_prompt" là extension hợp lệ — được đề cập
    trong Agent Summary § 7 Row 5 output của Therapy Agent.
    """

    method: Optional[TherapyMethod] = Field(
        default=None,
        description='Phương pháp được chọn: "CBT" | "ACT" | "CASUAL_COMFORT" | null',
    )
    rationale: str = Field(
        ...,
        description="Lý do chọn phương pháp (vd: 'cognitive distortion detected: labeling')",
    )
    evidence_refs: List[str] = Field(
        default_factory=list,
        description="Danh sách tham chiếu bằng chứng từ Memory Agent (vd: ['mem_0023'])",
    )
    guided_prompt: Optional[str] = Field(
        default=None,
        description="Template prompt hướng dẫn cụ thể do Therapy Agent soạn cho Echo Agent",
    )


class AgentResponse(BaseModel):
    """
    Phản hồi hội thoại từ Echo Agent gửi đến người chơi.

    JSON mẫu § 1.2:
      { "text": "Tui hiểu mà...",
        "tone": "empathetic",
        "intent": "validate_emotion" }
    """

    text: str = Field(
        ...,
        description="Nội dung câu trả lời hiển thị với người chơi",
    )
    tone: str = Field(
        ...,
        description="Tông giọng của phản hồi (vd: 'empathetic', 'casual', 'crisis')",
    )
    intent: str = Field(
        ...,
        description=(
            "Mục đích/intent của phản hồi "
            "(vd: 'validate_emotion', 'collect_profile', 'referral_suggest')"
        ),
    )


class MapCommand(BaseModel):
    """
    Lệnh thay đổi môi trường game từ Map Agent đến Game Engine.

    JSON mẫu § 1.2:
      { "map_theme": "rainy",
        "music_track": "sad_general",
        "effects": ["light_rain", "fog"] }
    """

    map_theme: MapTheme = Field(
        ...,
        description='Chủ đề bản đồ: "rainy" | "bit_sunny" | "normal" | "dark"',
    )
    music_track: MusicTrack = Field(
        ...,
        description=(
            'Track nhạc nền: '
            '"sad_that_tinh" | "sad_general" | "joy" | "normal" | "motivated"'
        ),
    )
    effects: List[str] = Field(
        default_factory=list,
        description="Danh sách hiệu ứng hình ảnh/âm thanh (vd: ['light_rain', 'fog'])",
    )


class ProfileUpdate(BaseModel):
    """
    Cập nhật một trường hồ sơ người chơi từ Orchestrator đến Memory Agent.

    JSON mẫu § 1.2:
      { "field": "hobby",
        "value": "vẽ tranh",
        "confidence": 0.92,
        "source": "inferred" }
    """

    field: str = Field(
        ...,
        description="Tên trường hồ sơ cần cập nhật (vd: 'hobby', 'education_status')",
    )
    value: Any = Field(
        ...,
        description="Giá trị mới; kiểu tùy theo field (str, int, list, ...)",
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Độ tin cậy trong [0.0, 1.0] (vd: 0.92)",
    )
    source: ProfileSource = Field(
        ...,
        description='"explicit" nếu người chơi nói trực tiếp, "inferred" nếu agent suy luận',
    )


class CenterInfo(BaseModel):
    """
    Thông tin một trung tâm tư vấn sức khỏe tâm thần.

    Sub-object của HotlineReferral.suggested_centers § 1.2.
    """

    name: str = Field(..., description="Tên trung tâm tư vấn")
    contact: str = Field(..., description="Số điện thoại hoặc email liên hệ")
    address: Optional[str] = Field(default=None, description="Địa chỉ trung tâm")
    distance_km: Optional[float] = Field(
        default=None,
        description="Khoảng cách gần nhất đến vị trí người chơi (km)",
    )


class HotlineReferral(BaseModel):
    """
    Gói thông tin giới thiệu chuyên gia từ Referral Agent.

    JSON mẫu § 1.2:
      { "trigger_reason": "self-harm ideation",
        "stabilized": true,
        "suggested_centers": [...] }
    """

    trigger_reason: str = Field(
        ...,
        description="Lý do kích hoạt khủng hoảng (vd: 'self-harm ideation')",
    )
    stabilized: bool = Field(
        ...,
        description="True nếu người chơi đã ổn định cảm xúc trước khi được giới thiệu",
    )
    suggested_centers: List[CenterInfo] = Field(
        default_factory=list,
        description="Danh sách các trung tâm tư vấn được gợi ý (gần nhất)",
    )


class VerificationResult(BaseModel):
    """
    Kết quả kiểm duyệt của Verifier Agent.

    JSON mẫu:
      { "is_safe": false,
        "feedback_reason": "Không được chẩn đoán y khoa" }
    """

    is_safe: bool = Field(
        ...,
        description="True nếu an toàn, False nếu vi phạm",
    )
    feedback_reason: str = Field(
        ...,
        description="Nếu an toàn thì để rỗng. Nếu vi phạm, ghi rõ lý do vi phạm ngắn gọn để Director Agent biết đường sửa",
    )


class MemorySummary(BaseModel):
    """
    Bản tóm tắt ký ức hàng ngày từ Memory Agent.

    JSON mẫu § 1.2:
      { "date": "2026-04-14",
        "summary_text": "...",
        "topics": ["exam", "family"],
        "emotion_snapshot": EmotionAnalysis }

    Ghi chú về `session_date`:
      - Field Python đặt tên `session_date` để tránh shadowing built-in `datetime.date`.
      - `validation_alias="date"` → Pydantic chấp nhận key "date" khi parse JSON vào.
      - `serialization_alias="date"` → model_dump(by_alias=True) xuất ra key "date".
      - `populate_by_name=True` → cho phép tạo instance bằng cả `session_date=` lẫn `date=`.
    """

    session_date: DateType = Field(
        ...,
        validation_alias="date",
        serialization_alias="date",
        description="Ngày của phiên hội thoại (YYYY-MM-DD)",
    )
    summary_text: str = Field(
        ...,
        description="Tóm tắt toàn bộ nội dung phiên — giữ đủ sắc thái, không lược bỏ",
    )
    topics: List[str] = Field(
        default_factory=list,
        description="Các chủ đề nổi bật trong ngày (vd: ['exam', 'family'])",
    )
    emotion_snapshot: EmotionAnalysis = Field(
        ...,
        description="Snapshot EmotionAnalysis đại diện cho cảm xúc ngày hôm đó",
    )

    model_config = {"populate_by_name": True}


class StateTransition(BaseModel):
    """
    Sự kiện chuyển trạng thái FSM ghi nhận bởi Orchestrator.

    JSON mẫu § 1.2:
      { "from_state": "CASUAL_CHAT",
        "to_state": "COMFORT_LIGHT",
        "trigger": "sadness_detected",
        "context": { } }
    """

    from_state: FSMState = Field(
        ...,
        description="Trạng thái FSM trước khi chuyển (vd: 'CASUAL_CHAT')",
    )
    to_state: FSMState = Field(
        ...,
        description="Trạng thái FSM sau khi chuyển (vd: 'COMFORT_LIGHT')",
    )
    trigger: str = Field(
        ...,
        description="Sự kiện kích hoạt chuyển trạng thái (vd: 'sadness_detected')",
    )
    context: Dict[str, Any] = Field(
        default_factory=dict,
        description="Snapshot ngữ cảnh đầy đủ tại thời điểm chuyển trạng thái",
    )


# ---------------------------------------------------------------------------
# § 8 Table 4 — THERAPY SESSION (Database record model)
# Bổ sung từ Database Schema — thiếu trong phiên bản trước
# ---------------------------------------------------------------------------


class TherapySession(BaseModel):
    """
    Bản ghi một phiên trị liệu, khớp với bảng therapy_sessions § 8 Table 4.

    Dùng khi Memory Agent lưu hoặc Orchestrator đọc lịch sử trị liệu.
      { "method": "CBT",
        "outcome": "resolved",
        "trigger_distortion": "labeling",
        ... }
    """

    therapy_session_id: UUID = Field(
        ...,
        description="UUID định danh duy nhất cho phiên trị liệu",
    )
    player_id: UUID = Field(
        ...,
        description="UUID người chơi sở hữu phiên trị liệu này",
    )
    session_id: UUID = Field(
        ...,
        description="UUID phiên game cha (parent session)",
    )
    method: TherapyMethod = Field(
        ...,
        description='Phương pháp áp dụng: "CBT" | "ACT" | "CASUAL_COMFORT"',
    )
    started_at: datetime = Field(
        ...,
        description="Thời điểm bắt đầu phiên trị liệu",
    )
    resolved_at: Optional[datetime] = Field(
        default=None,
        description="Thời điểm vấn đề được giải quyết (null nếu chưa xong)",
    )
    duration_seconds: Optional[int] = Field(
        default=None,
        ge=0,
        description="Thời gian từ khi phát hiện đến khi giải quyết (giây)",
    )
    outcome: TherapyOutcome = Field(
        ...,
        description='Kết quả: "resolved" | "escalated" | "abandoned"',
    )
    trigger_distortion: Optional[str] = Field(
        default=None,
        description="Loại nhận thức méo mó kích hoạt phiên trị liệu",
    )
    trigger_message: Optional[str] = Field(
        default=None,
        description="Tin nhắn của người chơi khởi động phiên trị liệu",
    )
    resolution_summary: Optional[str] = Field(
        default=None,
        description="Tóm tắt cách thức vấn đề được giải quyết",
    )
    emotion_start: Optional[EmotionAnalysis] = Field(
        default=None,
        description="Snapshot EmotionAnalysis tại thời điểm bắt đầu trị liệu",
    )
    emotion_end: Optional[EmotionAnalysis] = Field(
        default=None,
        description="Snapshot EmotionAnalysis tại thời điểm kết thúc trị liệu",
    )


# ---------------------------------------------------------------------------
# § 1.2 — MEMORY CONTEXT (response của Memory Agent → Orchestrator)
# ---------------------------------------------------------------------------


class MemoryContext(BaseModel):
    """
    Ngữ cảnh trí nhớ trả về từ Memory Agent cho Orchestrator.

    Khớp với response shape trong Sequence Diagram § 3.2.2:
      { "missing_fields": ["occupation"],
        "recent_topics": ["school", "music"],
        "evidence": [] }

    Và response cho crisis flow § 6.3:
      { "comfort_topics": ["painting", "pet cat"],
        "positive_memories": ["painting contest win"] }
    """

    missing_fields: List[str] = Field(
        default_factory=list,
        description="Các trường hồ sơ người chơi còn thiếu",
    )
    recent_topics: List[str] = Field(
        default_factory=list,
        description="Chủ đề hội thoại gần đây (vd: ['school', 'music'])",
    )
    evidence: List[str] = Field(
        default_factory=list,
        description="Bằng chứng liên quan (vd: counter-evidence cho CBT)",
    )
    comfort_topics: List[str] = Field(
        default_factory=list,
        description="Chủ đề an toàn / dễ chịu dùng khi de-escalation khủng hoảng",
    )
    positive_memories: List[str] = Field(
        default_factory=list,
        description="Ký ức tích cực đã lưu, hỗ trợ xây dựng counter-evidence trong CBT",
    )


# ---------------------------------------------------------------------------
# API Request / Response Models — dùng bởi api/ endpoints
# ---------------------------------------------------------------------------


class SignUpRequest(BaseModel):
    """Payload đăng ký tài khoản mới (POST /auth/signup)."""

    username: str = Field(..., description="Tên đăng nhập")
    password: str = Field(..., description="Mật khẩu (sẽ được hash trước khi lưu)")
    age: Optional[int] = Field(default=None, description="Tuổi")
    gender: Optional[str] = Field(default=None, description="Giới tính")


class SignInRequest(BaseModel):
    """Payload đăng nhập (POST /auth/signin)."""

    username: str = Field(..., description="Tên đăng nhập")
    password: str = Field(..., description="Mật khẩu")


class PlayerProfile(BaseModel):
    """Hồ sơ người chơi trả về sau đăng nhập hoặc GET /player/{id}/profile."""

    player_id: str = Field(..., description="UUID người chơi")
    username: str = Field(..., description="Tên đăng nhập")
    nickname: Optional[str] = Field(default=None, description="Tên hiển thị")
    age: Optional[int] = None
    gender: Optional[str] = None
    preferred_pronoun: Optional[str] = None
    healing_goal: Optional[str] = None
    bonding_level: Optional[int] = None
    psychological_profile: Optional[Dict[str, Any]] = None
    implicit_facts: Optional[Dict[str, Any]] = None


class ChatRequest(BaseModel):
    """Payload gửi tin nhắn chat (POST /chat hoặc POST /chat/stream)."""

    player_id: str = Field(..., description="UUID người chơi")
    session_id: str = Field(..., description="UUID phiên hội thoại")
    text: str = Field(..., description="Nội dung tin nhắn")
    input_mode: InputMode = Field(default=InputMode.TEXT, description="Chế độ nhập: text | voice")
    is_system_event: bool = Field(default=False, description="System event flag")

    @model_validator(mode="after")
    def check_system_event(self) -> "ChatRequest":
        if self.text.startswith("[SYSTEM_EVENT]"):
            self.is_system_event = True
        return self


class ChatFallbackResponse(BaseModel):
    """Response cho POST /chat (non-streaming fallback)."""

    agent_response: AgentResponse = Field(..., description="Phản hồi từ Echo Agent")
    map_command: Optional[MapCommand] = Field(default=None, description="Lệnh cập nhật bản đồ")


# ReferralLog removed — referral_history table discarded


class SessionStartRequest(BaseModel):
    """Payload bắt đầu phiên hội thoại mới (POST /session/start)."""

    player_id: str = Field(..., description="UUID người chơi")
