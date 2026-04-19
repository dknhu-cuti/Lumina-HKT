# Unity Integration & Data Import Guide

This guide will help the Front-End / Unity Team reliably connect the game engine to the Thấu Cảm Python Backend (powered by FastAPI and Supabase).

---

## 1. Authentication Flow

Unity must authenticate players or create new user identifiers before any chat or memory logging can occur.

### A. Automatic Player Registration
You don't need a UI for registration unless it's part of your game flow. You can auto-generate a username when the game runs and invoke the registration endpoint:

```http
POST /auth/signup
Content-Type: application/json

{
    "username": "User_12345",
    "password": "auto_generated_or_user_password",
    "age": 22,
    "gender": "male"
}
```
**Response:**
```json
{
    "player_id": "02f365b0-17a6-4790-94c4-1257a56b52df"
}
```
*Save this `player_id` locally in Unity (e.g., `PlayerPrefs`).*

### B. Returning Player Sign-In
If a player already registered locally, you can load their ID:
```http
POST /auth/signin
Content-Type: application/json

{
    "username": "User_12345",
    "password": "auto_generated_or_user_password"
}
```
**Response:** Complete Profile Object (including `psychological_profile` map).

---

## 2. Session Kickoff

Once registered, a specific playing session must be started to track the current psychological state.

```http
POST /session/start
Content-Type: application/json

{
    "player_id": "02f365b0-17a6-4790-94c4-1257a56b52df"
}
```
**Response:**
```json
{
    "session_id": "8bb319c5-68ff-4516-9ea3-9bd5e0649734"
}
```
*Save this `session_id` locally in Unity for the duration of the play session.*

---

## 3. Chat and Real-time Stream Integration (SSE)

We use Server-Sent Events (SSE) so that Unity can display text with a typewriter effect dynamically as the LLM orchestrator processes it. Unity will connect to:

```http
POST /chat/stream
Content-Type: application/json

{
    "session_id": "8bb319c5-68ff-4516-9ea3-9bd5e0649734",
    "player_id": "02f365b0-17a6-4790-94c4-1257a56b52df",
    "text": "Mình cảm thấy hơi buồn vì chuyện gia đình.",
    "input_mode": "text"
}
```

### Server-Sent Events (SSE) Processing in Unity
Your C# Unity script parsing the stream should listen for chunks looking like:
1. **Tokens (Text Chunks)**
   ```json
   data: {"type": "token", "text": "Mình "}
   ```
2. **Final Payload Update (Map + Emotions)**
   Once the text finishes streaming, you will receive the structural update for the weather map and Guardian's formal status:
   ```json
   data: {"type": "agent_response", "data": {"text": "Mình...", "tone": "sad_general", "intent": "validate_emotion", "map_theme": "rainy", "music_track": "sad_general", "effects": ["light_rain"]}}
   ```
3. **Stream End**
   ```json
   data: {"type": "done"}
   ```

---

## 4. Triggering Proactive / Idle Guardian Events

If the player lingers or the game first starts, Unity should ping the LLM using the *exact same stream endpoint* with the following literal keywords:

- **Game Start Greeting:** Send `[SYSTEM_EVENT]: SESSION_START` as the `"text"`. The Forest Guardian will look at long-term memory to greet the player interactively.
- **Player Idle:** If the player provides zero actions for 60 seconds, send `[SYSTEM_EVENT]: PLAYER_IDLE_60S`. The Guardian will comfort them.

---

## 5. Terminating the Encounter

When the player exits the game or completes the loop:

```http
POST /session/player/{player_id}/session-end
Content-Type: application/json

{
    "session_id": "8bb319c5-68ff-4516-9ea3-9bd5e0649734",
    "session_summary": "Người chơi kết thúc game sau 20 phút.",
    "is_successful": true,
    "duration_seconds": 1200
}
```
*(This triggers Mem0 to sync events to the long-term vector database automatically).*

---

## 6. How to Import Real Base Data

Since the system is now strictly running through **Supabase**, importing real data (such as sample dialogue bases or initial profiling data) is straightforward:

1. **Dashboard CSV Import:** Go to https://xmnhuysrusrkdyjsrmxn.supabase.co → Log in → *Table Editor*. Click on `players` or `session_memo`, and select *Insert > Import data from CSV*.
2. **Python Scripts (Recommended):** Use `python-dotenv` with the FastAPI configuration. Reference the `backend/.env` file and use the official `supabase-py` package to run batch scripts manipulating data directly.
3. **REST API Import:** The Supabase endpoint natively handles massive bulk payload inserts if Unity or your external C# tool needs to bootstrap 1000s of generic vectors initially without touching Python.
