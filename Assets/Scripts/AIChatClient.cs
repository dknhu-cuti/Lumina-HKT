using System;
using System.Collections;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using UnityEngine;
using UnityEngine.InputSystem;

/// <summary>
/// AIChatClient — Cầu nối SSE giữa Unity và AI Backend (FastAPI).
/// 
/// FLOW:
///   SendMessage(text)
///     → POST /chat/stream với payload JSON
///     → Đọc SSE stream ngầm trên Thread riêng
///     → Parse từng chunk: "token" | "agent_response" | "done"
///     → Enqueue Action vào mainThreadQueue
///     → Update() drain queue → gọi các Event
/// 
/// EVENTS (subscribe từ script khác):
///   OnTokenReceived    → text_output.AppendStreamToken()
///   OnAgentResponse    → BGMPersistent + guardianmovement
///   OnStreamComplete   → text_output.OnStreamDone()
///   OnStreamError      → log + mở lại UI
/// </summary>
public class AIChatClient : MonoBehaviour
{
    // =========================================================================
    // SINGLETON
    // =========================================================================
    public static AIChatClient Instance { get; private set; }

    // =========================================================================
    // INSPECTOR SETTINGS
    // =========================================================================
    [Header("Backend Config")]
    [Tooltip("URL gốc của Backend. Ví dụ: http://localhost:8000")]
    public string backendBaseUrl = "http://localhost:8000";

    [Header("Player Session (điền từ PlayerPrefs sau khi login)")]
    public string playerId  = "";
    public string sessionId = "";

    [Header("Proactive Settings")]
    [Tooltip("Thời gian chờ (giây) trước khi Guardian chủ động hỏi thăm.")]
    public float idleTimeout = 60f;
    private float _idleTimer = 0f;
    private bool _canSendIdle = false;

    [Header("Scene References")]
    public text_output textOutput;
    public guardianmovement guardianScript;

    // =========================================================================
    // EVENTS
    // =========================================================================
    public event Action<string>            OnTokenReceived;
    public event Action<AgentResponseData> OnAgentResponse;
    public event Action                    OnStreamComplete;
    public event Action<string>            OnStreamError;

    // =========================================================================
    // INTERNAL STATE
    // =========================================================================
    private readonly ConcurrentQueue<Action> _mainThreadQueue = new ConcurrentQueue<Action>();
    private static readonly HttpClient       _httpClient      = new HttpClient();
    private CancellationTokenSource          _cts;
    private bool                             _isStreaming     = false;

    // =========================================================================
    // DATA MODELS — map 1-1 với Backend JSON
    // =========================================================================

    [Serializable]
    public class ChatRequestPayload
    {
        public string player_id;
        public string session_id;
        public string text;
        public string input_mode    = "text";
        public bool   is_system_event = false;
    }

    [Serializable]
    private class BaseChunk
    {
        public string type; // "token" | "agent_response" | "done"
    }

    [Serializable]
    private class TokenChunk
    {
        public string type;
        public string text;
    }

    [Serializable]
    private class AgentResponseChunk
    {
        public string            type; // "agent_response"
        public AgentResponseData data;
    }

    [Serializable]
    public class AgentResponseData
    {
        public string   text;
        public string[] texts; // Mảng các text chia nhỏ <= 95 ký tự
        public string   tone;
        public string   intent;
        public string   map_theme;
        public string   music_track;
        public string[] effects;
    }

    // =========================================================================
    // UNITY LIFECYCLE
    // =========================================================================

    void Awake()
    {
        if (Instance == null)
        {
            Instance = this;
            DontDestroyOnLoad(gameObject);
            _httpClient.Timeout = TimeSpan.FromSeconds(120);
        }
        else
        {
            Destroy(gameObject);
        }
    }

    void Start()
    {
        // Subscribe các event vào Manager tương ứng
        OnTokenReceived  += HandleToken;
        OnAgentResponse  += HandleAgentResponse;
        OnStreamComplete += HandleStreamComplete;
        OnStreamError    += HandleStreamError;

        // Load player/session từ PlayerPrefs nếu chưa set
        if (string.IsNullOrEmpty(playerId))
            playerId  = PlayerPrefs.GetString("player_id", "");
        if (string.IsNullOrEmpty(sessionId))
            sessionId = PlayerPrefs.GetString("session_id", "");

        Debug.Log($"<color=cyan>[AIChatClient]</color> Init — player: {playerId} | session: {sessionId}");

        // ── CHỦ ĐỘNG: Gửi sự kiện bắt đầu Session để Guardian chào hỏi ──
        if (!string.IsNullOrEmpty(playerId) && !string.IsNullOrEmpty(sessionId))
        {
            StartCoroutine(DelayedSessionStart());
        }
    }

    private IEnumerator DelayedSessionStart()
    {
        // Đợi 1 chút để các Manager (Text, BGM) khởi tạo xong
        yield return new WaitForSeconds(1f);
        Debug.Log("<color=cyan>[AIChatClient]</color> Sending SESSION_START event...");
        SendSystemEvent("[SYSTEM_EVENT]: SESSION_START");
        _canSendIdle = true;
    }

    void Update()
    {
        // ── Main Thread Dispatcher ──
        // Drain tất cả Action được Enqueue từ background thread
        while (_mainThreadQueue.TryDequeue(out Action action))
        {
            try { action?.Invoke(); }
            catch (Exception ex)
            {
                Debug.LogError($"[AIChatClient] Lỗi khi thực thi action trên Main Thread: {ex}");
            }
        }

        // ── IDLE TIMER: Guardian chủ động hỏi thăm nếu im lặng ──
        if (_canSendIdle && !_isStreaming)
        {
            _idleTimer += Time.deltaTime;
            if (_idleTimer >= idleTimeout)
            {
                _idleTimer = 0f;
                Debug.Log("<color=yellow>[AIChatClient]</color> Player idle for 60s. Sending IDLE event...");
                SendSystemEvent("[SYSTEM_EVENT]: PLAYER_IDLE_60S");
            }
        }

        // ── TEST MODE: Phím G gửi tin nhắn thử ──
        if (Keyboard.current != null && Keyboard.current.gKey.wasPressedThisFrame && !_isStreaming)
        {
            Debug.Log("<color=yellow>[TEST-G]</color> Gửi tin nhắn test...");
            SendMessage("Em cảm thấy buồn, mọi thứ đều không suôn sẻ.");
        }
    }

    void OnDestroy()
    {
        _cts?.Cancel();
        OnTokenReceived  -= HandleToken;
        OnAgentResponse  -= HandleAgentResponse;
        OnStreamComplete -= HandleStreamComplete;
        OnStreamError    -= HandleStreamError;
    }

    // =========================================================================
    // PUBLIC API
    // =========================================================================

    /// <summary>
    /// Gửi tin nhắn của người chơi lên Backend và bắt đầu nhận SSE stream.
    /// Gọi từ Button hoặc script khác.
    /// </summary>
    public new void SendMessage(string playerText)
    {
        if (_isStreaming)
        {
            Debug.LogWarning("[AIChatClient] Đang stream, bỏ qua request mới.");
            return;
        }

        ResetIdleTimer(); // Reset timer khi người chơi nhắn tin

        if (string.IsNullOrEmpty(playerId) || string.IsNullOrEmpty(sessionId))
        {
            Debug.LogError("[AIChatClient] player_id hoặc session_id trống! Hãy set sau khi login.");
            return;
        }

        _cts = new CancellationTokenSource();
        _ = StreamChatAsync(playerText, _cts.Token);
    }

    /// <summary>
    /// Gửi một sự kiện hệ thống (không reset timer để tránh lặp)
    /// </summary>
    private void SendSystemEvent(string eventTag)
    {
        if (_isStreaming) return;
        _cts = new CancellationTokenSource();
        _ = StreamChatAsync(eventTag, _cts.Token, true);
    }

    private void ResetIdleTimer()
    {
        _idleTimer = 0f;
    }

    /// <summary>
    /// Hủy stream đang chạy (dùng khi user thoát scene).
    /// </summary>
    public void CancelStream()
    {
        _cts?.Cancel();
        _isStreaming = false;
        Debug.Log("<color=yellow>[AIChatClient]</color> Stream đã bị hủy.");
    }

    // =========================================================================
    // ASYNC STREAM LOGIC (chạy ngầm, không chặn Main Thread)
    // =========================================================================

    private async Task StreamChatAsync(string playerText, CancellationToken token, bool isSystem = false)
    {
        _isStreaming = true;
        string url = $"{backendBaseUrl.TrimEnd('/')}/chat/stream";

        // 1. Tạo JSON payload
        var payload = new ChatRequestPayload
        {
            player_id       = playerId,
            session_id      = sessionId,
            text            = playerText,
            input_mode      = "text",
            is_system_event = isSystem
        };
        string jsonBody = JsonUtility.ToJson(payload);
        Debug.Log($"<color=cyan>[AIChatClient]</color> POST {url}\nPayload: {jsonBody}");

        try
        {
            // 2. Tạo HTTP request
            var request = new HttpRequestMessage(HttpMethod.Post, url);
            request.Content = new StringContent(jsonBody, Encoding.UTF8, "application/json");
            request.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("text/event-stream"));

            // 3. Gửi và nhận stream (ResponseHeadersRead = nhận ngay, không đợi body xong)
            var response = await _httpClient.SendAsync(
                request,
                HttpCompletionOption.ResponseHeadersRead,
                token
            );

            if (!response.IsSuccessStatusCode)
            {
                string errBody = await response.Content.ReadAsStringAsync();
                Enqueue(() => OnStreamError?.Invoke($"HTTP {(int)response.StatusCode}: {errBody}"));
                _isStreaming = false;
                return;
            }

            // 4. Đọc stream
            using var stream = await response.Content.ReadAsStreamAsync();
            using var reader = new System.IO.StreamReader(stream, Encoding.UTF8);

            var buffer = new StringBuilder();

            while (!reader.EndOfStream && !token.IsCancellationRequested)
            {
                string line = await reader.ReadLineAsync();

                if (line == null) break;

                // Dòng trống = phân cách chunk (SSE dùng \n\n)
                if (string.IsNullOrWhiteSpace(line))
                {
                    string chunk = buffer.ToString().Trim();
                    buffer.Clear();

                    if (!string.IsNullOrEmpty(chunk))
                        ProcessRawChunk(chunk);

                    continue;
                }

                // Bóc tiền tố "data: "
                if (line.StartsWith("data: "))
                    buffer.Append(line.Substring(6));
                else
                    buffer.Append(line);
            }

            // Xử lý phần còn lại trong buffer (nếu không có dòng trống cuối)
            string remaining = buffer.ToString().Trim();
            if (!string.IsNullOrEmpty(remaining))
                ProcessRawChunk(remaining);
        }
        catch (OperationCanceledException)
        {
            Debug.Log("<color=yellow>[AIChatClient]</color> Stream đã bị hủy bởi người dùng.");
        }
        catch (Exception ex)
        {
            Debug.LogError($"[AIChatClient] Lỗi khi stream: {ex}");
            Enqueue(() => OnStreamError?.Invoke(ex.Message));
        }
        finally
        {
            _isStreaming = false;
        }
    }

    // =========================================================================
    // CHUNK PARSER
    // =========================================================================

    private void ProcessRawChunk(string jsonString)
    {
        Debug.Log($"<color=grey>[SSE RAW]</color> {jsonString}");

        try
        {
            // Parse "type" trước để rẽ nhánh
            BaseChunk baseChunk = JsonUtility.FromJson<BaseChunk>(jsonString);
            if (baseChunk == null) return;

            switch (baseChunk.type)
            {
                case "token":
                    TokenChunk tokenChunk = JsonUtility.FromJson<TokenChunk>(jsonString);
                    if (tokenChunk != null && !string.IsNullOrEmpty(tokenChunk.text))
                    {
                        string capturedText = tokenChunk.text;
                        Enqueue(() => OnTokenReceived?.Invoke(capturedText));
                    }
                    break;

                case "agent_response":
                    AgentResponseChunk agentChunk = JsonUtility.FromJson<AgentResponseChunk>(jsonString);
                    if (agentChunk?.data != null)
                    {
                        AgentResponseData capturedData = agentChunk.data;
                        Enqueue(() => OnAgentResponse?.Invoke(capturedData));
                    }
                    break;

                case "done":
                    Enqueue(() => OnStreamComplete?.Invoke());
                    break;

                default:
                    Debug.LogWarning($"[AIChatClient] Chunk type không xác định: '{baseChunk.type}'");
                    break;
            }
        }
        catch (Exception ex)
        {
            Debug.LogError($"[AIChatClient] Lỗi parse chunk: {ex.Message}\nRaw: {jsonString}");
        }
    }

    // =========================================================================
    // HELPER: Thread-safe Enqueue
    // =========================================================================

    private void Enqueue(Action action)
    {
        _mainThreadQueue.Enqueue(action);
    }

    // =========================================================================
    // EVENT HANDLERS — Kết nối Events vào các Manager
    // =========================================================================

    private void HandleToken(string tokenText)
    {
        ResetIdleTimer(); // Có chữ về là reset timer
        if (textOutput != null)
            textOutput.AppendStreamToken(tokenText);
        else
            Debug.LogWarning("[AIChatClient] textOutput chưa được gán trong Inspector!");
    }

    private void HandleAgentResponse(AgentResponseData data)
    {
        Debug.Log($"<color=magenta>[AIChatClient]</color> AgentResponse — tone: {data.tone} | music: {data.music_track} | theme: {data.map_theme}");

        // 1. Đổi nhạc
        if (BGMPersistent.Instance != null)
            BGMPersistent.Instance.ChangeTrack(data.music_track);
        else
            Debug.LogWarning("[AIChatClient] BGMPersistent.Instance là null!");

        // 2. Đổi cảm xúc Guardian
        if (guardianScript != null)
        {
            string emotion = MapToneToEmotion(data.tone);
            guardianScript.ChangeEmotion(emotion);
        }
        else
        {
            Debug.LogWarning("[AIChatClient] guardianScript chưa được gán trong Inspector!");
        }

        // 3. Đẩy list text chia cắt <= 95 char vào messageQueue để hiển thị lần lượt báo Click
        if (textOutput != null && data.texts != null && data.texts.Length > 0)
        {
            // Bật chatbox lên
            if (!textOutput.chatBoxCanvasGroup.blocksRaycasts)
            {
                textOutput.StartCoroutine(textOutput.FadeCanvasGroup(0f, 1f, textOutput.fadeDuration));
            }

            foreach (string t in data.texts)
            {
                textOutput.messageQueue.Enqueue(t);
                Debug.Log($"<color=green>[QUEUE]</color> Enqueued: \"{t}\"");
            }

            // Gọi DisplaySequence của Batch Mode để xử lý gõ từng chữ & Click next text
            if (!textOutput.isDisplaySequenceRunning)
            {
                textOutput.StartCoroutine(textOutput.DisplaySequence());
            }
        }
    }

    private void HandleStreamComplete()
    {
        Debug.Log("<color=green>[AIChatClient]</color> Stream hoàn tất (done).");
        // Bỏ gọi textOutput.OnStreamDone() vì giờ DisplaySequence tự Fade Out khi hết mảng texts.
        // Chỉ cần mở khoá Input field ở ChatManager.
        // ChatManager đang gán vào event OnStreamComplete nên nó sẽ tự unclock input!
    }

    private void HandleStreamError(string errorMsg)
    {
        Debug.LogError($"[AIChatClient] Stream Error: {errorMsg}");
        // TODO: Thêm logic mở lại UI hoặc hiện thông báo lỗi cho người chơi
    }

    // =========================================================================
    // HELPER: Chuyển "tone" từ Backend → "emotion" cho Guardian
    // =========================================================================

    private static string MapToneToEmotion(string tone)
    {
        switch (tone?.ToLower())
        {
            case "sad_general":
            case "sad_that_tinh":
                return "sad";
            case "joy":
            case "motivated":
                return "joy";
            default:
                return "normal";
        }
    }
}
