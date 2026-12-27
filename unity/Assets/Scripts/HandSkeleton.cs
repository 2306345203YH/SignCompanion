using UnityEngine;
using UnityEngine.UI;

// MediaPipe HandLandmarker topology. Points are already in upright, full-frame coordinates.
public sealed class HandSkeleton : MaskableGraphic
{
    static readonly int[] Edges = {
        0,1, 1,2, 2,3, 3,4, 0,5, 5,6, 6,7, 7,8, 5,9, 9,10, 10,11,
        11,12, 9,13, 13,14, 14,15, 15,16, 13,17, 0,17, 17,18, 18,19, 19,20
    };
    static readonly Color32 Shadow = new Color32(8,29,66,206);
    static readonly Color32 Blue = new Color32(71,191,255,255);
    static readonly Color32 White = new Color32(255,255,255,255);
    readonly Vector2[] points = new Vector2[42];
    int count;

    public static HandSkeleton Create(Transform lens)
    {
        var obj = new GameObject("HandSkeleton", typeof(RectTransform));
        obj.transform.SetParent(lens, false);
        obj.AddComponent<CanvasRenderer>();
        var skeleton = obj.AddComponent<HandSkeleton>();
        skeleton.raycastTarget = false;
        return skeleton;
    }

    public void Show(float[] hands, float width, float height, bool reflect)
    {
        count = (int)hands[0];
        rectTransform.sizeDelta = new Vector2(width, height);
        for (int h=0; h<count; h++)
            for (int j=0; j<21; j++)
            {
                int p = 3 + 65*h + 3*j;
                float x = Mathf.Clamp01(hands[p]) - .5f;
                points[21*h+j] = new Vector2((reflect ? -x : x)*width,
                                              (.5f - Mathf.Clamp01(hands[p+1]))*height);
            }
        enabled = count != 0;
        if (enabled) SetVerticesDirty();
    }

    protected override void OnPopulateMesh(VertexHelper mesh)
    {
        mesh.Clear();
        for (int h=0; h<count; h++)
        {
            int start=h*21;
            float dx=points[start+9].x-points[start].x;
            float dy=points[start+9].y-points[start].y;
            float scale=.58f+.42f*Mathf.Clamp01(Mathf.Sqrt(dx*dx+dy*dy)/40f);
            Draw(mesh,start,1.55f*scale,2.5f*scale,Shadow,Shadow);
            Draw(mesh,start,.94f*scale,1.6f*scale,Blue,White);
        }
    }

    void Draw(VertexHelper mesh, int start, float half, float radius, Color32 line, Color32 joint)
    {
        for (int i=0; i<Edges.Length; i+=2)
        {
            var a = points[start+Edges[i]];
            var b = points[start+Edges[i+1]];
            var offset = new Vector2(b.y-a.y,a.x-b.x).normalized * half;
            int k = mesh.currentVertCount;
            mesh.AddVert(a-offset,line,Vector2.zero);
            mesh.AddVert(b-offset,line,Vector2.zero);
            mesh.AddVert(b+offset,line,Vector2.zero);
            mesh.AddVert(a+offset,line,Vector2.zero);
            mesh.AddTriangle(k,k+1,k+2);
            mesh.AddTriangle(k,k+2,k+3);
        }
        for (int j=start; j<start+21; j++)
        {
            int k = mesh.currentVertCount;
            mesh.AddVert(points[j],joint,Vector2.zero);
            for (int i=0; i<8; i++)
            {
                float a = i*Mathf.PI/4;
                var p = points[j] + new Vector2(Mathf.Cos(a), Mathf.Sin(a))*radius;
                mesh.AddVert(p,joint,Vector2.zero);
                if (i>0) mesh.AddTriangle(k,k+i,k+i+1);
            }
            mesh.AddTriangle(k,k+8,k+1);
        }
    }
}
