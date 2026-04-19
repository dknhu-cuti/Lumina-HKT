using System;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
using TMPro;

/// <summary>
/// Gắn vào Canvas cha của 2 InputField (username + password).
/// Khi nhấn nút đăng nhập, gọi BackendManager.SignIn để kiểm tra tài khoản trên cloud.
///   - Tài khoản không tồn tại  → xóa cả 2 ô input
///   - Mật khẩu sai             → chỉ xóa ô mật khẩu
///   - Đăng nhập thành công     → load tiến trình rồi chuyển cảnh targetSceneName
/// </summary>
public class user_and_password_log_in : MonoBehaviour
{
    // ────────────────────────────────────────────────────────────
    // Event tĩnh: bất kỳ Manager nào cũng có thể subscribe để
    // nhận player_id và restore tiến trình khi đăng nhập thành công.
    // Ví dụ:  user_and_password_log_in.OnPlayerLoggedIn += MyManager.LoadProgress;
    // ────────────────────────────────────────────────────────────
    public static event Action<string> OnPlayerLoggedIn;

    [Header("Nút Đăng Nhập")]
    [Tooltip("Kéo thả Button đăng nhập vào đây — script tự gắn sự kiện onClick")]
    public Button loginButton;

    [Header("UI InputFields")]
    [Tooltip("InputField nhập tên tài khoản")]
    public TMP_InputField usernameField;

    [Tooltip("InputField nhập mật khẩu")]
    public TMP_InputField passwordField;

    [Header("Scene Đích")]
    [Tooltip("Tên scene sẽ chuyển đến khi đăng nhập thành công")]
    public string targetSceneName = "scene1";

    [Header("Phản hồi UI (tùy chọn)")]
    [Tooltip("Text hiển thị thông báo lỗi cho người dùng (có thể để trống)")]
    public TMP_Text feedbackText;

    // ────────────────────────────────────────────────────────────
    private void Start()
    {
        EnsureBackendManager();

        if (loginButton != null)
            loginButton.onClick.AddListener(OnLoginButtonClicked);
        else
            Debug.LogWarning("[Login] loginButton chưa được gán trong Inspector.");
    }

    // ────────────────────────────────────────────────────────────
    // Tự động tạo BackendManager nếu chưa có trong scene
    // ────────────────────────────────────────────────────────────
    private void EnsureBackendManager()
    {
        if (BackendManager.Instance != null) return;

        BackendManager found = UnityEngine.Object.FindAnyObjectByType<BackendManager>(FindObjectsInactive.Include);
        if (found != null)
        {
            Debug.Log("[Login] Tìm thấy BackendManager trong scene.");
            return;
        }

        // Tự tạo mới nếu không có
        GameObject go = new GameObject("BackendManager");
        go.AddComponent<BackendManager>();
        Debug.Log("[Login] Tự động tạo BackendManager.");
    }

    // ────────────────────────────────────────────────────────────
    // Gọi hàm này từ nút Đăng Nhập (OnClick)
    // ────────────────────────────────────────────────────────────
    public void OnLoginButtonClicked()
    {
        string username = usernameField != null ? usernameField.text.Trim() : string.Empty;
        string password = passwordField != null ? passwordField.text : string.Empty;

        if (string.IsNullOrEmpty(username) || string.IsNullOrEmpty(password))
        {
            ShowFeedback("Vui lòng nhập tên tài khoản và mật khẩu.");
            return;
        }

        EnsureBackendManager();

        if (BackendManager.Instance == null)
        {
            ShowFeedback("Lỗi kết nối hệ thống.");
            return;
        }

        ShowFeedback("Đang đăng nhập...");

        BackendManager.Instance.SignIn(
            username,
            password,
            onSuccess: (authResponse) =>
            {
                Debug.Log($"[Login] Đăng nhập thành công. player_id = {authResponse.player_id}");
                ShowFeedback("Đang khởi tạo phiên làm việc...");

                // Phát sự kiện để load tiến trình trước khi chuyển cảnh
                LoadPlayerProgress(authResponse.player_id);

                // Tạo Session trên server (Supabase) ngay sau khi login thành công
                BackendManager.Instance.StartSession(
                    onSuccess: (sessionId) =>
                    {
                        Debug.Log($"[Login] Tạo Session thành công: {sessionId}");
                        LoadTargetScene();
                    },
                    onError: (err) =>
                    {
                        Debug.LogError($"[Login] Lỗi tạo Session: {err}");
                        ShowFeedback("Lỗi tạo phiên làm việc. Hãy thử lại!");
                    }
                );
            },
            onError: (errorJson) =>
            {
                Debug.LogWarning($"[Login] Lỗi từ server: {errorJson}");
                HandleLoginError(errorJson);
            }
        );
    }

    // ────────────────────────────────────────────────────────────
    // Xử lý lỗi: phân biệt "không tồn tại" vs "sai mật khẩu"
    // ────────────────────────────────────────────────────────────
    private void HandleLoginError(string errorJson)
    {
        // Server trả về JSON dạng {"detail": "..."}
        // Phân tích chuỗi để xác định loại lỗi
        string lowerError = errorJson.ToLower();

        bool isAccountNotFound =
            lowerError.Contains("not found")     ||
            lowerError.Contains("không tồn tại") ||
            lowerError.Contains("user not found") ||
            lowerError.Contains("no account")    ||
            lowerError.Contains("invalid credentials");

        bool isWrongPassword =
            lowerError.Contains("invalid password")  ||
            lowerError.Contains("wrong password")    ||
            lowerError.Contains("incorrect password") ||
            lowerError.Contains("sai mật khẩu");

        if (isAccountNotFound || isWrongPassword)
        {
            // Tài khoản không tồn tại hoặc sai mật khẩu → xóa cả 2 ô
            ClearUsername();
            ClearPassword();
            ShowFeedback("Tài khoản hoặc mật khẩu không đúng.");
        }
        else
        {
            // Lỗi khác (network, server…) → xóa cả 2 ô để an toàn
            ClearUsername();
            ClearPassword();
            ShowFeedback("Đăng nhập thất bại. Vui lòng thử lại.");
        }
    }

    // ────────────────────────────────────────────────────────────
    // Helpers
    // ────────────────────────────────────────────────────────────

    /// <summary>
    /// Load tiến trình người chơi sau khi đăng nhập thành công.
    /// - Lưu player_id vào BackendManager để các API call sau dùng lại.
    /// - Phát OnPlayerLoggedIn để các Manager khác (BGM, EnvironmentManager…)
    ///   có thể subscribe và tự restore dữ liệu của mình.
    ///
    /// Cách subscribe trong một Manager khác:
    ///   void OnEnable()  => user_and_password_log_in.OnPlayerLoggedIn += HandleProgress;
    ///   void OnDisable() => user_and_password_log_in.OnPlayerLoggedIn -= HandleProgress;
    ///   void HandleProgress(string playerId) { /* gọi API lấy dữ liệu */ }
    /// </summary>
    private void LoadPlayerProgress(string playerId)
    {
        // BackendManager.SignIn đã set currentPlayerId tự động,
        // gán lại ở đây để chắc chắn trong mọi luồng.
        if (BackendManager.Instance != null)
            BackendManager.Instance.currentPlayerId = playerId;

        // Phát sự kiện cho toàn bộ scene hiện tại
        OnPlayerLoggedIn?.Invoke(playerId);

        Debug.Log($"[Login] Đã load tiến trình cho player_id: {playerId}");
    }

    private void LoadTargetScene()
    {
        if (string.IsNullOrEmpty(targetSceneName))
        {
            Debug.LogWarning("[Login] targetSceneName chưa được đặt.");
            return;
        }
        SceneManager.LoadScene(targetSceneName);
    }

    private void ClearUsername()
    {
        if (usernameField != null)
            usernameField.text = string.Empty;
    }

    private void ClearPassword()
    {
        if (passwordField != null)
            passwordField.text = string.Empty;
    }

    private void ShowFeedback(string message)
    {
        if (feedbackText != null)
            feedbackText.text = message;
    }
}
