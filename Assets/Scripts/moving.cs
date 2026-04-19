using Unity.VisualScripting;
using UnityEngine;
using UnityEngine.InputSystem;
using static UnityEngine.GraphicsBuffer;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using TMPro;

public class PlayerMovement : MonoBehaviour
{
    private float lastact;
    [SerializeField] Animator animator;
    private Camera cam;
    private SpriteRenderer spriterend;
    public float speed = 5f;
    private Rigidbody2D rb;
    private float move;
    [SerializeField] public float jumpForce = 5f;

    void Start()
    {
        lastact = 1;
        cam = Camera.main;
        rb = GetComponent<Rigidbody2D>();
        spriterend = GetComponent<SpriteRenderer>();
    }

    void Update()
    {
        // If an input field is focused, disable movement and running animation
        if (IsTypingInInputField())
        {
            move = 0;
            animator.SetBool("isRunning", false);
            return;
        }

        move = Keyboard.current.aKey.isPressed ? -1 :
               Keyboard.current.dKey.isPressed ? 1 : 0;
        if (move != 0) lastact = move;
        if (lastact == -1) animator.SetBool("isLeft", true);
        else animator.SetBool("isLeft", false);
        if (lastact == -1) animator.SetBool("isRight", false);
        else animator.SetBool("isRight", true);
        if (move != 0)
        {
            animator.SetBool("isRunning", true);
        }
        else
        {
            animator.SetBool("isRunning", false);
        }

        // Jump logic when W is pressed
        if (Keyboard.current.wKey.wasPressedThisFrame && Mathf.Abs(rb.linearVelocity.y) < 0.01f)
        {
            rb.AddForce(Vector2.up * jumpForce, ForceMode2D.Impulse);
        }
    }

    private bool IsTypingInInputField()
    {
        if (EventSystem.current == null) return false;
        var selected = EventSystem.current.currentSelectedGameObject;
        if (selected == null) return false;
        // Check legacy UI InputField
        if (selected.GetComponent<InputField>() != null) return true;
        // Check TextMeshPro input field
        if (selected.GetComponent<TMP_InputField>() != null) return true;
        return false;
    }

    private void LateUpdate()
    {
        // Chỉ đuổi theo X, giữ nguyên Y của camera (hoặc đặt một giá trị cố định)
        // Ở đây tôi giữ target.y cố định để background không nhảy theo nhân vật
        Vector3 target = new Vector3(
            transform.position.x,
            cam.transform.position.y, // Giữ nguyên Y hiện tại của camera
            -10
        );

        if (cam.transform.position.x != target.x)
        {
            cam.transform.position = Vector3.Lerp(
                cam.transform.position,
                target,
                5f * Time.deltaTime
            );
        }
    }
    void FixedUpdate()
    {
        rb.linearVelocity = new Vector2(move * speed, rb.linearVelocity.y);
    }
}