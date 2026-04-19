using UnityEngine;
using UnityEngine.InputSystem;
using System.Collections;
using System.Collections.Generic;

public class guardianmovement : MonoBehaviour
{
    [Header("Movement Settings")]
    [Tooltip("Kéo object Player vào đây để Guardian đi theo")]
    public Transform player;
    public float xOffset = 2f;
    public float yMidPoint = -1f;
    public float floatSpeed = 3f;
    public float floatAmplitude = 0.5f;

    [System.Serializable]
    public struct EmotionSprite
    {
        public string emotionName; // Ví dụ: "normal", "joy", "sad"
        public Sprite sprite;
    }

    [Header("Emotion System")]
    [Tooltip("Kéo Component Sprite Renderer của Guardian vào đây")]
    public SpriteRenderer spriteRenderer;
    [Tooltip("Danh sách các biểu cảm: normal, joy, sad")]
    public List<EmotionSprite> emotions;
    [Tooltip("Thời gian để Guardian trở về biểu cảm normal (giây)")]
    public float timeoutDuration = 60f;

    [Header("── TEST MODE (Xóa sau) ──")]
    [Tooltip("Chuỗi JSON giả lập để test. Sắp xếp phím: 7(JSON tự nhập), 9(Joy), 8(Sad), 0(Normal)")]
    [TextArea(2, 4)]
    public string testJson = "{\"emotion\": \"sad\"}";

    private string currentEmotion = "normal";
    private Coroutine timeoutCoroutine;

    void Start()
    {
        // Tự động tìm SpriteRenderer nếu chưa gắn
        if (spriteRenderer == null) spriteRenderer = GetComponent<SpriteRenderer>();

        // Đảm bảo bắt đầu với mặt "normal"
        ChangeEmotion("normal");
    }

    void LateUpdate()
    {
        // Nhấp nhô và đi chéo theo Player
        if (player != null)
        {
            float newY = yMidPoint + Mathf.Sin(Time.time * floatSpeed) * floatAmplitude;
            transform.position = new Vector3(player.position.x + xOffset, newY, transform.position.z);
        }

        // Test phím tắt
        if (Keyboard.current == null) return;

        if (Keyboard.current.digit9Key.wasPressedThisFrame)
        {
            ReceiveJSONResponse("{\"emotion\": \"joy\"}");
        }
        else if (Keyboard.current.digit8Key.wasPressedThisFrame)
        {
            ReceiveJSONResponse("{\"emotion\": \"sad\"}");
        }
        else if (Keyboard.current.digit0Key.wasPressedThisFrame)
        {
            ReceiveJSONResponse("{\"emotion\": \"normal\"}");
        }
        else if (Keyboard.current.digit7Key.wasPressedThisFrame)
        {
            ReceiveJSONResponse(testJson);
        }
    }

    // =========================================================================
    // PUBLIC API — Agent sẽ gọi hàm này (hoặc ghép cùng lúc với BGM/Text)
    // =========================================================================

    public void ReceiveJSONResponse(string jsonContent)
    {
        string emotionName = ExtractEmotion(jsonContent);

        if (string.IsNullOrEmpty(emotionName))
        {
            Debug.LogWarning("[Guardian] Không tìm thấy key 'emotion' trong JSON.");
            return;
        }

        Debug.Log("<color=magenta>[Guardian]</color> Cảm xúc từ AI: " + emotionName);
        ChangeEmotion(emotionName);
    }

    // =========================================================================
    // JSON PARSING
    // =========================================================================

    private string ExtractEmotion(string json)
    {
        string searchKey = "\"emotion\"";

        int keyIndex = json.IndexOf(searchKey);
        if (keyIndex == -1) return null;

        int colonIndex = json.IndexOf(':', keyIndex + searchKey.Length);
        if (colonIndex == -1) return null;

        int openQuote = json.IndexOf('"', colonIndex + 1);
        if (openQuote == -1) return null;

        int closeQuote = json.IndexOf('"', openQuote + 1);
        if (closeQuote == -1) return null;

        return json.Substring(openQuote + 1, closeQuote - openQuote - 1);
    }

    // =========================================================================
    // ĐỔI HÌNH ẢNH (SPRITE) & TIMEOUT
    // =========================================================================

    public void ChangeEmotion(string newEmotion)
    {
        if (currentEmotion == newEmotion)
        {
            // Nếu vẫn là biểu cảm đó mà không phải normal thì reset đếm ngược
            if (newEmotion != "normal") RestartTimeout();
            return;
        }

        // Tìm hình tương ứng trong list
        Sprite newSprite = null;
        foreach (var em in emotions)
        {
            if (em.emotionName == newEmotion)
            {
                newSprite = em.sprite;
                break;
            }
        }

        if (newSprite != null)
        {
            spriteRenderer.sprite = newSprite;
            currentEmotion = newEmotion;
            Debug.Log("<color=magenta>[Guardian]</color> Đã đổi mặt sang: " + newEmotion);
            
            if (newEmotion != "normal")
            {
                RestartTimeout();
            }
            else
            {
                CancelTimeout();
            }
        }
        else
        {
            Debug.LogWarning("[Guardian] Không tìm thấy hình ảnh cho cảm xúc: " + newEmotion);
        }
    }

    private void RestartTimeout()
    {
        CancelTimeout();
        timeoutCoroutine = StartCoroutine(TimeoutToNormal());
    }

    private void CancelTimeout()
    {
        if (timeoutCoroutine != null)
        {
            StopCoroutine(timeoutCoroutine);
            timeoutCoroutine = null;
        }
    }

    private IEnumerator TimeoutToNormal()
    {
        yield return new WaitForSeconds(timeoutDuration);
        
        Debug.Log("<color=magenta>[Guardian]</color> Hết 60s -> Tự động quay về mặt 'normal'.");
        timeoutCoroutine = null;
        ChangeEmotion("normal");
    }
}
