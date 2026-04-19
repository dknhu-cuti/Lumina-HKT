using UnityEngine;
using TMPro;
using System;

public class Datentime : MonoBehaviour
{
    [Header("UI Components")]
    [Tooltip("Kéo TextMeshPro hiển thị Giờ (Time) vào đây")]
    public TextMeshProUGUI timeText;
    [Tooltip("Kéo TextMeshPro hiển thị Ngày (Date) vào đây")]
    public TextMeshProUGUI dateText;

    void Update()
    {
        // System.DateTime.Now tự động lấy giờ thực tế trên hệ thống (ví dụ: máy tính/điện thoại đang ở timezone GMT+7)
        DateTime currentTime = DateTime.Now;

        // Hiển thị giờ định dạng 24h: "hh:mm" (ví dụ 09:05 hoặc 14:30)
        // Trong C#, "HH" đại diện cho 24 giờ, "mm" là phút
        if (timeText != null)
        {
            timeText.text = currentTime.ToString("HH:mm");
        }

        // Hiển thị ngày định dạng "dd/mm/yyyy" (ví dụ: 17/04/2026)
        if (dateText != null)
        {
            dateText.text = currentTime.ToString("dd/MM/yyyy");
        }
    }
}
