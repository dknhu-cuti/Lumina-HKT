"""
core/memory_service.py
─────────────────────────────────────────────────────────────────────────────
MemoryService — Wrapper thống nhất cho mem0 v2.x với 3 loại bộ nhớ:

  1. Short-term  (Session)        → user_id + run_id  (run_id = session_id)
  2. Persistent  (User Profile)   → user_id, metadata type='persistent_profile'
  3. Long-term   (Therapeutic)    → user_id, metadata type='therapy_event'

API mem0 v2:
  .add(messages, *, user_id, run_id, metadata, infer)
  .search(query, *, top_k, filters, threshold)
  .get_all(*, filters, top_k)

Để kích hoạt Supabase làm vector store, điền SUPABASE_URL và SUPABASE_KEY
vào file .env rồi bỏ comment khối _build_config().
─────────────────────────────────────────────────────────────────────────────
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from mem0 import Memory

load_dotenv()

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Config builder
# ─────────────────────────────────────────────────────────────────────────────

def _build_config() -> Dict[str, Any]:
    """
    Xây dựng config cho mem0.

    Mặc định: Qdrant on-disk + HuggingFace sentence-transformers embedding
    (chạy hoàn toàn offline, không cần OpenAI key).

    Model 'all-MiniLM-L6-v2' — nhỏ gọn (22MB), đa ngôn ngữ OK cho tiếng Việt,
    vector dim=384 phù hợp Qdrant in-memory.

    Nếu SUPABASE_DB_PASSWORD trong .env, sẽ tự động dùng pgvector qua direct
    PostgreSQL connection tới Supabase thay Qdrant:
        SUPABASE_URL=https://<project>.supabase.co
        SUPABASE_DB_PASSWORD=<your_database_password>
    """
    supabase_url = os.getenv("SUPABASE_URL", "").strip()
    supabase_db_password = os.getenv("SUPABASE_DB_PASSWORD", "").strip()
    
    # Extract project ref from SUPABASE_URL to build direct DB host
    # e.g. https://xmnhuysrusrkdyjsrmxn.supabase.co -> db.xmnhuysrusrkdyjsrmxn.supabase.co
    project_ref = ""
    if supabase_url:
        try:
            from urllib.parse import urlparse
            parsed = urlparse(supabase_url)
            hostname = parsed.hostname or ""
            # hostname looks like: xmnhuysrusrkdyjsrmxn.supabase.co
            project_ref = hostname.split(".")[0] if hostname else ""
        except Exception:
            pass

    use_pgvector = bool(project_ref and supabase_db_password)

    # ── Base config: HuggingFace local embedding (không cần API key) ─────────
    base: Dict[str, Any] = {
        "embedder": {
            "provider": "huggingface",
            "config": {
                "model": "sentence-transformers/all-MiniLM-L6-v2",
            },
        },
        # LLM dùng để infer/extract memories — dùng FPT AI endpoint
        # (tương thích OpenAI API, chỉ cần đổi base_url)
        "llm": {
            "provider": "openai",
            "config": {
                "model": "SaoLa-Llama3.1-planner",
                "api_key": os.getenv("FPT_AI_API_KEY", ""),
                "openai_base_url": os.getenv(
                    "FPT_AI_BASE_URL", "https://mkp-api.fptcloud.com/v1"
                ),
                "top_p": 1.0,  # FPT AI rejects top_p=0.0 (mem0 default)
            },
        },
    }
    
    # ── Vector Store Configuration ──
    if use_pgvector:
        # Production: pgvector via direct PostgreSQL connection to Supabase
        # Use explicit HOST if provided in environment (e.g., IPv4 pooler), otherwise build from URL
        db_host = os.getenv("SUPABASE_DB_HOST", f"db.{project_ref}.supabase.co")
        print(f"Mem0 configured to use pgvector -> {db_host}:5432")
        import urllib.parse
        encoded_password = urllib.parse.quote_plus(supabase_db_password)
        
        base["vector_store"] = {
            "provider": "pgvector",
            "config": {
                "dbname": "postgres",
                "collection_name": "mem0_vector_memories",
                "embedding_model_dims": 384,
                "user": f"postgres.{project_ref}",  # <--- FIX 1: Attach project ID
                "password": encoded_password,
                "host": db_host,
                "port": 6543,                       # <--- FIX 2: Standard Pooler Port
                "diskann": False,  
            },
        }
    else:
        # Development: Qdrant on-disk
        if not supabase_db_password:
            print("⚠️  Mem0 using Qdrant on-disk (SUPABASE_DB_PASSWORD not set). "
                  "Set it in .env for production pgvector mode.")
        base["vector_store"] = {
            "provider": "qdrant",
            "config": {
                "collection_name": "thaucam_memories",
                "embedding_model_dims": 384,
                "on_disk": True,
                "path": os.getenv("QDRANT_PATH", os.path.join(os.getcwd(), ".qdrant_storage")),
            },
        }

    return base


# ─────────────────────────────────────────────────────────────────────────────
# Filter helpers  (mem0 v2 filter syntax)
# ─────────────────────────────────────────────────────────────────────────────

def _user_filter(player_id: str) -> Dict[str, Any]:
    """Filter chi theo user_id."""
    return {"user_id": player_id}


def _user_run_filter(player_id: str, session_id: str) -> Dict[str, Any]:
    """
    Filter theo user_id VA run_id (session scope).
    mem0 v2: user_id phai o top-level, run_id them qua AND.
    """
    return {"user_id": player_id, "run_id": session_id}


def _user_type_filter(player_id: str, mem_type: str) -> Dict[str, Any]:
    """
    Filter theo user_id VA metadata.type.
    """
    return {"user_id": player_id, "type": mem_type}


# ─────────────────────────────────────────────────────────────────────────────
# MemoryService
# ─────────────────────────────────────────────────────────────────────────────

class MemoryService:
    """
    Wrapper thống nhất cho mem0 v2.Memory, cung cấp 3 lớp bộ nhớ:

    ┌─────────────────┬──────────────────────────┬─────────────────────────────┐
    │ Loại            │ Hàm ghi                  │ mem0 scope                  │
    ├─────────────────┼──────────────────────────┼─────────────────────────────┤
    │ Short-term      │ add_short_term_memory()  │ user_id + run_id            │
    │ Persistent      │ add_persistent_fact()    │ user_id, type=persistent_…  │
    │ Long-term       │ add_long_term_event()    │ user_id, type=therapy_event │
    └─────────────────┴──────────────────────────┴─────────────────────────────┘

    Lưu ý mem0 v2:
      - 'session_id' đổi tên thành 'run_id'
      - search() nhận 'filters' dict thay vì kwargs riêng lẻ
    """

    _instance: Optional["MemoryService"] = None

    def __new__(cls) -> "MemoryService":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if self._initialized:  # type: ignore[has-type]
            return
        config = _build_config()
        self._mem: Memory = Memory.from_config(config)
        self._initialized = True
        logger.info("[MemoryService] Khởi tạo thành công | embedder=huggingface/all-MiniLM-L6-v2 | vector_store=qdrant-in-memory")

    # ─────────────────────────────────────────────────────────────────────────
    # 1. Short-term Memory  (Session scope)
    # ─────────────────────────────────────────────────────────────────────────

    def add_short_term_memory(
        self,
        player_id: str,
        session_id: str,
        content: str,
    ) -> Dict[str, Any]:
        """
        Lưu memory ngắn hạn, phạm vi 1 phiên hội thoại.

        mem0 v2: dùng run_id để đại diện cho session_id.
        Kết hợp user_id + run_id → phân vùng chính xác theo cả người dùng
        và phiên làm việc.

        Args:
            player_id:  ID người chơi.
            session_id: ID phiên hội thoại (dùng làm run_id trong mem0).
            content:    Nội dung cần ghi nhớ.

        Returns:
            Dict kết quả từ mem0.
        """
        logger.debug(
            "[MemoryService] add_short_term | player=%s run=%s",
            player_id,
            session_id,
        )
        result = self._mem.add(
            content,
            user_id=player_id,
            run_id=session_id,          # ← mem0 v2: session_id → run_id
        )
        return result  # type: ignore[return-value]

    # ─────────────────────────────────────────────────────────────────────────
    # 2. Persistent Memory  (User Profile)
    # ─────────────────────────────────────────────────────────────────────────

    def add_persistent_fact(
        self,
        player_id: str,
        fact_content: str,
    ) -> Dict[str, Any]:
        """
        Lưu thông tin hồ sơ lâu dài (persistent fact).

        Không gắn run_id — fact tồn tại xuyên suốt mọi phiên của user.
        metadata 'type': 'persistent_profile' dùng để filter khi search.

        Args:
            player_id:    ID người dùng.
            fact_content: Thông tin hồ sơ (nghề nghiệp, sở thích, v.v.).

        Returns:
            Dict kết quả từ mem0.
        """
        logger.debug(
            "[MemoryService] add_persistent_fact | player=%s | '%.60s'",
            player_id,
            fact_content,
        )
        result = self._mem.add(
            fact_content,
            user_id=player_id,
            metadata={"type": "persistent_profile"},
        )
        return result  # type: ignore[return-value]

    # ─────────────────────────────────────────────────────────────────────────
    # 3. Long-term Memory  (Therapeutic Archival)
    # ─────────────────────────────────────────────────────────────────────────

    def add_long_term_event(
        self,
        player_id: str,
        event_summary: str,
    ) -> Dict[str, Any]:
        """
        Lưu sự kiện trị liệu vào bộ nhớ dài hạn (archival).

        Dùng để ghi nhận kết quả buổi CBT/ACT, breakthrough cảm xúc,
        v.v. metadata 'type': 'therapy_event' phân biệt với persistent_profile.

        Args:
            player_id:     ID người dùng.
            event_summary: Tóm tắt sự kiện trị liệu.

        Returns:
            Dict kết quả từ mem0.
        """
        logger.debug(
            "[MemoryService] add_long_term_event | player=%s | '%.60s'",
            player_id,
            event_summary,
        )
        result = self._mem.add(
            event_summary,
            user_id=player_id,
            metadata={"type": "therapy_event"},
        )
        return result  # type: ignore[return-value]

    # ─────────────────────────────────────────────────────────────────────────
    # 4. Get Working Context  (Short-term + Persistent)
    # ─────────────────────────────────────────────────────────────────────────

    def get_working_context(
        self,
        player_id: str,
        session_id: str,
        query: str = "thông tin người dùng và cuộc trò chuyện hiện tại",
        top_k: int = 5,
    ) -> str:
        """
        Lấy working context cho LLM: gộp short-term (session hiện tại)
        và persistent profile của người dùng.

        Quy trình:
          1. search(filters=user+run_id)  → ngữ cảnh phiên hiện tại.
          2. search(filters=user+persistent_profile) → thông tin hồ sơ.
          3. Gộp và format thành chuỗi Markdown-lite dễ đọc cho LLM.

        Args:
            player_id:  ID người dùng.
            session_id: ID phiên (= run_id trong mem0).
            query:      Câu query semantic (mặc định là query chung).
            top_k:      Số kết quả tối đa mỗi loại.

        Returns:
            Chuỗi context cho LLM system prompt.
        """
        logger.debug(
            "[MemoryService] get_working_context | player=%s run=%s",
            player_id,
            session_id,
        )

        # ── 1. Short-term: context session hiện tại ──────────────────────────
        session_results: List[Dict[str, Any]] = self._safe_search(
            query,
            filters=_user_run_filter(player_id, session_id),
            top_k=top_k,
            label="session short-term",
        )

        # ── 2. Persistent profile ─────────────────────────────────────────────
        profile_results: List[Dict[str, Any]] = self._safe_search(
            query,
            filters=_user_type_filter(player_id, "persistent_profile"),
            top_k=top_k,
            label="persistent profile",
        )

        # ── 3. Format chuỗi context ───────────────────────────────────────────
        lines: List[str] = ["=== WORKING CONTEXT ===", ""]

        lines.append("[HO SO NGUOI DUNG - Persistent Profile]")
        if profile_results:
            for idx, mem in enumerate(profile_results, start=1):
                text = _extract_text(mem)
                score = mem.get("score")
                suffix = f" (score={score:.2f})" if score is not None else ""
                lines.append(f"  {idx}. {text}{suffix}")
        else:
            lines.append("  (Chua co thong tin ho so)")

        lines.append("")

        lines.append(f"[NGU CANH PHIEN HIEN TAI - run_id={session_id[:8]}]")
        if session_results:
            for idx, mem in enumerate(session_results, start=1):
                text = _extract_text(mem)
                score = mem.get("score")
                suffix = f" (score={score:.2f})" if score is not None else ""
                lines.append(f"  {idx}. {text}{suffix}")
        else:
            lines.append("  (Chua co ngu canh trong phien nay)")

        lines.append("")
        lines.append("=== END CONTEXT ===")
        return "\n".join(lines)

    # ─────────────────────────────────────────────────────────────────────────
    # 5. Search Therapeutic Evidence  (CBT Counter-evidence)
    # ─────────────────────────────────────────────────────────────────────────

    def search_therapeutic_evidence(
        self,
        player_id: str,
        query: str,
        top_k: int = 5,
    ) -> List[str]:
        """
        Tìm kiếm bằng chứng phản bác (Counter-evidence) trong long-term memory.

        Dùng cho liệu pháp CBT: khi người dùng có nhận thức tiêu cực
        ("Tôi luôn thất bại"), hàm này tìm các sự kiện trị liệu trong
        quá khứ mâu thuẫn với nhận định đó qua semantic search.

        Args:
            player_id: ID người dùng.
            query:     Câu diễn đạt nhận thức tiêu cực cần phản bác.
            top_k:     Số bằng chứng tối đa.

        Returns:
            Danh sách text các sự kiện trị liệu phù hợp (có thể rỗng).
        """
        logger.debug(
            "[MemoryService] search_therapeutic_evidence | player=%s | '%.80s'",
            player_id,
            query,
        )

        results = self._safe_search(
            query,
            filters=_user_type_filter(player_id, "therapy_event"),
            top_k=top_k,
            label="therapeutic evidence",
        )

        evidence_list: List[str] = [
            _extract_text(mem) for mem in results if _extract_text(mem)
        ]

        if not evidence_list:
            logger.info(
                "[MemoryService] Không tìm thấy counter-evidence | player=%s",
                player_id,
            )

        return evidence_list

    # ─────────────────────────────────────────────────────────────────────────
    # Internal helpers
    # ─────────────────────────────────────────────────────────────────────────

    def _safe_search(
        self,
        query: str,
        filters: Dict[str, Any],
        top_k: int,
        label: str = "",
    ) -> List[Dict[str, Any]]:
        """
        Gọi mem0.search() với filters.
        Nếu filter syntax không được hỗ trợ, fallback sang search không filter và lọc thủ công.
        """
        try:
            # FIX: Bỏ user_id và run_id ở ngoài, chỉ truyền filters
            raw = self._mem.search(query, filters=filters, limit=top_k)
            return _normalize_results(raw)
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "[MemoryService] search '%s' với filters thất bại (%s), "
                "thử fallback không-filter.",
                label,
                exc,
            )
            try:
                # Fallback: search without complex syntax
                raw = self._mem.search(query, filters=filters, limit=top_k * 3)
                results = _normalize_results(raw)
                return _postfilter(results, filters)[:top_k]
            except Exception as exc2:  # noqa: BLE001
                logger.error(
                    "[MemoryService] search '%s' fallback cũng thất bại: %s",
                    label,
                    exc2,
                )
                return []

    # ─────────────────────────────────────────────────────────────────────────
    # Public utilities
    # ─────────────────────────────────────────────────────────────────────────

    def get_all_memories(self, player_id: str) -> List[Dict[str, Any]]:
        """Lấy toàn bộ memories của user (dùng cho debug / admin)."""
        try:
            # FIX: Chuyển user_id vào trong filters
            raw = self._mem.get_all(filters={"user_id": player_id})
            return _normalize_results(raw)
        except Exception as exc:  # noqa: BLE001
            logger.warning("[MemoryService] get_all_memories thất bại: %s", exc)
            return []

    def delete_session_memories(self, player_id: str, session_id: str) -> None:
        """Xoá toàn bộ short-term memories của một session."""
        try:
            # FIX: Gom user_id và run_id vào chung dictionary filters
            self._mem.delete_all(
                filters={"user_id": player_id, "run_id": session_id}
            )
            logger.info(
                "[MemoryService] Đã xoá session memories | player=%s run=%s",
                player_id,
                session_id,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "[MemoryService] delete_session_memories thất bại: %s", exc
            )


# ─────────────────────────────────────────────────────────────────────────────
# Private module helpers
# ─────────────────────────────────────────────────────────────────────────────

def _normalize_results(raw: Any) -> List[Dict[str, Any]]:
    """
    mem0 v2 có thể trả về:
      - {"results": [...]}
      - [...]
    Chuẩn hoá về List[Dict].
    """
    if isinstance(raw, dict):
        # mem0 v2 thường trả {"results": [...], "relations": [...]}
        return raw.get("results", [])
    if isinstance(raw, list):
        return raw
    return []


def _extract_text(mem: Dict[str, Any]) -> str:
    """Lấy text từ một memory record, thử các key khác nhau."""
    return (
        mem.get("memory")
        or mem.get("text")
        or mem.get("content")
        or str(mem)
    )


def _postfilter(
    results: List[Dict[str, Any]],
    filters: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """
    Lọc thủ công khi mem0 không hỗ trợ filters trực tiếp.
    Chỉ hỗ trợ flat AND hoặc user_id+metadata.type matching.
    """
    if not filters:
        return results

    conditions: List[Dict[str, Any]] = filters.get("AND", [filters])
    out = []
    for mem in results:
        match = True
        for cond in conditions:
            for key, val in cond.items():
                if key == "user_id" and mem.get("user_id") != val:
                    match = False
                    break
                if key == "run_id" and mem.get("run_id") != val:
                    match = False
                    break
                if key == "metadata.type":
                    if mem.get("metadata", {}).get("type") != val:
                        match = False
                        break
            if not match:
                break
        if match:
            out.append(mem)
    return out


# ─────────────────────────────────────────────────────────────────────────────
# Module-level singleton
# ─────────────────────────────────────────────────────────────────────────────

memory_service = MemoryService()
