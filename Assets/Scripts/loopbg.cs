using UnityEngine;

public class LoopBackground : MonoBehaviour
{
    [Header("Cấu hình mục tiêu")]
    public Transform mainCamera; // Kéo Main Camera vào đây

    [Header("Thông số lặp")]
    public float segmentWidth;   // Chiều rộng của 1 cụm BG (ví dụ: 20)

    // Biến để theo dõi vị trí trước đó nhằm xác định hướng di chuyển
    private float startPosition;

    void Start()
    {
        // Ghi nhớ vị trí X ban đầu của object này
        startPosition = transform.position.x;

        // Nếu quên không kéo Camera vào, script tự đi tìm cái MainCamera
        if (mainCamera == null)
            mainCamera = Camera.main.transform;
    }

    void LateUpdate()
    {
        // Tính toán khoảng cách mà Camera đã đi được so với điểm bắt đầu của BG này
        float distanceTravelled = mainCamera.position.x - startPosition;

        // Nếu Camera đã đi quá chiều rộng của 1 cụm (segmentWidth)
        if (distanceTravelled > segmentWidth)
        {
            // Nhảy lên phía trước 2 lần chiều rộng (để nối đuôi cụm kia)
            startPosition += segmentWidth * 2;
            UpdatePosition();
        }
        // Nếu Camera đi lùi về phía sau
        else if (distanceTravelled < -segmentWidth)
        {
            // Nhảy lùi lại phía sau
            startPosition -= segmentWidth * 2;
            UpdatePosition();
        }
    }

    void UpdatePosition()
    {
        transform.position = new Vector3(startPosition, transform.position.y, transform.position.z);
    }
}