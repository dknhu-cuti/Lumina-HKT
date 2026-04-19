from pydantic import BaseModel, Field
from typing import Any, Dict, List, Literal, Optional


# ──────────────────────────────────────────────
# Sentiment Agent
# ──────────────────────────────────────────────

class EmotionAnalysis(BaseModel):
    plutchik_scores: Dict[str, float] = Field(
        ..., 
        description="Dictionary mapping 8 Plutchik emotions (joy, trust, fear, surprise, sadness, disgust, anger, anticipation) to a float 0.0-1.0."
    )
    dominant_emotion: str
    intensity: float = Field(..., ge=0.0, le=1.0)
    is_red_flag: bool
    cognitive_distortion: Optional[str] = None
    trigger_message: Optional[str] = Field(
        default=None,
        description="The player message that triggered this analysis. Used by MapAgent for context-aware music selection."
    )
    context_topic: Optional[str] = Field(
        default=None,
        description="Topic context extracted during analysis (e.g. 'heartbreak', 'exam'). Used by MapAgent."
    )


# ──────────────────────────────────────────────
# Therapy Agent
# ──────────────────────────────────────────────

class TherapyDecision(BaseModel):
    method: str = Field(
        ...,
        description="Therapeutic method: 'CBT', 'ACT', or 'CASUAL_COMFORT'."
    )
    rationale: str = Field(
        ...,
        description="Explanation of why this method was chosen."
    )
    guided_prompt: str = Field(
        ...,
        description="Specific instruction for the Echo Agent to follow when responding to the player."
    )
    evidence_refs: List[str] = Field(
        default_factory=list,
        description="List of memory evidence references used. Empty if none available."
    )


# ──────────────────────────────────────────────
# Discovery Agent (proactive onboarding)
# ──────────────────────────────────────────────

class DiscoveryContext(BaseModel):
    """Tracks discovery phase progress and collected fields."""
    turn_count: int = Field(default=0, description="Number of turns in discovery phase.")
    collected_fields: Dict[str, Optional[str]] = Field(
        default_factory=lambda: {f: None for f in ["preferred_pronoun", "self_description"]},
        description="Progress on required fields collection."
    )
    fields_needed: List[str] = Field(
        default_factory=lambda: ["preferred_pronoun", "self_description"],
        description="List of still-needed fields in priority order."
    )
    last_emotion_intensity: float = Field(default=0.5, description="Emotion intensity from last message.")


class StoryContext(BaseModel):
    """Tracks current story/conversation thread for follow-up generation."""
    story_start_turn: int = Field(default=0, description="Turn number when story started.")
    story_topic: Optional[str] = Field(default=None, description="Inferred main topic of story.")
    story_intensity: float = Field(default=0.0, description="Peak emotion intensity during story.")
    story_summary: Optional[str] = Field(default=None, description="Auto-generated summary of story.")
    messages_in_story: List[str] = Field(default_factory=list, description="User messages comprising this story.")


# ──────────────────────────────────────────────
# Memory Agent
# ──────────────────────────────────────────────

class ProfileUpdate(BaseModel):
    """Payload for updating player profile fields."""
    player_id: str
    updates: Dict[str, Any] = Field(
        ...,
        description="Dictionary of field names to new values. e.g. {'occupation': '3rd year CS student', 'hobbies': ['painting']}"
    )
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    source: str = Field(
        default="inferred",
        description="'explicit' (from onboarding) or 'inferred' (from casual chat)."
    )


class Query(BaseModel):
    """Generic query payload sent by Orchestrator to Memory Agent."""
    type: str = Field(
        ...,
        description="Query type: 'context', 'counter_evidence', or 'comfort_topics'."
    )
    player_id: str
    key_word: Optional[str] = Field(
        default=None,
        description="Search keyword for counter_evidence queries (e.g. the cognitive distortion topic)."
    )


class TherapySessionLog(BaseModel):
    """Payload for logging a completed therapy session."""
    player_id: str
    session_id: str
    method: str = Field(..., description="'CBT', 'ACT', or 'CASUAL_COMFORT'.")
    duration_seconds: int = Field(default=0, ge=0)
    outcome: str = Field(..., description="'resolved', 'escalated', or 'abandoned'.")
    trigger_distortion: Optional[str] = None
    trigger_message: Optional[str] = None
    resolution_summary: Optional[str] = None


class ContextQueryResult(BaseModel):
    """Result of a 'context' query from Memory Agent."""
    missing_fields: List[str] = Field(default_factory=list)
    recent_topics: List[str] = Field(default_factory=list)
    evidence: List[str] = Field(default_factory=list)


class MemorySummary(BaseModel):
    """Daily memory digest payload (architecture Section 1.2)."""
    date: str
    summary_text: str
    topics: List[str] = Field(default_factory=list)
    emotion_snapshot: Dict[str, float] = Field(default_factory=dict)


# ──────────────────────────────────────────────
# Map Agent
# ──────────────────────────────────────────────

class MapCommand(BaseModel):
    """Map environment change command (architecture Section 1.2)."""
    map_theme: Literal["rainy", "bit_sunny", "normal", "dark"] = Field(
        ..., description="Visual theme for the game map."
    )
    music_track: Literal["sad_that_tinh", "sad_general", "joy", "normal", "motivated"] = Field(
        ..., description="Background music track."
    )
    effects: List[str] = Field(default_factory=list, description="Visual effects list e.g. ['sparkles', 'thunder'].")


# ──────────────────────────────────────────────
# Referral Agent
# ──────────────────────────────────────────────

class Contact(BaseModel):
    """A single professional contact recommended to the player."""
    name: str = Field(..., description="Name of the organization or professional.")
    description: str = Field(..., description="Brief description of services provided.")
    address: str = Field(..., description="Address or phone number / hotline.")
    price: str = Field(..., description="Cost info, e.g. 'Miễn phí', '500k/buổi'.")
    lat: Optional[float] = Field(default=None, description="Latitude for distance calculation.")
    lon: Optional[float] = Field(default=None, description="Longitude for distance calculation.")
    distance_km: Optional[float] = Field(default=None, description="Distance from user in km (populated at runtime).")
    reason_for_recommendation: str = Field(
        ...,
        description="Why this contact is relevant to the player's specific situation."
    )


class ReferralDecision(BaseModel):
    """Output of the ReferralAgent: a safety message + curated contact list."""
    safety_message: str = Field(
        ...,
        description="A warm transition message acknowledging the player's courage and introducing the contacts."
    )
    recommended_contacts: List[Contact] = Field(
        default_factory=list,
        description="2-3 most relevant professional contacts selected from the hotline database."
    )


