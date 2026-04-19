using System;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
using TMPro;

/// <summary>
/// Gắn vào Canvas cha của 2 InputField (username + password) trên màn hình đăng ký.
/// Khi nhấn nút Đăng Ký:
///   - Nếu tài khoản đã tồn tại  → xóa cả 2 ô input
///   - Nếu chưa tồn tại         → tạo tài khoản mới và chuyển về loginSceneName
/// </summary>
public class user_and_password_register : MonoBehaviour
{
    [Header("Nút Đăng Ký")]
    [Tooltip("Kéo thả Button đăng ký vào đây — script tự gắn sự kiện onClick")]
    public Button registerButton;

    [Header("UI InputFields")]
    [Tooltip("InputField nhập tên tài khoản")]
    public TMP_InputField usernameField;

    [Tooltip("InputField nhập mật khẩu")]
    public TMP_InputField passwordField;

    [Tooltip("InputField nhập tuổi")]
    public TMP_InputField ageField;

    [Tooltip("ToggleGroup chứa các tùy chọn giới tính (Male / Female / Other)")]
    public ToggleGroup genderToggleGroup;

    [Header("Scene Đích")]
    [Tooltip("Tên scene Login sẽ chuyển đến sau khi đăng ký thành công")]
    public string loginSceneName = "Login";

    [Header("Phản hồi UI (tùy chọn)")]
    [Tooltip("Text hiển thị thông báo cho người dùng (có thể để trống)")]
    public TMP_Text feedbackText;

    private void Start()
    {
        // Đảm bảo BackendManager tồn tại trước khi wire button
        EnsureBackendManager();

        if (registerButton != null)
            registerButton.onClick.AddListener(OnRegisterButtonClicked);
        else
            Debug.LogWarning("[Register] registerButton chưa được gán trong Inspector.");
    }

    // ────────────────────────────────────────────────────────────
    // Tự động tạo BackendManager nếu chưa có trong scene
    // ────────────────────────────────────────────────────────────
    private void EnsureBackendManager()
    {
        if (BackendManager.Instance != null) return;

        // Thử tìm trong scene trước
        BackendManager found = UnityEngine.Object.FindAnyObjectByType<BackendManager>(FindObjectsInactive.Include);
        if (found != null)
        {
            Debug.Log("[Register] Tìm thấy BackendManager trong scene.");
            return;
        }

        // Tự tạo mới nếu không có
        GameObject go = new GameObject("BackendManager");
        go.AddComponent<BackendManager>();
        Debug.Log("[Register] Tự động tạo BackendManager.");
    }

    // ────────────────────────────────────────────────────────────
    // Gọi hàm này từ nút Đăng Ký (OnClick)
    // ────────────────────────────────────────────────────────────
    public void OnRegisterButtonClicked()
    {
        Debug.Log("[Register] Đã nhấn nút Đăng Ký.");

        string username = usernameField != null ? usernameField.text.Trim() : string.Empty;
        string password = passwordField != null ? passwordField.text        : string.Empty;
        string ageText  = ageField      != null ? ageField.text.Trim()     : string.Empty;

        // --- Validate username & password ---
        if (string.IsNullOrEmpty(username) || string.IsNullOrEmpty(password))
        {
            Debug.LogWarning("[Register] Thiếu username hoặc password.");
            ShowFeedback("Vui lòng nhập tên tài khoản và mật khẩu.");
            return;
        }

        // --- Validate age ---
        if (string.IsNullOrEmpty(ageText))
        {
            Debug.LogWarning("[Register] Thiếu tuổi.");
            ShowFeedback("Vui lòng nhập tuổi.");
            return;
        }

        int age;
        if (!int.TryParse(ageText, out age) || age < 1 || age > 150)
        {
            Debug.LogWarning($"[Register] Tuổi không hợp lệ: {ageText}");
            ShowFeedback("Tuổi không hợp lệ. Vui lòng nhập số từ 1 đến 150.");
            return;
        }

        // --- Validate gender ---
        if (genderToggleGroup == null)
        {
            Debug.LogWarning("[Register] Chưa gán genderToggleGroup trong Inspector.");
            ShowFeedback("Vui lòng cấu hình ToggleGroup giới tính.");
            return;
        }

        if (!genderToggleGroup.AnyTogglesOn())
        {
            Debug.LogWarning("[Register] Chưa tick chọn giới tính nào.");
            ShowFeedback("Vui lòng chọn giới tính.");
            return;
        }

        Toggle activeToggle = genderToggleGroup.GetFirstActiveToggle();
        if (activeToggle == null)
        {
            Debug.LogWarning("[Register] Không tìm thấy Toggle đang active.");
            ShowFeedback("Vui lòng chọn giới tính.");
            return;
        }

        string rawGender = string.Empty;
        TMP_Text toggleText = activeToggle.GetComponentInChildren<TMP_Text>();
        if (toggleText != null)
        {
            rawGender = toggleText.text.Trim().ToLower();
        }
        else
        {
            rawGender = activeToggle.name.ToLower();
        }

        // Map data đúng chuẩn supabase: "nam" hoặc "nữ"
        string gender = (rawGender.Contains("nam") || rawGender.Contains("male")) ? "nam" : "nữ";

        // --- Đảm bảo BackendManager luôn sẵn sàng ---
        EnsureBackendManager();

        if (BackendManager.Instance == null)
        {
            ShowFeedback("Lỗi kết nối hệ thống.");
            return;
        }

        ShowFeedback("Đang đăng ký...");
        Debug.Log($"[Register] Gọi API Đăng ký... Username={username}, Age={age}, Gender={gender}");

        BackendManager.Instance.SignUp(
            username,
            password,
            age:    age,
            gender: gender,
            onSuccess: (authResponse) =>
            {
                Debug.Log($"[Register] Tạo tài khoản thành công. player_id = {authResponse.player_id}");
                ShowFeedback("Đăng ký thành công! Đang chuyển sang trang đăng nhập...");
                LoadLoginScene();
            },
            onError: (errorJson) =>
            {
                Debug.LogWarning($"[Register] Lỗi từ server: {errorJson}");
                HandleRegisterError(errorJson);
            }
        );
    }

    // ────────────────────────────────────────────────────────────
    // Xử lý lỗi: phân biệt "username đã tồn tại" vs lỗi khác
    // ────────────────────────────────────────────────────────────
    private void HandleRegisterError(string errorJson)
    {
        string lowerError = errorJson.ToLower();

        // HTTP 409 Conflict hoặc các từ khóa chỉ tài khoản đã tồn tại
        bool isDuplicate =
            lowerError.Contains("already exists")  ||
            lowerError.Contains("đã tồn tại")      ||
            lowerError.Contains("duplicate")       ||
            lowerError.Contains("username taken")  ||
            lowerError.Contains("conflict")        ||
            lowerError.Contains("409");

        if (isDuplicate)
        {
            // Đã tồn tại tài khoản -> KHÔNG báo lỗi, KHÔNG cập nhật lại, tự động chuyển về trang Login
            Debug.Log("[Register] Tài khoản đã tồn tại. Chuyển thẳng về trang Login.");
            LoadLoginScene();
        }
        else
        {
            ClearUsername();
            ClearPassword();
            ClearAge();
            ResetGender();
            ShowFeedback("Đăng ký thất bại. Vui lòng thử lại.");
        }
    }

    // ────────────────────────────────────────────────────────────
    // Helpers
    // ────────────────────────────────────────────────────────────
    public void LoadLoginScene()
    {
        if (string.IsNullOrEmpty(loginSceneName))
        {
            Debug.LogWarning("[Register] loginSceneName chưa được đặt.");
            return;
        }
        SceneManager.LoadScene(loginSceneName);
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

    private void ClearAge()
    {
        if (ageField != null)
            ageField.text = string.Empty;
    }

    private void ResetGender()
    {
        if (genderToggleGroup != null)
            genderToggleGroup.SetAllTogglesOff();
    }

    private void ShowFeedback(string message)
    {
        if (feedbackText != null)
            feedbackText.text = message;
    }
}
