using UnityEngine;
using UnityEngine.Rendering.Universal;

public class adjustlight : MonoBehaviour
{
    public GameObject conbo; // Player
    public Animator animator;

    [Header("Offset khi bên phải")]
    public Vector3 offsetRight = new Vector3(-1.94f, 3.66f, 0f);

    [Header("Offset khi bên trái")]
    public Vector3 offsetLeft = new Vector3(-4.14f, 2.7f, 0f);

    void LateUpdate()
    {
        if (conbo == null || animator == null) return;

        bool isRight = animator.GetBool("isRight");

        // Dùng localPosition vì Light đã là con (child) của Player
        // Bạn chỉ cần gõ đúng tọa độ X, Y mà bạn thấy trong bảng Transform vào 2 ô offset
        if (isRight)
        {
            transform.localPosition = offsetRight;
        }
        else
        {
            transform.localPosition = offsetLeft;
        }
    }
}
