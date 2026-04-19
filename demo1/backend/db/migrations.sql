-- ═══════════════════════════════════════════════════════════════════════════════
-- Lumina DB Schema
-- Tables: accounts, players, therapy_sessions, emotion_and_crisis_logs,
--         session_contexts, vector_memories
-- ═══════════════════════════════════════════════════════════════════════════════

-- Step 1: Enable pgvector extension via Supabase Dashboard → Extensions
-- (Cannot be created via SQL client; must be toggled in the UI)


-- ═══════════════════════════════════════════════════════════════════════════════
-- BẢNG 0: accounts (Tài khoản hệ thống - Authentication)
-- ═══════════════════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS accounts (
    player_id   UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    username    TEXT        UNIQUE NOT NULL,
    password_hash TEXT      NOT NULL,
    created_at  TIMESTAMP   NOT NULL DEFAULT NOW(),
    last_login  TIMESTAMP
);


-- ═══════════════════════════════════════════════════════════════════════════════
-- BẢNG 1: players (Hồ sơ người chơi - Persistent Memory)
-- ═══════════════════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS players (
    player_id           UUID        PRIMARY KEY REFERENCES accounts(player_id) ON DELETE CASCADE,
    nickname            TEXT,
    age                 INTEGER,
    "Gender"            TEXT,
    preferred_pronoun   TEXT,
    healing_goal        TEXT,
    bonding_level       INTEGER     DEFAULT 1,
    psychological_profile JSONB     DEFAULT '{}'::jsonb,
    implicit_facts      JSONB       DEFAULT '{}'::jsonb,
    created_at          TIMESTAMP   NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMP   NOT NULL DEFAULT NOW()
);


-- ═══════════════════════════════════════════════════════════════════════════════
-- BẢNG 2: therapy_sessions (Nhật ký Phiên - Long-Term Archival)
-- ═══════════════════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS therapy_sessions (
    session_id          UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    player_id           UUID        REFERENCES players(player_id) ON DELETE CASCADE,
    started_at          TIMESTAMP   NOT NULL DEFAULT NOW(),
    ended_at            TIMESTAMP,
    session_summary     TEXT,
    outcome_status      TEXT,
    intervention_used   TEXT,
    is_successful       BOOLEAN
);

CREATE INDEX IF NOT EXISTS idx_therapy_sessions_player_started
    ON therapy_sessions(player_id, started_at DESC);

CREATE INDEX IF NOT EXISTS idx_therapy_sessions_ended
    ON therapy_sessions(ended_at DESC)
    WHERE ended_at IS NOT NULL;


-- ═══════════════════════════════════════════════════════════════════════════════
-- BẢNG 3: emotion_and_crisis_logs (Nhật ký Cảm xúc - Long-Term Analytics)
-- ═══════════════════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS emotion_and_crisis_logs (
    log_id              UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id          UUID        REFERENCES therapy_sessions(session_id) ON DELETE CASCADE,
    player_id           UUID        REFERENCES players(player_id) ON DELETE CASCADE,
    plutchik_scores     JSONB,
    crisis_level        TEXT,
    trigger_event       TEXT,
    cognitive_distortion TEXT,
    logged_at           TIMESTAMP   NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_emotion_logs_player_logged
    ON emotion_and_crisis_logs(player_id, logged_at DESC);

CREATE INDEX IF NOT EXISTS idx_emotion_logs_session_logged
    ON emotion_and_crisis_logs(session_id, logged_at DESC);


-- ═══════════════════════════════════════════════════════════════════════════════
-- SHORT-TERM MEMORY: session_contexts (Trạng thái phiên hiện tại)
-- ═══════════════════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS session_contexts (
    session_id          UUID        PRIMARY KEY REFERENCES therapy_sessions(session_id) ON DELETE CASCADE,
    player_id           UUID        REFERENCES players(player_id) ON DELETE CASCADE,
    -- Nhóm Trạng thái Tâm lý
    current_emotion     VARCHAR(50),
    crisis_level        VARCHAR(20),
    -- Nhóm Nội dung Câu chuyện
    main_topic          VARCHAR(100),
    key_entities        JSONB       DEFAULT '{}'::jsonb,
    trigger_event       TEXT,
    -- Nhóm Định hướng Hội thoại
    user_intent         VARCHAR(100),
    cognitive_distortion VARCHAR(50),
    created_at          TIMESTAMP   DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_session_contexts_player
    ON session_contexts(player_id, created_at DESC);


-- ═══════════════════════════════════════════════════════════════════════════════
-- BẢNG 4: vector_memories (Kho lưu trữ Ý nghĩa - Long-Term Semantic)
-- Note: nếu dùng Mem0 + pgvector plugin, bảng này được tạo tự động.
-- ═══════════════════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS vector_memories (
    memory_id   UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    player_id   UUID        NOT NULL REFERENCES players(player_id) ON DELETE CASCADE,
    content     TEXT        NOT NULL,
    embedding   vector(384) NOT NULL,
    metadata    JSONB       DEFAULT '{}'::jsonb,
    created_at  TIMESTAMP   NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMP   NOT NULL DEFAULT NOW()
);

-- Index cho similarity search (pgvector)
CREATE INDEX IF NOT EXISTS idx_vector_memories_embedding
    ON vector_memories USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);

-- Index cho player-scoped queries
CREATE INDEX IF NOT EXISTS idx_vector_memories_player_created
    ON vector_memories(player_id, created_at DESC);
