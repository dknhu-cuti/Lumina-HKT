using UnityEngine;
using System.Collections;
using TMPro;
using UnityEngine.InputSystem;
using UnityEngine.UI;

public class ChatManager : MonoBehaviour
{
    [Header("Giao diện UI")]
    public TMP_InputField playerInputField;

    [Tooltip("(Tuỳ chọn) Nút Gửi — sẽ bị disable khi AI đang trả lời.")]
    public Button sendButton;

    [Header("In-Game Debug")]
    public TextMeshProUGUI inGameDebugText;

    [Header("Khu vực Test")]
    public string savedMessage;

    [Header("Test IDs (để trống nếu dùng Login bình thường)")]
    [Tooltip("Điền player_id tạm để test trực tiếp scene mà không cần Login.")]
    public string testPlayerId  = "test_player_1";
    [Tooltip("Điền session_id tạm để test trực tiếp scene mà không cần Login.")]
    public string testSessionId = "test_session_1";

    // ── Trạng thái ──
    private bool _isWaitingForAI = false;

    // ===========================================================
    // LIFECYCLE
    // ===========================================================

    void OnEnable()
    {
        if (playerInputField != null)
            playerInputField.onSubmit.AddListener(OnInputSubmit);

        // Lắng nghe events từ AIChatClient để biết khi nào AI xong
        if (AIChatClient.Instance != null)
        {
            AIChatClient.Instance.OnStreamComplete += HandleAIDone;
            AIChatClient.Instance.OnStreamError    += HandleAIError;
        }
    }

    void OnDisable()
    {
        if (playerInputField != null)
            playerInputField.onSubmit.RemoveListener(OnInputSubmit);

        if (AIChatClient.Instance != null)
        {
            AIChatClient.Instance.OnStreamComplete -= HandleAIDone;
            AIChatClient.Instance.OnStreamError    -= HandleAIError;
        }
    }

    // ===========================================================
    // INPUT SUBMIT — khi user bấm Enter
    // ===========================================================

    /// <summary>
    /// Được gọi tự động khi user bấm Enter trong input field.
    /// → Lưu tin, gửi lên AIChatClient, khoá input.
    /// </summary>
    private void OnInputSubmit(string text)
    {
        if (string.IsNullOrWhiteSpace(text))
        {
            StartCoroutine(KeepFocus());
            return;
        }

        // Đang chờ AI → bỏ qua
        if (_isWaitingForAI)
        {
            Debug.LogWarning("[ChatManager] Đang chờ AI trả lời, bỏ qua input mới.");
            return;
        }

        savedMessage = text;
        Debug.Log("[ChatManager] Người chơi nhập: " + savedMessage);

        // Debug UI
        if (inGameDebugText != null)
            inGameDebugText.text = "Bạn: " + savedMessage;

        // Xoá input và khoá lại
        playerInputField.text = "";
        SetInputLocked(true);

        // ── GỬI LÊN BACKEND QUA AIChatClient ──
        // Nếu chưa có (vd: test trực tiếp Scene mà bỏ qua Login), tự tạo một cái
        if (AIChatClient.Instance == null)
        {
            Debug.LogWarning("[ChatManager] AIChatClient.Instance là null — tự tạo mới để test.");
            GameObject go = new GameObject("AIChatClient");
            AIChatClient client = go.AddComponent<AIChatClient>();
            
            // Tự động tìm và gán các thành phần trong scene
            client.textOutput = Object.FindAnyObjectByType<text_output>();
            client.guardianScript = Object.FindAnyObjectByType<guardianmovement>();
        }

        if (AIChatClient.Instance != null)
        {
            // Subscribe lại nếu chưa (vì vừa tạo mới)
            if (!_subscribedToAI)
            {
                AIChatClient.Instance.OnStreamComplete += HandleAIDone;
                AIChatClient.Instance.OnStreamError    += HandleAIError;
                _subscribedToAI = true;
            }

            // Inject player_id / session_id nếu chưa có
            // Ưu tiên: PlayerPrefs (từ Login) > testPlayerId/testSessionId (để test)
            if (string.IsNullOrEmpty(AIChatClient.Instance.playerId))
            {
                string pid = PlayerPrefs.GetString("player_id", "");
                AIChatClient.Instance.playerId  = string.IsNullOrEmpty(pid) ? testPlayerId  : pid;
                Debug.Log("[ChatManager] Set playerId = " + AIChatClient.Instance.playerId);
            }
            if (string.IsNullOrEmpty(AIChatClient.Instance.sessionId))
            {
                string sid = PlayerPrefs.GetString("session_id", "");
                AIChatClient.Instance.sessionId = string.IsNullOrEmpty(sid) ? testSessionId : sid;
                Debug.Log("[ChatManager] Set sessionId = " + AIChatClient.Instance.sessionId);
            }

            AIChatClient.Instance.SendMessage(savedMessage);
        }
        else
        {
            Debug.LogError("[ChatManager] Không thể tạo AIChatClient! Kiểm tra lại script.");
            SetInputLocked(false);
            StartCoroutine(KeepFocus());
        }
    }

    // ===========================================================
    // FALLBACK: bắt Enter thủ công nếu onSubmit không fire
    // ===========================================================

    void Update()
    {
        if (playerInputField != null && playerInputField.isFocused && Keyboard.current != null)
        {
            if (Keyboard.current.enterKey.wasPressedThisFrame || Keyboard.current.numpadEnterKey.wasPressedThisFrame)
            {
                if (!string.IsNullOrWhiteSpace(playerInputField.text))
                    OnInputSubmit(playerInputField.text);
            }
        }

        // Subscribe muộn (AIChatClient có thể Awake sau ChatManager)
        if (!_subscribedToAI && AIChatClient.Instance != null)
        {
            AIChatClient.Instance.OnStreamComplete += HandleAIDone;
            AIChatClient.Instance.OnStreamError    += HandleAIError;
            _subscribedToAI = true;
        }
    }

    private bool _subscribedToAI = false;

    // ===========================================================
    // CALLBACKS TỪ AIChatClient
    // ===========================================================

    /// <summary>AI trả lời xong → Mở lại input.</summary>
    private void HandleAIDone()
    {
        Debug.Log("[ChatManager] AI done — mở lại input.");
        SetInputLocked(false);
        // Không gọi KeepFocus() ở đây vì text_output vẫn đang hiển thị;
        // người chơi cần click để đóng chatbox trước.
    }

    /// <summary>AI bị lỗi → Mở lại input và thông báo.</summary>
    private void HandleAIError(string errorMsg)
    {
        Debug.LogError("[ChatManager] AI Error: " + errorMsg);
        SetInputLocked(false);

        if (inGameDebugText != null)
            inGameDebugText.text = "⚠ Lỗi kết nối: " + errorMsg;
    }

    // ===========================================================
    // HELPER
    // ===========================================================

    /// <summary>Khoá/mở input field và nút gửi.</summary>
    private void SetInputLocked(bool locked)
    {
        _isWaitingForAI = locked;

        if (playerInputField != null)
        {
            playerInputField.interactable = !locked;
            if (!locked)
                StartCoroutine(KeepFocus());
        }

        if (sendButton != null)
            sendButton.interactable = !locked;
    }

    IEnumerator KeepFocus()
    {
        yield return null;
        if (playerInputField != null && playerInputField.interactable)
        {
            playerInputField.ActivateInputField();
            playerInputField.MoveTextEnd(false);
        }
    }
}