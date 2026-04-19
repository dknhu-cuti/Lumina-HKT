using UnityEngine;
using TMPro;
using UnityEngine.UI;
using UnityEngine.SceneManagement;

public class LoginUI : MonoBehaviour
{
    public TMP_InputField usernameInput;
    public TMP_InputField passwordInput;
    public Button loginButton;
    public TextMeshProUGUI statusText;

    public string nextSceneName = "Menu";

    private void Start()
    {
        if (loginButton != null)
            loginButton.onClick.AddListener(OnLoginClicked);
    }

    public void OnLoginClicked()
    {
        string user = usernameInput.text;
        string pass = passwordInput.text;

        if (statusText != null) statusText.text = "Đang đăng nhập...";

        BackendManager.Instance.SignIn(user, pass, (response) => {
            Debug.Log("Đăng nhập thành công! PlayerID: " + response.player_id);
            if (statusText != null) statusText.text = "Thành công!";
            
            // Chuyển sang cảnh game
            SceneManager.LoadScene(nextSceneName);
        }, (error) => {
            Debug.LogError("Lỗi đăng nhập: " + error);
            if (statusText != null) statusText.text = "Lỗi: " + error;
        });
    }
}
