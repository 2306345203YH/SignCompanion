using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;
using UnityEngine.Rendering;

public sealed class SignCharacter : MonoBehaviour
{
    const string Folder = "LocalCharacter/";
    readonly Dictionary<string, Transform> bones = new Dictionary<string, Transform>();
    public SkinnedMeshRenderer Skin { get; private set; }
    Mesh mesh;
    Material[] materials;
    Twist[] twists;

    public static SignCharacter Load(Transform parent)
    {
        var asset = Resources.Load<TextAsset>(Folder + "Rig");
        if (!asset) throw new FileNotFoundException("缺少本地人物资源，请先执行 tools/character/convert.py");
        var go = new GameObject("SignCharacter") { layer = parent.gameObject.layer };
        go.transform.SetParent(parent, false);
        var character = go.AddComponent<SignCharacter>();
        using (var stream = new MemoryStream(asset.bytes, false))
        using (var reader = new BinaryReader(stream))
            character.Read(reader);
        return character;
    }

    public Transform Bone(string name) => bones[name];

    public void Morph(string name, float weight01)
    {
        int index = mesh.GetBlendShapeIndex(name);
        if (index < 0) throw new ArgumentException("Unknown expression " + name);
        Skin.SetBlendShapeWeight(index, 100 * Mathf.Clamp01(weight01));
    }

    static Vector3 Vector(BinaryReader r) => new Vector3(r.ReadSingle(), r.ReadSingle(), r.ReadSingle());

    void Read(BinaryReader r)
    {
        if (new string(r.ReadChars(4)) != "SCR1") throw new InvalidDataException("Incorrect character format");
        var rig = new Transform[r.ReadInt32()];
        var bind = new Matrix4x4[rig.Length];
        for (int i = 0; i < rig.Length; i++)
        {
            string bone = r.ReadString();
            int parent = r.ReadInt32();
            Vector3 position = Vector(r);
            var joint = new GameObject(bone) { layer = gameObject.layer }.transform;
            joint.SetParent(transform, false);
            joint.localPosition = position;
            if (parent >= 0) joint.SetParent(rig[parent], true);
            bones.Add(bone, joint);
            rig[i] = joint;
            bind[i] = Matrix4x4.Translate(-position);
        }
        int count = r.ReadInt32();
        var vertices = new Vector3[count];
        var normals = new Vector3[count];
        var uv = new Vector2[count];
        var weights = new BoneWeight[count];
        for (int i = 0; i < count; i++)
        {
            vertices[i] = Vector(r);
            normals[i] = Vector(r);
            uv[i] = new Vector2(r.ReadSingle(), r.ReadSingle());
            weights[i] = new BoneWeight {
                boneIndex0 = r.ReadByte(), boneIndex1 = r.ReadByte(),
                boneIndex2 = r.ReadByte(), boneIndex3 = r.ReadByte(),
                weight0 = r.ReadSingle(), weight1 = r.ReadSingle(),
                weight2 = r.ReadSingle(), weight3 = r.ReadSingle()
            };
        }
        mesh = new Mesh { name = "Signing avatar", vertices = vertices, normals = normals,
            uv = uv, bindposes = bind, boneWeights = weights, subMeshCount = r.ReadInt32() };
        var shader = Resources.Load<Shader>("SignCharacter");
        if (!shader) throw new FileNotFoundException("Missing SignCharacter shader");
        materials = new Material[mesh.subMeshCount];
        for (int i = 0; i < materials.Length; i++)
        {
            string texture = r.ReadString();
            var material = materials[i] = new Material(shader) { name = texture };
            material.SetFloat("_Cull", r.ReadInt32());
            if (texture == "Shirt") material.color = new Color(.12f, .22f, .39f);
            else
            {
                var map = Resources.Load<Texture2D>(Folder + texture);
                if (!map) throw new FileNotFoundException("Missing texture " + texture);
                material.mainTexture = map;
            }
            if (texture == "face" || texture == "facet") material.SetFloat("_Shade", .35f);
            if (texture == "body") material.SetFloat("_Shade", 1.3f);
            var triangles = new int[r.ReadInt32()];
            for (int j = 0; j < triangles.Length; j++) triangles[j] = r.ReadUInt16();
            mesh.SetTriangles(triangles, i, false);
        }
        int morphs = r.ReadInt32();
        var delta = new Vector3[count];
        for (int i = 0; i < morphs; i++)
        {
            string expression = r.ReadString();
            int changes = r.ReadInt32();
            Array.Clear(delta, 0, delta.Length);
            for (int j = 0; j < changes; j++) delta[r.ReadUInt16()] = Vector(r);
            mesh.AddBlendShapeFrame(expression, 100, delta, null, null);
        }
        if (r.BaseStream.Position != r.BaseStream.Length) throw new InvalidDataException("Unexpected rig data");
        mesh.RecalculateBounds();
        Skin = gameObject.AddComponent<SkinnedMeshRenderer>();
        Skin.sharedMesh = mesh;
        Skin.sharedMaterials = materials;
        Skin.bones = rig;
        Skin.rootBone = transform;
        Skin.localBounds = new Bounds(Vector3.zero, Vector3.one * 7);
        Skin.quality = SkinQuality.Bone4;
        Skin.shadowCastingMode = ShadowCastingMode.Off;
        Skin.receiveShadows = false;
        twists = new[] { new Twist(this, "右", true), new Twist(this, "右", false),
                         new Twist(this, "左", true), new Twist(this, "左", false) };
    }

    // Deform the sleeve and the forearm without changing the joints used by IK.
    sealed class Twist
    {
        readonly Transform source;
        readonly Transform[] helpers;
        readonly Vector3 axis;
        readonly bool upper;

        public Twist(SignCharacter model, string side, bool upperArm)
        {
            upper = upperArm;
            string prefix = side + (upper ? "腕捩" : "手捩");
            helpers = new[] { model.Bone(prefix + "1"), model.Bone(prefix + "2"),
                              model.Bone(prefix + "3"), model.Bone(prefix) };
            source = model.Bone(side + (upper ? "腕" : "手首"));
            axis = (upper ? model.Bone(side + "ひじ") : source).localPosition.normalized;
        }

        public void Apply()
        {
            var q = source.localRotation;
            var v = Vector3.Project(new Vector3(q.x, q.y, q.z), axis);
            var twist = new Quaternion(v.x, v.y, v.z, q.w).normalized;
            // At the half turn the two equivalent signs of a quaternion must agree.
            float limit = Mathf.SmoothStep(0,1,Mathf.InverseLerp(140,180,Quaternion.Angle(Quaternion.identity,twist)));
            for (int i = 0; i < helpers.Length; i++)
            {
                float amount = Mathf.Lerp((i + 1) * .25f,1,limit);
                helpers[i].localRotation = Quaternion.Slerp(Quaternion.identity,
                    upper ? Quaternion.Inverse(twist) : twist, upper ? 1 - amount : amount);
            }
        }
    }

    void LateUpdate()
    {
        foreach (var twist in twists) twist.Apply();
    }

    void OnDestroy()
    {
        if (mesh) Destroy(mesh);
        if (materials != null)
            foreach (var material in materials) if (material) Destroy(material);
    }
}
