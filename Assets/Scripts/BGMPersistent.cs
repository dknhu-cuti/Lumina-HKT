using UnityEngine;
using UnityEngine.InputSystem;
using System.Collections;
using System.Collections.Generic;

public class BGMPersistent : MonoBehaviour
{
    public static BGMPersistent Instance;

    [System.Serializable]
    public struct MusicTrack
    {
        public string trackName; // Tên để khớp với JSON (vd: "sad_that_tinh")
        public AudioClip clip;   // File nhạc tương ứng
    }

    [Header("Playlist — kéo 5 bài: normal, joy, sad_general, sad_that_tinh, motivated")]
    public List<MusicTrack> playlist; // Danh sách nhạc bà nạp vào

    [Header("Settings")]
    [Tooltip("Thời gian crossfade giữa 2 bài (giây).")]
    public float crossfadeDuration = 1.5f;

    [Tooltip("Sau bao lâu không có lệnh mới thì tự quay về 'normal' (giây).")]
    public float timeoutDuration = 60f;

    private AudioSource audioSource;
    private string currentTrackName = "normal";
    private Coroutine timeoutCoroutine;
    private Coroutine crossfadeCoroutine;

    // =========================================================================
    // ██  TEST SECTION — XÓA KHI KẾT NỐI AGENT THẬT  ██
    // =========================================================================
    [Header("── TEST MODE (Xóa sau khi kết nối Agent) ──")]
    [Tooltip("Chuỗi JSON giả lập để test. Sắp xếp phím: 1(JSON tự nhập), 2(Joy), 3(Sad), 4(Thất Tình), 5(Motivated), 0(Normal)")]
    [TextArea(2, 4)]
    public string testJson = "{\"music_track\": \"sad_general\"}";

    void LateUpdate()
    {
        if (Keyboard.current == null) return;

        if (Keyboard.current.digit1Key.wasPressedThisFrame)
        {
            Debug.Log("<color=cyan>[BGM-TEST]</color> Phím 1: Đổi nhạc qua testJson -> " + testJson);
            ReceiveJSONResponse(testJson);
        }
        else if (Keyboard.current.digit2Key.wasPressedThisFrame)
        {
            Debug.Log("<color=cyan>[BGM-TEST]</color> Phím 2: Đổi nhạc -> joy");
            ReceiveJSONResponse("{\"music_track\": \"joy\"}");
        }
        else if (Keyboard.current.digit3Key.wasPressedThisFrame)
        {
            Debug.Log("<color=cyan>[BGM-TEST]</color> Phím 3: Đổi nhạc -> sad_general");
            ReceiveJSONResponse("{\"music_track\": \"sad_general\"}");
        }
        else if (Keyboard.current.digit4Key.wasPressedThisFrame)
        {
            Debug.Log("<color=cyan>[BGM-TEST]</color> Phím 4: Đổi nhạc -> sad_that_tinh");
            ReceiveJSONResponse("{\"music_track\": \"sad_that_tinh\"}");
        }
        else if (Keyboard.current.digit5Key.wasPressedThisFrame)
        {
            Debug.Log("<color=cyan>[BGM-TEST]</color> Phím 5: Đổi nhạc -> motivated");
            ReceiveJSONResponse("{\"music_track\": \"motivated\"}");
        }
        else if (Keyboard.current.digit0Key.wasPressedThisFrame)
        {
            Debug.Log("<color=cyan>[BGM-TEST]</color> Phím 0: Đổi nhạc -> normal");
            ReceiveJSONResponse("{\"music_track\": \"normal\"}");
        }
    }
    // =========================================================================
    // CROSSFADE
    // =========================================================================

    private float baseVolume = 1f;

    void Awake()
    {
        if (Instance == null)
        {
            Instance = this;
            DontDestroyOnLoad(gameObject);
            audioSource = GetComponent<AudioSource>();
            if (audioSource != null)
            {
                baseVolume = audioSource.volume; // Lưu lại mức âm thanh gốc làm chuẩn
            }
        }
        else
        {
            Destroy(gameObject);
        }
    }

    void Start()
    {
        // Đảm bảo bài "normal" được phát ngay từ đầu
        currentTrackName = "normal";
        foreach (var track in playlist)
        {
            if (track.trackName == "normal")
            {
                audioSource.clip = track.clip;
                audioSource.loop = true;
                audioSource.Play();
                Debug.Log("<color=green>[BGM]</color> Playing default track: normal");
                return;
            }
        }
        Debug.LogWarning("[BGM] Không tìm thấy track 'normal' trong playlist!");
    }

    // =========================================================================
    // PUBLIC API — Agent sẽ gọi hàm này
    // =========================================================================

    /// <summary>
    /// Nhận JSON từ AI Agent, trích xuất "music_track" và đổi nhạc.
    /// Ví dụ JSON: {"music_track": "joy", "text": "..."}
    /// </summary>
    public void ReceiveJSONResponse(string jsonContent)
    {
        string trackName = ExtractMusicTrack(jsonContent);

        if (string.IsNullOrEmpty(trackName))
        {
            Debug.LogWarning("[BGM] Không tìm thấy key 'music_track' trong JSON.");
            Debug.LogWarning("[BGM] Raw JSON: " + jsonContent);
            return;
        }

        Debug.Log("<color=green>[BGM]</color> Extracted music_track: \"" + trackName + "\"");
        ChangeTrack(trackName);
    }

    // =========================================================================
    // JSON PARSING — trích xuất "music_track": "value"
    // =========================================================================

    /// <summary>
    /// Dùng string search để tìm giá trị của key "music_track" trong JSON.
    /// Không dùng regex — đơn giản và đáng tin cậy.
    /// </summary>
    private string ExtractMusicTrack(string json)
    {
        string searchKey = "\"music_track\"";

        int keyIndex = json.IndexOf(searchKey);
        if (keyIndex == -1) return null;

        // Tìm dấu : sau key
        int colonIndex = json.IndexOf(':', keyIndex + searchKey.Length);
        if (colonIndex == -1) return null;

        // Tìm dấu " mở của value
        int openQuote = json.IndexOf('"', colonIndex + 1);
        if (openQuote == -1) return null;

        // Tìm dấu " đóng của value
        int closeQuote = json.IndexOf('"', openQuote + 1);
        if (closeQuote == -1) return null;

        return json.Substring(openQuote + 1, closeQuote - openQuote - 1);
    }

    // =========================================================================
    // CHANGE TRACK + TIMEOUT LOGIC
    // =========================================================================

    /// <summary>
    /// Đổi nhạc. Nếu track mới khác track hiện tại → crossfade.
    /// Nếu track không phải "normal" → bắt đầu đếm timeout 60 giây.
    /// </summary>
    public void ChangeTrack(string newTrackName)
    {
        // Nếu đang hát đúng bài đó rồi thì thôi
        if (currentTrackName == newTrackName)
        {
            Debug.Log("[BGM] Đang chơi \"" + newTrackName + "\" rồi, bỏ qua.");
            // Vẫn reset timeout nếu không phải normal
            if (newTrackName != "normal")
            {
                RestartTimeout();
            }
            return;
        }

        // Tìm clip trong playlist
        AudioClip newClip = null;
        foreach (var track in playlist)
        {
            if (track.trackName == newTrackName)
            {
                newClip = track.clip;
                break;
            }
        }

        if (newClip == null)
        {
            Debug.LogWarning("[BGM] Không tìm thấy bản nhạc tên: " + newTrackName);
            return;
        }
        
        Debug.Log("<color=green>[BGM]</color> Đã tìm thấy clip cho: " + newTrackName + " -> Chuẩn bị crossfade.");

        // Dừng crossfade cũ nếu đang chạy
        if (crossfadeCoroutine != null)
        {
            StopCoroutine(crossfadeCoroutine);
            crossfadeCoroutine = null;
        }

        crossfadeCoroutine = StartCoroutine(Crossfade(newClip, newTrackName));
        currentTrackName = newTrackName;

        // Quản lý timeout
        if (newTrackName != "normal")
        {
            RestartTimeout();
        }
        else
        {
            // Quay về normal → hủy timeout
            CancelTimeout();
        }
    }

    // =========================================================================
    // TIMEOUT — tự quay về "normal" sau N giây
    // =========================================================================

    private void RestartTimeout()
    {
        CancelTimeout();
        timeoutCoroutine = StartCoroutine(TimeoutToNormal());
        Debug.Log("<color=yellow>[BGM]</color> Timeout started: " + timeoutDuration + "s → auto-return to 'normal'");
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

        Debug.Log("<color=yellow>[BGM]</color> Timeout reached! Gọi ChangeTrack('normal')...");
        timeoutCoroutine = null;
        ChangeTrack("normal");
    }

    IEnumerator Crossfade(AudioClip newClip, string debugName)
    {
        float startVol = audioSource.volume;
        Debug.Log("<color=magenta>[CROSSFADE]</color> Bắt đầu giảm âm lượng từ " + startVol + " xuống 0...");

        // 1. Nhạc cũ nhỏ dần từ mức hiện tại xuống 0
        for (float t = 0; t < crossfadeDuration; t += Time.deltaTime)
        {
            audioSource.volume = Mathf.Lerp(startVol, 0f, t / crossfadeDuration);
            yield return null;
        }
        audioSource.volume = 0f;

        Debug.Log("<color=magenta>[CROSSFADE]</color> Đổi nhạc: " + debugName);

        // 2. Đổi nhạc và phát
        audioSource.clip = newClip;
        audioSource.loop = true;
        audioSource.Play();

        Debug.Log("<color=magenta>[CROSSFADE]</color> Đang phát nhạc mới, tăng âm lượng từ 0 lên " + baseVolume + "...");

        // 3. Nhạc mới to dần lại tới mức chuẩn (baseVolume)
        for (float t = 0; t < crossfadeDuration; t += Time.deltaTime)
        {
            audioSource.volume = Mathf.Lerp(0f, baseVolume, t / crossfadeDuration);
            yield return null;
        }
        audioSource.volume = baseVolume;
        
        Debug.Log("<color=magenta>[CROSSFADE]</color> Hoàn tất Crossfade cho: " + debugName);
        crossfadeCoroutine = null;
    }
}