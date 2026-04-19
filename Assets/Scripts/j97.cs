using UnityEngine;
using System.Collections;
using System.Collections.Generic;
using System;

[Serializable]
public class BackgroundLayer
{
    public string themeName;
    public SpriteRenderer spriteRenderer;
}

public class j97 : MonoBehaviour
{
    public static j97 Instance { get; private set; }

    [Header("Main Background")]
    public SpriteRenderer mainBackground;

    [Header("Secondary Backgrounds (Overlays)")]
    public List<BackgroundLayer> subBackgrounds;

    [Header("Settings")]
    public float fadeDuration = 1.0f;

    private BackgroundLayer activeSubLayer = null;
    private Coroutine currentFadeCoroutine = null;

    private void Awake()
    {
        if (Instance == null) Instance = this;
        else Destroy(gameObject);
    }

    void Start()
    {
        // Khởi tạo: Làm trong suốt tất cả các background phụ (alpha = 0)
        // Lưu ý: KHÔNG dùng SetActive(false) để tránh tắt nhầm các object con (như Ground)
        foreach (var layer in subBackgrounds)
        {
            if (layer.spriteRenderer != null)
            {
                Color c = layer.spriteRenderer.color;
                c.a = 0;
                layer.spriteRenderer.color = c;
            }
        }
    }

    /// <summary>
    /// Thay đổi background phụ theo theme từ AI (JSON: map_theme)
    /// </summary>
    public void ChangeMapTheme(string themeName)
    {
        if (string.IsNullOrEmpty(themeName))
        {
            // Nếu không có theme, fade out cái đang active
            if (activeSubLayer != null)
            {
                if (currentFadeCoroutine != null) StopCoroutine(currentFadeCoroutine);
                currentFadeCoroutine = StartCoroutine(TransitionBackground(null));
            }
            return;
        }

        // Tìm layer phụ khớp với tên theme (không phân biệt hoa thường)
        BackgroundLayer targetLayer = subBackgrounds.Find(l => 
            l.themeName.Equals(themeName, StringComparison.OrdinalIgnoreCase));

        if (targetLayer == null)
        {
            Debug.LogWarning($"[j97] Không tìm thấy background phụ nào có tên: {themeName}");
            return;
        }

        // Nếu theme mới trùng với theme đang active thì không làm gì
        if (activeSubLayer == targetLayer) return;

        // Bắt đầu quá trình chuyển đổi (Fade out cũ -> Fade in mới)
        if (currentFadeCoroutine != null) StopCoroutine(currentFadeCoroutine);
        currentFadeCoroutine = StartCoroutine(TransitionBackground(targetLayer));
    }

    private IEnumerator TransitionBackground(BackgroundLayer newLayer)
    {
        // 1. Fade out background phụ hiện tại nếu có
        if (activeSubLayer != null)
        {
            yield return StartCoroutine(FadeLayer(activeSubLayer.spriteRenderer, 1, 0));
            // KHÔNG SetActive(false) ở đây
        }

        activeSubLayer = newLayer;

        // 2. Fade in background phụ mới nếu có
        if (activeSubLayer != null)
        {
            // KHÔNG SetActive(true) ở đây vì nó luôn active
            yield return StartCoroutine(FadeLayer(activeSubLayer.spriteRenderer, 0, 1));
        }

        currentFadeCoroutine = null;
    }

    private IEnumerator FadeLayer(SpriteRenderer sr, float startAlpha, float endAlpha)
    {
        float elapsed = 0;
        Color color = sr.color;

        while (elapsed < fadeDuration)
        {
            elapsed += Time.deltaTime;
            float currentAlpha = Mathf.Lerp(startAlpha, endAlpha, elapsed / fadeDuration);
            color.a = currentAlpha;
            sr.color = color;
            yield return null;
        }

        color.a = endAlpha;
        sr.color = color;
    }
}


