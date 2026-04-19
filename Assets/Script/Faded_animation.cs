using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement; // Bắt buộc phải có dòng này để chuyển cảnh

public class LevelLoader : MonoBehaviour
{
    public CanvasGroup fadeGroup; // Nắm cái FadeScreen thả vào đây
    public float fadeTime = 1f;   // Thời gian mờ (1 giây)

    void Start()
    {
        // Khi Scene vừa load xong, tự động gọi hiệu ứng sáng dần lên (Fade In)
        StartCoroutine(FadeIn());
    }

    // Gắn hàm này vào cái Nút "Start Journey" nè
    public void LoadNextScene(string sceneName)
    {
        StartCoroutine(FadeOutAndLoad(sceneName));
    }

    IEnumerator FadeIn()
    {
        fadeGroup.alpha = 1; // Bắt đầu bằng tối thui
        fadeGroup.blocksRaycasts = true; // Chặn chuột để người chơi không bấm bậy lúc đang sáng lên

        float timer = 0;
        while (timer < fadeTime)
        {
            timer += Time.deltaTime;
            fadeGroup.alpha = Mathf.Lerp(1, 0, timer / fadeTime); // Giảm Alpha từ 1 về 0
            yield return null;
        }

        fadeGroup.blocksRaycasts = false; // Trả lại tự do cho con chuột
    }

    IEnumerator FadeOutAndLoad(string sceneName)
    {
        fadeGroup.blocksRaycasts = true; // Vừa bấm chuyển cảnh là khóa chuột liền

        float timer = 0;
        while (timer < fadeTime)
        {
            timer += Time.deltaTime;
            fadeGroup.alpha = Mathf.Lerp(0, 1, timer / fadeTime); // Tăng Alpha từ 0 lên 1 (tối thui)
            yield return null;
        }

        // Tối thui rồi thì load Scene mới thôi!
        SceneManager.LoadScene(sceneName);
    }
}