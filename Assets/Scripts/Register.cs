using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public class Register : MonoBehaviour
{
    public string file;

    public void LoadLevel()
    {
        SceneManager.LoadScene(file);
    }
}