"""
core/enums.py
-------------
Định nghĩa các Enum dùng chung trong toàn hệ thống Thấu Cảm.

Tất cả enum kế thừa str để hỗ trợ JSON serialization trực tiếp
(e.g. json.dumps, Pydantic, FastAPI response).

Quy ước đặt tên:
  - Tên key ENUM đồng nhất với giá trị string (SCREAMING_SNAKE → snake_string).
  - Giá trị string khớp 100% với chuỗi trong JSON mẫu § 1.2 và § 5.2.
"""

from enum import Enum


# ---------------------------------------------------------------------------
# FSM — Trạng thái máy hữu hạn điều phối hội thoại
# Doc ref: § 9.1 FSM Diagram, § 9.2 State Transition Rules
# ---------------------------------------------------------------------------


class FSMState(str, Enum):
    """Các trạng thái của Finite State Machine (FSM) điều phối hội thoại."""

    REGISTRATION = "REGISTRATION"
    DISCOVERY = "DISCOVERY"
    CASUAL_CHAT = "CASUAL_CHAT"
    STORY_REFLECTION = "STORY_REFLECTION"
    COMFORT_LIGHT = "COMFORT_LIGHT"
    COMFORT_DEEP = "COMFORT_DEEP"
    CRISIS = "CRISIS"
    STABILIZING = "STABILIZING"
    REFERRAL_OFFERED = "REFERRAL_OFFERED"
    REFERRAL_ACCEPTED = "REFERRAL_ACCEPTED"


# ---------------------------------------------------------------------------
# MAP — Môi trường bản đồ và âm nhạc
# Doc ref: § 1.2 MapCommand payload, § 5.2 Emotion-to-Environment Mapping
# Giá trị string = giá trị xuất hiện trực tiếp trong MapCommand JSON
# ---------------------------------------------------------------------------


class MapTheme(str, Enum):
    """
    Chủ đề bản đồ môi trường game, phản ánh trạng thái cảm xúc người chơi.

    Giá trị khớp 100% với chuỗi trong MapCommand JSON § 1.2:
      "rainy" | "bit_sunny" | "normal" | "dark"
    """

    RAINY = "rainy"
    BIT_SUNNY = "bit_sunny"
    NORMAL = "normal"
    DARK = "dark"


class MusicTrack(str, Enum):
    """
    Track nhạc nền tương ứng với cảm xúc người chơi.

    Giá trị khớp 100% với chuỗi trong MapCommand JSON § 1.2:
      "sad_that_tinh" | "sad_general" | "joy" | "normal" | "motivated"
    """

    SAD_THAT_TINH = "sad_that_tinh"
    SAD_GENERAL = "sad_general"
    JOY = "joy"
    NORMAL = "normal"
    MOTIVATED = "motivated"


# ---------------------------------------------------------------------------
# THERAPY — Liệu pháp và kết quả
# Doc ref: § 1.2 TherapyDecision payload, § 4.2 Therapy Method Selection
# ---------------------------------------------------------------------------


class TherapyMethod(str, Enum):
    """
    Phương pháp trị liệu được Therapy Agent lựa chọn.

    Giá trị khớp 100% với chuỗi trong TherapyDecision JSON § 1.2:
      "CBT" | "ACT" | "CASUAL_COMFORT" | null
    """

    CBT = "CBT"
    ACT = "ACT"
    CASUAL_COMFORT = "CASUAL_COMFORT"


class TherapyOutcome(str, Enum):
    """
    Kết quả của một phiên trị liệu, dùng trong TherapySession model.

    Doc ref: § 8 Table 4 therapy_sessions, cột outcome:
      "resolved" | "escalated" | "abandoned"
    """

    RESOLVED = "resolved"
    ESCALATED = "escalated"
    ABANDONED = "abandoned"


# ---------------------------------------------------------------------------
# INPUT / REACT / PROFILE — Các enum phụ trợ
# ---------------------------------------------------------------------------


class InputMode(str, Enum):
    """
    Chế độ nhập liệu của người chơi.

    Giá trị khớp với PlayerMessage JSON § 1.2:
      "text" | "voice"
    """

    TEXT = "text"
    VOICE = "voice"


class ReactStep(str, Enum):
    """
    Các bước trong chu trình ReAct (Reason + Act) của agent.

    Giá trị khớp với MessageMetadata JSON § 1.1:
      "Thought" | "Action" | "Observation"
    """

    THOUGHT = "Thought"
    ACTION = "Action"
    OBSERVATION = "Observation"


class ProfileSource(str, Enum):
    """
    Nguồn gốc dữ liệu hồ sơ người chơi.

    Giá trị khớp với ProfileUpdate JSON § 1.2:
      "explicit" | "inferred"
    """

    EXPLICIT = "explicit"
    INFERRED = "inferred"
