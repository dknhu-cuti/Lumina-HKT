using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;
public class Buttonbehavior : MonoBehaviour
{
    private bool isLoading;
    [SerializeField] string filename;
    [SerializeField] Animator animator;
    public void StartGame(string levelname)
    {
        if (isLoading) return;

        if (levelname.Trim().ToLower() == "back")
        {
            if (!string.IsNullOrEmpty(Buttonbehavior1.previousSceneName))
            {
                StartCoroutine(Loadlevel(Buttonbehavior1.previousSceneName, true));
            }
            else
            {
                StartCoroutine(Loadlevel("Menu", true));
            }
        }
        else
        {
            StartCoroutine(Loadlevel(levelname, false));
        }
    }

    IEnumerator Loadlevel(string levelname, bool isGoingBack)
    {
        isLoading = true;

        if (animator != null)
        {
            animator.SetTrigger("End");
            yield return new WaitForSeconds(1f);
        }

        if (!isGoingBack)
        {
            Buttonbehavior1.previousSceneName = SceneManager.GetActiveScene().name;
        }

        SceneManager.LoadScene(levelname);
    }

    public void QuitGame()
    {
        Debug.Log("Quit game");
        Application.Quit();
    }
}
