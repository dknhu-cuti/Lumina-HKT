using UnityEngine;
using System;

public class EnvironmentManager : MonoBehaviour
{
    public static EnvironmentManager Instance { get; private set; }

    [Header("Môi trường")]
    [SerializeField] private GameObject rainyEffect;
    [SerializeField] private GameObject sunnyEffect;

    private void Awake()
    {
        if (Instance == null)
        {
            Instance = this;
            DontDestroyOnLoad(gameObject);
        }
        else
        {
            Destroy(gameObject);
        }
    }

    /// <summary>
    /// Thay đổi theme của map dựa trên yêu cầu từ Backend.
    /// </summary>
    public void ChangeTheme(string themeName)
    {
        if (string.IsNullOrEmpty(themeName)) return;

        Debug.Log($"<color=cyan>[Environment]</color> Changing theme to: {themeName}");

        // Cập nhật background thông qua script j97
        if (j97.Instance != null)
        {
            j97.Instance.ChangeMapTheme(themeName);
        }

        // Logic cũ cho các hiệu ứng (Particle, Fog, etc.)
        switch (themeName.ToLower())
        {
            case "rainy":
                SetRainyTheme();
                break;
            case "sunny":
                SetSunnyTheme();
                break;
            case "night":
                SetNightTheme();
                break;
            default:
                Debug.LogWarning($"[Environment] Theme '{themeName}' chưa được định nghĩa hiệu ứng đặc biệt.");
                break;
        }
    }


    private void SetRainyTheme()
    {
        if (rainyEffect != null) rainyEffect.SetActive(true);
        if (sunnyEffect != null) sunnyEffect.SetActive(false);
        // Có thể đổi Skybox hoặc Light Color ở đây
        RenderSettings.fog = true;
        Debug.Log("[Environment] Đã bật hiệu ứng Mưa.");
    }

    private void SetSunnyTheme()
    {
        if (rainyEffect != null) rainyEffect.SetActive(false);
        if (sunnyEffect != null) sunnyEffect.SetActive(true);
        RenderSettings.fog = false;
        Debug.Log("[Environment] Đã chuyển sang trời Nắng.");
    }

    private void SetNightTheme()
    {
        // Thêm logic đêm ở đây
        Debug.Log("[Environment] Đã chuyển sang Ban Đêm.");
    }
}
