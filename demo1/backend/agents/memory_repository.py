"""
Memory Repository — Interface + Mock Implementation.

Uses the Repository Pattern so the data layer can be swapped
from an in-memory mock to an asyncpg PostgreSQL implementation
without changing the MemoryAgent logic.
"""

import uuid
from abc import ABC, abstractmethod
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from agents.models import (
    ContextQueryResult,
    MemorySummary,
    ProfileUpdate,
    TherapySessionLog,
)


# ──────────────────────────────────────────────
# Profile field checklist — which fields we track
# ──────────────────────────────────────────────

PROFILE_TRACKED_FIELDS = [
    "preferred_pronoun",
    "self_description",
    "hobbies",
    "education_status",
    "occupation",
    "dislikes",
    "favorite_color",
    "family_situation",
]


# ──────────────────────────────────────────────
# Interface (Abstract Base)
# ──────────────────────────────────────────────

class IMemoryRepository(ABC):
    """Contract that any data-layer implementation must satisfy."""

    # ── Rule 1: Profile Update ──
    @abstractmethod
    async def update_profile(self, player_id: str, updates: Dict[str, Any]) -> bool:
        """Update specific fields in PLAYER_PROFILES for the given player."""
        ...

    # ── Rule 2: General Context Query ──
    @abstractmethod
    async def query_context(self, player_id: str) -> ContextQueryResult:
        """Return missing profile fields, recent topics, and evidence summaries."""
        ...

    # ── Rule 3: Counter-Evidence Query (CBT) ──
    @abstractmethod
    async def query_counter_evidence(self, player_id: str, key_word: str) -> List[str]:
        """Search DAILY_MEMORIES for positive memories that contradict the key_word."""
        ...

    # ── Rule 4: Log Therapy Session ──
    @abstractmethod
    async def log_therapy_session(self, log: TherapySessionLog) -> str:
        """Insert a therapy session record. Returns the generated therapy_session_id."""
        ...

    # ── Rule 5: Comfort Topics Query (Crisis) ──
    @abstractmethod
    async def query_comfort_topics(self, player_id: str) -> List[str]:
        """Find topics with consistently very high positive Plutchik scores.
        Returns empty list if no topics meet the criteria."""
        ...

    # ── Helpers ──
    @abstractmethod
    async def add_daily_memory(self, player_id: str, memory: MemorySummary) -> str:
        """Store a daily memory record. Returns the generated memory_id."""
        ...

    @abstractmethod
    async def get_profile(self, player_id: str) -> Optional[Dict[str, Any]]:
        """Get full player profile. Returns None if player not found."""
        ...





# ──────────────────────────────────────────────────────────────────────────────
# PostgreSQL Implementation (Supabase)
# ──────────────────────────────────────────────────────────────────────────────

# Thresholds for positive emotion detection
POSITIVE_EMOTIONS = {"joy", "trust", "anticipation", "surprise"}
HIGH_POSITIVE_THRESHOLD = 0.6   # for counter_evidence (Rule 3)
COMFORT_THRESHOLD = 0.7         # for comfort_topics (Rule 5), intentionally stricter

class PostgreSQLMemoryRepository(IMemoryRepository):
    """Production PostgreSQL/Supabase implementation of IMemoryRepository.
    
    Uses asyncpg-based repository functions from db/ module:
    - db.memory_repo: daily_memories, emotion_analyses, therapy_sessions
    - db.player_repo: player profiles, psychological_profile JSONB
    - db.session_repo: session state snapshots (FSM tracking)
    """
    
    def __init__(self):
        """Initialize with imports of db repositories."""
        from db import memory_repo, player_repo, session_repo
        self.memory_repo = memory_repo
        self.player_repo = player_repo
        self.session_repo = session_repo
    
    # ── Rule 1: Profile Update ──
    async def update_profile(self, player_id: str, updates: Dict[str, Any]) -> bool:
        """Update player profile fields.
        
        Maps update keys to correct storage location:
        - Direct fields (nickname, age, preferred_pronoun, healing_goal, bonding_level) 
          → update_player_field()
        - 8-field psychological profile (pronoun, description, hobbies, education, 
          occupation, dislikes, color, family) → update_psychological_profile_field()
        """
        try:
            for key, value in updates.items():
                # Direct player table fields
                if key in self.player_repo.ALLOWED_PROFILE_FIELDS:
                    await self.player_repo.update_player_field(player_id, key, value)
                # Psychological profile JSONB fields
                elif key in self.player_repo.PSYCHOLOGICAL_PROFILE_FIELDS:
                    # Map key aliases if needed
                    field_map = {
                        "preferred_pronoun": "pronoun",
                        "self_description": "description",
                        "favorite_color": "color",
                        "family_situation": "family",
                        "education_status": "education"
                    }
                    field = field_map.get(key, key)
                    await self.player_repo.update_psychological_profile_field(player_id, field, value)
            return True
        except Exception as e:
            print(f"Error updating profile: {e}")
            return False
    
    # ── Rule 2: General Context Query ──
    async def query_context(self, player_id: str) -> ContextQueryResult:
        """Query profile gaps and recent topics via memory_service.
        
        Returns:
        - missing_fields: profile fields not yet filled
        - recent_topics: topics extracted from session_contexts
        - evidence: left empty natively (Mem0 handles this via Working Context)
        """
        try:
            # Get player profile
            profile = await self.player_repo.get_player_psychological_profile(player_id)
            
            # Find missing fields (None or empty)
            missing_fields = [
                field for field in PROFILE_TRACKED_FIELDS
                if profile.get(field) is None or profile.get(field) == ""
            ]
            
            # Since daily_memories doesn't exist, we fallback to session_contexts for topics.
            # We don't query it via memory_repo, we can use Supabase directly here or just abstract.
            from core.database import get_supabase
            sb = get_supabase()
            contexts_res = await sb.table("session_contexts").select("main_topic").eq("player_id", player_id).limit(5).execute()
            
            recent_topics = []
            if contexts_res and hasattr(contexts_res, "data"):
                for row in contexts_res.data:
                    if row.get("main_topic"):
                        recent_topics.append(row["main_topic"])
                        
            return ContextQueryResult(
                missing_fields=missing_fields,
                recent_topics=list(set(recent_topics)),
                evidence=[]  # Now naturally handled by Mem0 in Orchestrator
            )
        except Exception as e:
            print(f"Error querying context: {e}")
            return ContextQueryResult(missing_fields=[], recent_topics=[], evidence=[])
    
    # ── Rule 3: Counter-Evidence Query (CBT) ──
    async def query_counter_evidence(self, player_id: str, key_word: str) -> List[str]:
        """Find positive memories that counter a negative belief.
        Delegated entirely to Mem0 semantic search.
        """
        try:
            from core.memory_service import memory_service
            evidence = memory_service.search_therapeutic_evidence(
                player_id=player_id, 
                query=key_word, 
                top_k=3
            )
            return evidence
        except Exception as e:
            print(f"Error querying counter-evidence via Mem0: {e}")
            return []
    
    # ── Rule 4: Log Therapy Session ──
    async def log_therapy_session(self, log: TherapySessionLog) -> str:
        """Log a therapy session outcome to emotion_and_crisis_logs and Mem0.
        """
        try:
            player_id = log.player_id
            session_id = log.session_id
            
            # Write emotion analysis with Plutchik scores
            log_id = await self.memory_repo.log_emotion_and_crisis(
                player_id=player_id,
                session_id=session_id,
                joy=log.emotion.get("joy", 0.0) if hasattr(log, "emotion") else 0.0,
                trust=log.emotion.get("trust", 0.0) if hasattr(log, "emotion") else 0.0,
                fear=log.emotion.get("fear", 0.0) if hasattr(log, "emotion") else 0.0,
                surprise=log.emotion.get("surprise", 0.0) if hasattr(log, "emotion") else 0.0,
                sadness=log.emotion.get("sadness", 0.0) if hasattr(log, "emotion") else 0.0,
                disgust=log.emotion.get("disgust", 0.0) if hasattr(log, "emotion") else 0.0,
                anger=log.emotion.get("anger", 0.0) if hasattr(log, "emotion") else 0.0,
                anticipation=log.emotion.get("anticipation", 0.0) if hasattr(log, "emotion") else 0.0,
                crisis_level="high" if getattr(log, "is_crisis", False) else "low",
                cognitive_distortion=getattr(log, "cognitive_distortion", None),
                trigger_event=getattr(log, "topic", None)
            )
            
            # Push summary natively into Mem0 Long-term Memory
            if hasattr(log, "summary") and log.summary:
                from core.memory_service import memory_service
                from datetime import date
                memory_service.add_long_term_event(
                    player_id=player_id,
                    event_summary=f"[{date.today()}] {log.summary}"
                )
            
            return log_id
        except Exception as e:
            print(f"Error logging therapy session: {e}")
            return ""
    
    # ── Rule 5: Comfort Topics Query (Crisis) ──
    async def query_comfort_topics(self, player_id: str) -> List[str]:
        """Find comfort topics.
        Without daily_memories we can fallback to Mem0 searching for 'happy moments'.
        """
        try:
            from core.memory_service import memory_service
            comforts = memory_service.search_therapeutic_evidence(
                player_id=player_id, query="vui vẻ hạnh phúc bình yên", top_k=3
            )
            return [str(c)[:30] + "..." for c in comforts] if comforts else []
        except Exception as e:
            print(f"Error querying comfort topics: {e}")
            return []
    
    # ── Helpers ──
    async def add_daily_memory(self, player_id: str, memory: MemorySummary) -> str:
        """Alias for Mem0 storage."""
        try:
            from core.memory_service import memory_service
            from datetime import date
            memory_service.add_long_term_event(
                player_id=player_id,
                event_summary=f"[{date.today()}] {memory.summary_text}"
            )
            return "mem0-handled"
        except Exception as e:
            print(f"Error adding daily memory to Mem0: {e}")
            return ""
    
    async def get_profile(self, player_id: str) -> Optional[Dict[str, Any]]:
        """Get full player profile including psychological fields."""
        try:
            player = await self.player_repo.get_player_by_id(player_id)
            if not player:
                return None
            
            # Extract psychological profile if present
            psych_profile = player.get("psychological_profile", {})
            
            # Return merged profile
            return {
                **{k: v for k, v in player.items() if k != "psychological_profile"},
                **psych_profile
            }
        except Exception as e:
            print(f"Error getting profile: {e}")
            return None
