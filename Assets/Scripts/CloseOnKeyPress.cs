using UnityEngine;
using UnityEngine.InputSystem;

public class CloseOnKeyPress : MonoBehaviour
{
    public GameObject blocker; // Kéo thả Tấm khiên vào đây (nếu có)
    private bool canClose = false;

    private RectTransform panelRect;
    private Canvas parentCanvas;

    void Awake()
    {
        // Lấy RectTransform của chính object setting này
        panelRect = GetComponent<RectTransform>();
        parentCanvas = GetComponentInParent<Canvas>();
    }

    // Khi object vừa được bật lên, OnEnable sẽ chạy
    void OnEnable()
    {
        canClose = false;
        Invoke(nameof(EnableClosing), 0.1f);
    }

    void EnableClosing()
    {
        canClose = true;
    }

    void Update()
    {
        if (!canClose) return;

        bool isKeyPressed = Keyboard.current != null && Keyboard.current.anyKey.wasPressedThisFrame;
        bool isMouseClicked = Mouse.current != null && 
                              (Mouse.current.leftButton.wasPressedThisFrame || 
                               Mouse.current.rightButton.wasPressedThisFrame);
        bool isTouched = Touchscreen.current != null && Touchscreen.current.primaryTouch.press.wasPressedThisFrame;

        // Bấm phím bàn phím -> Tắt luôn
        if (isKeyPressed)
        {
            ClosePanel();
            return;
        }

        // Bấm chuột hoặc chạm -> Kiểm tra vị trí
        if (isMouseClicked || isTouched)
        {
            Vector2 pointerPos = Vector2.zero;
            
            if (isMouseClicked) 
                pointerPos = Mouse.current.position.ReadValue();
            else if (isTouched) 
                pointerPos = Touchscreen.current.primaryTouch.position.ReadValue();

            // Nếu script được gắn vào một UI element
            if (panelRect != null)
            {
                // Xác định camera của Canvas để tính toán chính xác tọa độ
                Camera cam = null;
                if (parentCanvas != null && parentCanvas.renderMode != RenderMode.ScreenSpaceOverlay)
                {
                    cam = parentCanvas.worldCamera;
                }

                // Kiểm tra xem vị trí con trỏ chuột CÓ NẰM TRONG bảng setting không
                bool isClickInside = RectTransformUtility.RectangleContainsScreenPoint(panelRect, pointerPos, cam);

                // NẾU click RA NGOÀI bảng setting -> Tắt bảng
                if (!isClickInside)
                {
                    ClosePanel();
                }
            }
            else // Nếu không phải là UI, click ở đâu cũng tắt
            {
                ClosePanel();
            }
        }
    }

    void ClosePanel()
    {
        gameObject.SetActive(false);
        if (blocker != null)
        {
            blocker.SetActive(false);
        }
    }
}