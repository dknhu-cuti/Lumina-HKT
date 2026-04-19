using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public class Buttonbehavior1 : MonoBehaviour
{
    private bool isLoading;
    [SerializeField] string filename;
    [SerializeField] Animator animator;

    // Biến static để lưu giữ lịch sử Cảnh (sống qua tất cả các cảnh)
    public static string previousSceneName;

    public void StartGame(string levelname)
    {
        if (isLoading) return;

        // Nếu chuỗi truyền vào là chữ "Back" hoặc "back", tự động load lại cảnh cũ.
        if (levelname.Trim().ToLower() == "back")
        {
            GoBack();
        }
        else
        {
            StartCoroutine(Loadlevel(levelname, false));
        }
    }

    public void GoBack()
    {
        if (isLoading) return;

        if (!string.IsNullOrEmpty(previousSceneName))
        {
            Debug.Log("[SceneManager] Quay lại cảnh: " + previousSceneName);
            StartCoroutine(Loadlevel(previousSceneName, true));
        }
        else
        {
            Debug.LogWarning("[SceneManager] Không có Scene trước đó, mặc định quay về Menu.");
            StartCoroutine(Loadlevel("Menu", true)); // Đổi "Menu" thành tên cảnh gốc của bạn nếu cần
        }
    }

    IEnumerator Loadlevel(string levelname, bool isGoingBack)
    {
        isLoading = true;

        if (animator != null)
        {
            animator.SetTrigger("End");
            yield return new WaitForSeconds(1f);
        }

        // Lưu lại cảnh HIỆN TẠI vào bộ nhớ trước khi nhảy sang cảnh khác (chỉ lưu nếu ĐANG ĐI TỚI, không phải quay về)
        if (!isGoingBack)
        {
            previousSceneName = SceneManager.GetActiveScene().name;
            Debug.Log("[SceneManager] Đã lưu cảnh hiện tại: " + previousSceneName);
        }

        SceneManager.LoadScene(levelname);
    }
}
