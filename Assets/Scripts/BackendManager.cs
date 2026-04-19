using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Networking;

public class BackendManager : MonoBehaviour
{
    public static BackendManager Instance { get; private set; }

    [Header("Cấu hình Backend")]
    [SerializeField] private string baseUrl = "http://localhost:8000";

    [Header("Thông tin phiên chơi")]
    public string currentPlayerId;
    public string currentSessionId;

    private void Awake()
    {
        if (Instance == null)
        {
            Instance = this;
            DontDestroyOnLoad(gameObject);
            
            // Session ID KHÔNG còn tự nặn ra. 
            // Sẽ được tạo bởi Server thông qua hàm StartSession.
        }
        else
        {
            Destroy(gameObject);
        }
    }

    #region Models
    [Serializable]
    public class SessionStartRequest
    {
        public string player_id;
    }

    [Serializable]
    public class SessionStartResponse
    {
        public string session_id;
    }

    [Serializable]
    public class SessionEndRequest
    {
        public string session_id;
        public string session_summary;
        public string method;
        public string outcome_status;
        public bool is_successful;
        public int duration_seconds;
    }

    [Serializable]
    public class SessionEndResponse
    {
        public string status;
        public string session_id;
        public string summary;
    }

    [Serializable]
    public class SignUpRequest
    {
        public string username;
        public string password;
        public int age;
        public string gender;
    }

    [Serializable]
    public class SignInRequest
    {
        public string username;
        public string password;
    }

    [Serializable]
    public class AuthResponse
    {
        public string player_id;
        public string user_id;
        public string username;
    }

    [Serializable]
    public class ChatRequest
    {
        public string player_id;
        public string session_id;
        public string text;
        public string input_mode = "text";
    }

    [Serializable]
    public class AgentResponse
    {
        public string text;
        public string tone;
        public string intent;
    }

    [Serializable]
    public class MapCommand
    {
        public string map_theme;
        public string music_track;
        public string[] effects;
    }

    [Serializable]
    public class StreamChunk
    {
        public string type;
        public string text; // Cho type="token"
        public string session_id; // Cho type="metadata"
        public AgentData agent_data;
        public MapCommand map_command;
    }

    [Serializable]
    public class AgentData
    {
        public string tone;
        public string intent;
    }

    [Serializable]
    public class ChatFallbackResponse
    {
        public AgentResponse agent_response;
        public MapCommand map_command;
    }
    #endregion

    #region API Methods

    public void StartSession(Action<string> onSuccess, Action<string> onError)
    {
        if (string.IsNullOrEmpty(currentPlayerId))
        {
            onError?.Invoke("Chưa đăng nhập! Không thể tạo Session.");
            return;
        }

        SessionStartRequest request = new SessionStartRequest { player_id = currentPlayerId };
        StartCoroutine(PostRequest<SessionStartRequest, SessionStartResponse>("/session/start", request, (res) => {
            currentSessionId = res.session_id;
            // Lưu vào PlayerPrefs để các script khác sử dụng đồng bộ
            PlayerPrefs.SetString("session_id", currentSessionId);
            PlayerPrefs.Save();
            Debug.Log("[BackendManager] Bắt đầu Session thành công: " + currentSessionId);
            onSuccess?.Invoke(res.session_id);
        }, onError));
    }

    public void EndSession(Action<string> onSuccess, Action<string> onError)
    {
        if (string.IsNullOrEmpty(currentPlayerId) || string.IsNullOrEmpty(currentSessionId))
        {
            // Bỏ qua nếu không có session
            onSuccess?.Invoke("Không có session");
            return;
        }

        SessionEndRequest request = new SessionEndRequest 
        { 
            session_id = currentSessionId,
            outcome_status = "COMPLETED"
        };
        
        StartCoroutine(PostRequest<SessionEndRequest, SessionEndResponse>($"/session/player/{currentPlayerId}/session-end", request, (res) => {
            Debug.Log("[BackendManager] Kết thúc Session: " + res.summary);
            currentSessionId = null;
            PlayerPrefs.DeleteKey("session_id");
            PlayerPrefs.Save();
            onSuccess?.Invoke(res.summary);
        }, onError));
    }

    public void SignUp(string username, string password, int age, string gender, Action<AuthResponse> onSuccess, Action<string> onError)
    {
        SignUpRequest request = new SignUpRequest { username = username, password = password, age = age, gender = gender };
        StartCoroutine(PostRequest<SignUpRequest, AuthResponse>("/auth/signup", request, onSuccess, onError));
    }

    public void SignIn(string username, string password, Action<AuthResponse> onSuccess, Action<string> onError)
    {
        SignInRequest request = new SignInRequest { username = username, password = password };
        StartCoroutine(PostRequest<SignInRequest, AuthResponse>("/auth/signin", request, (res) => {
            currentPlayerId = res.player_id;
            // ✅ Lưu player_id vào PlayerPrefs để các scene sau (AIChatClient) đọc được
            PlayerPrefs.SetString("player_id", res.player_id);
            PlayerPrefs.Save();
            Debug.Log("[BackendManager] SignIn OK. player_id lưu vào PlayerPrefs: " + res.player_id);
            onSuccess?.Invoke(res);
        }, onError));
    }

    public void SendChatMessage(string text, Action<ChatFallbackResponse> onSuccess, Action<string> onError)
    {
        if (string.IsNullOrEmpty(currentPlayerId))
        {
            onError?.Invoke("Chưa đăng nhập!");
            return;
        }

        ChatRequest request = new ChatRequest
        {
            player_id = currentPlayerId,
            session_id = currentSessionId,
            text = text
        };

        StartCoroutine(PostRequest<ChatRequest, ChatFallbackResponse>("/chat", request, onSuccess, onError));
    }

    public void SendChatStream(string text, Action<StreamChunk> onChunkReceived, Action<string> onError)
    {
        if (string.IsNullOrEmpty(currentPlayerId))
        {
            onError?.Invoke("Chưa đăng nhập!");
            return;
        }

        ChatRequest request = new ChatRequest
        {
            player_id = currentPlayerId,
            session_id = currentSessionId,
            text = text
        };

        StartCoroutine(StreamRequest("/chat/stream", request, onChunkReceived, onError));
    }

    #endregion

    #region Helper
    private IEnumerator PostRequest<TInput, TOutput>(string endpoint, TInput data, Action<TOutput> onSuccess, Action<string> onError)
    {
        string json = JsonUtility.ToJson(data);
        using (UnityWebRequest www = new UnityWebRequest(baseUrl + endpoint, "POST"))
        {
            byte[] bodyRaw = System.Text.Encoding.UTF8.GetBytes(json);
            www.uploadHandler = new UploadHandlerRaw(bodyRaw);
            www.downloadHandler = new DownloadHandlerBuffer();
            www.SetRequestHeader("Content-Type", "application/json");

            yield return www.SendWebRequest();

            if (www.result != UnityWebRequest.Result.Success)
            {
                Debug.LogError($"API Error {endpoint}: {www.error}\nResponse: {www.downloadHandler.text}");
                onError?.Invoke(www.downloadHandler.text);
            }
            else
            {
                Debug.Log($"API Success {endpoint}: {www.downloadHandler.text}");
                try {
                    TOutput result = JsonUtility.FromJson<TOutput>(www.downloadHandler.text);
                    onSuccess?.Invoke(result);
                } catch (Exception e) {
                    Debug.LogError($"JSON Parse Error: {e.Message}");
                    onError?.Invoke("Lỗi xử lý dữ liệu từ server.");
                }
            }
        }
    }
    private IEnumerator StreamRequest(string endpoint, ChatRequest data, Action<StreamChunk> onChunkReceived, Action<string> onError)
    {
        string json = JsonUtility.ToJson(data);
        using (UnityWebRequest www = new UnityWebRequest(baseUrl + endpoint, "POST"))
        {
            byte[] bodyRaw = System.Text.Encoding.UTF8.GetBytes(json);
            www.uploadHandler = new UploadHandlerRaw(bodyRaw);
            www.downloadHandler = new StreamDownloadHandler(onChunkReceived);
            www.SetRequestHeader("Content-Type", "application/json");
            www.SetRequestHeader("Accept", "text/event-stream");

            yield return www.SendWebRequest();

            if (www.result != UnityWebRequest.Result.Success)
            {
                Debug.LogError($"Stream Error {endpoint}: {www.error}");
                onError?.Invoke(www.error);
            }
        }
    }

    private class StreamDownloadHandler : DownloadHandlerScript
    {
        private Action<StreamChunk> onChunkReceived;
        private string buffer = "";

        public StreamDownloadHandler(Action<StreamChunk> callback) : base()
        {
            onChunkReceived = callback;
        }

        protected override bool ReceiveData(byte[] data, int dataLength)
        {
            if (data == null || dataLength == 0) return false;

            string text = System.Text.Encoding.UTF8.GetString(data, 0, dataLength);
            buffer += text;

            // Xử lý từng dòng (SSE format)
            string[] lines = buffer.Split(new[] { "\n" }, StringSplitOptions.None);
            
            // Giữ lại phần chưa hoàn thành ở dòng cuối
            buffer = lines[lines.Length - 1];

            for (int i = 0; i < lines.Length - 1; i++)
            {
                string line = lines[i].Trim();
                if (string.IsNullOrEmpty(line)) continue;

                // SSE thường bắt đầu bằng "data: "
                if (line.StartsWith("data: "))
                {
                    line = line.Substring(6).Trim();
                }

                if (!string.IsNullOrEmpty(line))
                {
                    try
                    {
                        StreamChunk chunk = JsonUtility.FromJson<StreamChunk>(line);
                        onChunkReceived?.Invoke(chunk);
                    }
                    catch (Exception e)
                    {
                        Debug.LogWarning($"JSON Parse Error in stream: {e.Message} | Line: {line}");
                    }
                }
            }

            return true;
        }
    }
    #endregion
}
