using UnityEngine;
using UnityEngine.InputSystem;
using System.Collections;
using System.Collections.Generic;
using System.Text.RegularExpressions;
using TMPro;

public class text_output : MonoBehaviour
{
    [Header("UI References")]
    public CanvasGroup chatBoxCanvasGroup;
    public TextMeshProUGUI chatText;

    [Header("Settings")]
    [Tooltip("Time in seconds for the fade in/out animation.")]
    public float fadeDuration = 0.5f;

    [Tooltip("Delay in seconds between each character during the typewriter effect.")]
    public float typingSpeed = 0.03f;

    // =========================================================================
    // ██  TEST SECTION — XÓA KHI KẾT NỐI AGENT THẬT  ██
    // =========================================================================
    [Header("── TEST MODE (Xóa sau khi kết nối Agent) ──")]
    [Tooltip("Bấm T = test JSON parsing. Bấm Y = test trực tiếp (bỏ qua JSON).")]
    [TextArea(3, 6)]
    public string testJsonData =
        "[{\"text\": \"Xin chào, lữ khách... Ta đã đợi ngươi rất lâu rồi.\"}, " +
         "{\"text\": \"Khu rừng này ẩn chứa nhiều bí mật. Hãy cẩn thận nhé.\"}, " +
         "{\"text\": \"Hãy nói cho ta nghe, hôm nay ngươi cảm thấy thế nào?\"}]";

    void LateUpdate()
    {
        if (Keyboard.current == null) return;

        // Bấm T để test — parse JSON từ testJsonData (public string trong Inspector)
        if (Keyboard.current.tKey.wasPressedThisFrame && !isDisplaySequenceRunning)
        {
            Debug.Log("<color=cyan>[TEST-T]</color> Gọi ReceiveAIResponse với testJsonData...");
            Debug.Log("<color=cyan>[TEST-T]</color> Nội dung: " + testJsonData);
            ReceiveAIResponse(testJsonData);
        }

        // Bấm Y để test trực tiếp (bỏ qua JSON, dùng để debug)
        if (Keyboard.current.yKey.wasPressedThisFrame && !isDisplaySequenceRunning)
        {
            Debug.Log("<color=yellow>[TEST-Y]</color> Direct enqueue (bypass JSON)");
            messageQueue.Enqueue("Test message — direct enqueue works!");
            StartCoroutine(DisplaySequence());
        }
    }

    /// <summary>
    /// Right-click trên component trong Inspector → Test AI Response
    /// </summary>
    [ContextMenu("▶ Test AI Response")]
    private void TestFromInspector()
    {
        if (!Application.isPlaying)
        {
            Debug.LogWarning("[TEST] Chỉ chạy được trong Play Mode!");
            return;
        }
        Debug.Log("<color=cyan>[TEST]</color> Sending test JSON from Inspector context menu.");
        ReceiveAIResponse(testJsonData);
    }
    // =========================================================================
    // ██  HẾT TEST SECTION  ██
    // =========================================================================

    // --- Internal State ---
    public Queue<string> messageQueue = new Queue<string>();
    public bool isDisplaySequenceRunning = false;
    private bool isTyping = false;
    private bool skipRequested = false;

    // --- Streaming State (dùng bởi AIChatClient) ---
    private bool isStreamingMode = false;       // true khi đang nhận token SSE
    private Coroutine streamWaitClickCoroutine = null;

    void Start()
    {
        // Ensure the chat box starts fully hidden
        if (chatBoxCanvasGroup != null)
        {
            chatBoxCanvasGroup.alpha = 0f;
            chatBoxCanvasGroup.blocksRaycasts = false;
            Debug.Log("<color=green>[INIT]</color> chatBoxCanvasGroup found. Alpha set to 0.");
        }
        else
        {
            Debug.LogError("<color=red>[INIT]</color> chatBoxCanvasGroup is NULL! Drag it in the Inspector.");
        }

        if (chatText != null)
        {
            chatText.text = "";
            Debug.Log("<color=green>[INIT]</color> chatText found. Text cleared.");
        }
        else
        {
            Debug.LogError("<color=red>[INIT]</color> chatText is NULL! Drag it in the Inspector.");
        }
    }

    // =========================================================================
    // PUBLIC API — STREAMING MODE (Dùng bởi AIChatClient.cs)
    // =========================================================================

    /// <summary>
    /// Gọi từ AIChatClient khi nhận mỗi token SSE (type: "token").
    /// Nối thẳng vào cuối chatText.text — không cần queue, không cần click.
    /// Tự động bật chatbox nếu đang ẩn.
    /// </summary>
    public void AppendStreamToken(string tokenText)
    {
        if (string.IsNullOrEmpty(tokenText)) return;

        // Bật chatbox lần đầu tiên nhận token
        if (!isStreamingMode)
        {
            isStreamingMode = true;
            chatText.text = "";

            // Fade in nếu đang ẩn
            if (chatBoxCanvasGroup != null && chatBoxCanvasGroup.alpha < 0.01f)
                StartCoroutine(FadeCanvasGroup(0f, 1f, fadeDuration));

            Debug.Log("<color=cyan>[text_output]</color> Bắt đầu Streaming Mode.");
        }

        // Nối token vào cuối (hiệu ứng rẹt rẹt)
        chatText.text += tokenText;
    }

    /// <summary>
    /// Gọi từ AIChatClient khi nhận tín hiệu "done".
    /// → Đợi người chơi click chuột → Fade out.
    /// </summary>
    public void OnStreamDone()
    {
        if (!isStreamingMode)
        {
            Debug.LogWarning("[text_output] OnStreamDone() gọi nhưng không ở Streaming Mode.");
            return;
        }

        Debug.Log("<color=green>[text_output]</color> Stream Done — chờ click để fade out.");

        // Dừng coroutine cũ nếu đang chạy
        if (streamWaitClickCoroutine != null)
            StopCoroutine(streamWaitClickCoroutine);

        streamWaitClickCoroutine = StartCoroutine(StreamDoneSequence());
    }

    private IEnumerator StreamDoneSequence()
    {
        // Chờ click chuột
        yield return StartCoroutine(WaitForClick());

        // Fade out
        yield return StartCoroutine(FadeCanvasGroup(1f, 0f, fadeDuration));
        chatText.text = "";

        // Reset state
        isStreamingMode = false;
        streamWaitClickCoroutine = null;

        Debug.Log("<color=cyan>[text_output]</color> Streaming Mode reset xong.");
    }

    // =========================================================================
    // PUBLIC API — BATCH MODE (Cũ, giữ nguyên để test)
    // =========================================================================

    /// <summary>
    /// Receives the raw JSON string from the AI agent, extracts all "text" values,
    /// enqueues them, and kicks off the display sequence if not already running.
    /// 
    /// Expected JSON format (example):
    /// { "text": "Hello, traveler." }
    /// or an array:
    /// [{ "text": "Line one." }, { "text": "Line two." }]
    /// </summary>
    public void ReceiveAIResponse(string jsonString)
    {
        Debug.Log("<color=white>[API]</color> ReceiveAIResponse called. Input length: " + jsonString.Length);

        // --- 1. Trích xuất văn bản hội thoại ---
        List<string> extractedTexts = ExtractTextValues(jsonString);

        if (extractedTexts.Count > 0)
        {
            foreach (string t in extractedTexts)
            {
                messageQueue.Enqueue(t);
                Debug.Log("<color=green>[QUEUE]</color> Enqueued: \"" + t + "\"");
            }

            if (!isDisplaySequenceRunning)
            {
                Debug.Log("<color=green>[FLOW]</color> Starting DisplaySequence coroutine...");
                StartCoroutine(DisplaySequence());
            }
        }

        // --- 2. Trích xuất map_theme (MỚI) ---
        string mapTheme = ExtractMapTheme(jsonString);
        if (!string.IsNullOrEmpty(mapTheme))
        {
            Debug.Log("<color=cyan>[API]</color> Extracted mapTheme: " + mapTheme);
            if (EnvironmentManager.Instance != null)
            {
                EnvironmentManager.Instance.ChangeTheme(mapTheme);
            }
        }
    }

    /// <summary>
    /// Trích xuất giá trị của key "map_theme" từ chuỗi JSON.
    /// </summary>
    private string ExtractMapTheme(string json)
    {
        string searchKey = "\"map_theme\"";
        int keyIndex = json.IndexOf(searchKey);
        if (keyIndex == -1) return null;

        int colonIndex = json.IndexOf(':', keyIndex + searchKey.Length);
        if (colonIndex == -1) return null;

        int openQuote = json.IndexOf('"', colonIndex + 1);
        if (openQuote == -1) return null;

        // Tìm dấu ngoặc kép đóng (tạm thời không xử lý ký tự escape cho tên theme)
        int closeQuote = json.IndexOf('"', openQuote + 1);
        if (closeQuote == -1) return null;

        return json.Substring(openQuote + 1, closeQuote - openQuote - 1);
    }


    // =========================================================================
    // JSON PARSING (simple string-based — no regex)
    // =========================================================================

    /// <summary>
    /// Extracts all string values associated with the "text" key in the JSON string.
    /// Uses simple string search instead of regex for reliability.
    /// </summary>
    private List<string> ExtractTextValues(string json)
    {
        List<string> results = new List<string>();
        string searchKey = "\"text\"";

        int searchFrom = 0;
        while (searchFrom < json.Length)
        {
            // Find "text"
            int keyIndex = json.IndexOf(searchKey, searchFrom);
            if (keyIndex == -1) break;

            // Find the colon after the key
            int colonIndex = json.IndexOf(':', keyIndex + searchKey.Length);
            if (colonIndex == -1) break;

            // Find the opening quote of the value
            int openQuote = json.IndexOf('"', colonIndex + 1);
            if (openQuote == -1) break;

            // Find the closing quote (handle escaped quotes)
            int closeQuote = openQuote + 1;
            while (closeQuote < json.Length)
            {
                if (json[closeQuote] == '"' && json[closeQuote - 1] != '\\')
                {
                    break;
                }
                closeQuote++;
            }

            if (closeQuote < json.Length)
            {
                string value = json.Substring(openQuote + 1, closeQuote - openQuote - 1);
                // Unescape common sequences
                value = value.Replace("\\\"", "\"");
                value = value.Replace("\\n", "\n");
                value = value.Replace("\\\\", "\\");
                results.Add(value);
                Debug.Log("<color=magenta>[PARSE]</color> Extracted: \"" + value + "\"");
            }

            searchFrom = closeQuote + 1;
        }

        Debug.Log("<color=magenta>[PARSE]</color> Total extracted: " + results.Count);
        return results;
    }

    // =========================================================================
    // DISPLAY SEQUENCE COROUTINE (master flow)
    // =========================================================================

    /// <summary>
    /// Master coroutine that orchestrates the full display lifecycle:
    /// Fade In → (Type → Wait Click → Next or Fade Out) loop.
    /// </summary>
    public IEnumerator DisplaySequence()
    {
        isDisplaySequenceRunning = true;

        // --- STEP 1: Fade In ---
        chatText.text = "";  // Text must be empty during fade in
        yield return StartCoroutine(FadeCanvasGroup(0f, 1f, fadeDuration));

        // --- Process queue ---
        while (messageQueue.Count > 0)
        {
            string currentMessage = messageQueue.Dequeue();

            // --- STEP 2: Typewriter Effect ---
            yield return StartCoroutine(TypeText(currentMessage));

            // --- STEP 4: Await click to proceed ---
            yield return StartCoroutine(WaitForClick());

            // --- STEP 5: Loop or Fade Out ---
            if (messageQueue.Count > 0)
            {
                // More messages remain — clear text only, do NOT fade
                chatText.text = "";
            }
            // If queue is empty, the while-loop will exit naturally
        }

        // --- STEP 5 (exit): Fade Out ---
        yield return StartCoroutine(FadeCanvasGroup(1f, 0f, fadeDuration));
        chatText.text = "";

        isDisplaySequenceRunning = false;
    }

    // =========================================================================
    // TYPEWRITER EFFECT
    // =========================================================================

    /// <summary>
    /// Displays text character by character. Can be skipped via mouse click (Step 3).
    /// </summary>
    private IEnumerator TypeText(string fullText)
    {
        isTyping = true;
        skipRequested = false;
        chatText.text = "";

        for (int i = 0; i < fullText.Length; i++)
        {
            // --- STEP 3: Skip check ---
            if (skipRequested)
            {
                break;
            }

            chatText.text += fullText[i];
            yield return new WaitForSeconds(typingSpeed);
        }

        // Whether skipped or finished naturally, show the full text
        chatText.text = fullText;
        isTyping = false;
        skipRequested = false;
    }

    // =========================================================================
    // CLICK DETECTION
    // =========================================================================

    /// <summary>
    /// Waits until the player clicks the mouse button (left click).
    /// </summary>
    private IEnumerator WaitForClick()
    {
        // Wait one frame first to avoid catching the same click that skipped typing
        yield return null;

        while (Mouse.current == null || !Mouse.current.leftButton.wasPressedThisFrame)
        {
            yield return null;
        }
    }

    void Update()
    {
        // --- STEP 3: If typing is in progress and player clicks, request skip ---
        if (isTyping && Mouse.current != null && Mouse.current.leftButton.wasPressedThisFrame)
        {
            skipRequested = true;
        }
    }

    // =========================================================================
    // FADE UTILITY
    // =========================================================================

    /// <summary>
    /// Smoothly interpolates CanvasGroup.alpha from startAlpha to targetAlpha
    /// over the specified duration. Guarantees the final value is exact.
    /// </summary>
    public IEnumerator FadeCanvasGroup(float startAlpha, float targetAlpha, float duration)
    {
        if (chatBoxCanvasGroup == null)
        {
            Debug.LogError("[text_output] chatBoxCanvasGroup is not assigned!");
            yield break;
        }

        float elapsed = 0f;
        chatBoxCanvasGroup.alpha = startAlpha;

        while (elapsed < duration)
        {
            elapsed += Time.deltaTime;
            float t = Mathf.Clamp01(elapsed / duration);
            // Smooth-step for a more polished feel
            t = t * t * (3f - 2f * t);
            chatBoxCanvasGroup.alpha = Mathf.Lerp(startAlpha, targetAlpha, t);
            yield return null;
        }

        // Ensure we land on the exact target value
        chatBoxCanvasGroup.alpha = targetAlpha;
        chatBoxCanvasGroup.blocksRaycasts = targetAlpha > 0f;
    }
}
