using System.Collections;
using UnityEngine;
using UnityEngine.EventSystems;

public sealed class TouchFeedback : MonoBehaviour, IPointerDownHandler, IPointerUpHandler
{
    public static bool Reduced
    {
        get
        {
#if UNITY_ANDROID && !UNITY_EDITOR
            using (var animator = new AndroidJavaClass("android.animation.ValueAnimator"))
                return !animator.CallStatic<bool>("areAnimatorsEnabled");
#else
            return false;
#endif
        }
    }

    public void OnPointerDown(PointerEventData e) => Change(.965f);
    public void OnPointerUp(PointerEventData e) => Change(1);
    void OnDisable() => transform.localScale = Vector3.one;

    void Change(float scale)
    {
        StopAllCoroutines();
        if (!Reduced) StartCoroutine(Scale(scale));
        else transform.localScale = Vector3.one;
    }

    IEnumerator Scale(float end)
    {
        float from = transform.localScale.x;
        for (float t=0; t<1; t+=Time.unscaledDeltaTime/.1f)
        {
            transform.localScale = Vector3.one * Mathf.SmoothStep(from,end,t);
            yield return null;
        }
        transform.localScale = Vector3.one * end;
    }
}
