"""Prepare the owner's local Yanhe 1.0 PMX for the signing scene. Do not redistribute."""
from collections import defaultdict
from pathlib import Path
from shutil import copyfile
from struct import pack

import numpy as np
from pymeshio.pmx import reader


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / '椛暗式-言和ver1.0' / '椛暗式-言和ver1.0.pmx'
DEST = ROOT / 'unity/Assets/Resources/LocalCharacter'
MORPHS = 'あ え い う お 口角上げ まばたき 笑い にこり 上 困る びっくり'.split()


def weights(d):
    # Unity uses linear skinning. SDEF keeps both original bone contributions.
    if hasattr(d, 'weight3'):
        pairs = [(getattr(d, f'index{i}'), getattr(d, f'weight{i}')) for i in range(4)]
    elif hasattr(d, 'weight0'):
        pairs = [(d.index0, d.weight0), (d.index1, 1 - d.weight0)]
    else:
        pairs = [(d.index0, 1)]
    pairs = sorted(((i, w) for i, w in pairs if w > 0), key=lambda t: -t[1])
    total = sum(w for i, w in pairs)
    return [(i, w / total) for i, w in pairs]


def convert():
    model = reader.read_from_file(str(SOURCE))
    bones = {b.name: i for i, b in enumerate(model.bones)}
    joints = np.array([b.position.to_tuple() for b in model.bones])
    origin = (joints[bones['左腕']] + joints[bones['右腕']]) / 2
    scale = joints[bones['左腕'], 0] - joints[bones['右腕'], 0]
    joints = (joints - origin) / scale
    for side in ('左', '右'):
        for start, end, stem in [('腕','ひじ','腕捩'), ('ひじ','手首','手捩')]:
            pivot = joints[bones[side + start]]
            axis = joints[bones[side + end]] - pivot
            axis /= np.linalg.norm(axis)
            for suffix in ('', '1', '2', '3'):
                joint = joints[bones[side + stem + suffix]]
                joint[:] = pivot + ((joint - pivot) @ axis) * axis
    vertices = model.vertices
    pos = (np.array([v.position.to_tuple() for v in vertices]) - origin) / scale
    influences = [weights(v.deform) for v in vertices]
    # No cloth simulation in signing mode. Merge rigid followers with the same
    # ancestor to keep the mobile skinning palette below 128 matrices.
    for pairs in influences:
        for n, (b, w) in enumerate(pairs):
            if model.bones[b].name.startswith('外套_'):
                pairs[n] = (bones['上半身2'], w)
    groups = defaultdict(list)
    indices = np.array(model.indices)
    start = 0
    for mat in model.materials:
        tri = indices[start:start+mat.vertex_count].reshape(-1, 3)
        start += mat.vertex_count
        if not mat.alpha or mat.name in ('衣-內著上', 'biaoq1', 'biaoq'):
            continue
        tri = tri[pos[tri, 1].max(axis=1) > -3.2]
        if not len(tri):
            continue
        if mat.name == '體':
            # Use a navy high-neck panel under the jacket to contrast with fingers.
            torso = np.array([model.bones[w[0][0]].name.startswith(('上半身','下半身','左胸','右胸','首','左肩','右肩')) for w in influences])
            shirt = torso[tri].any(axis=1) & (pos[tri, 1].mean(axis=1) < .36)
            groups['Shirt', 2].extend(tri[shirt])
            tri = tri[~shirt]
        if mat.name in ('衣-外套', '衣-外套+'):
            for side in ('右', '左'):
                elbow, wrist = (joints[bones[side + part]] for part in ('ひじ','手首'))
                axis = (wrist - elbow) / np.linalg.norm(wrist - elbow)
                for i in np.unique(tri):
                    if not model.bones[influences[i][0][0]].name.startswith((side+'ひじ', side+'手捩')):
                        continue
                    length = (pos[i] - elbow) @ axis
                    if length <= 0:
                        continue
                    # Pull the wide cuffs up the forearm and remove wrist influence.
                    radius = pos[i] - elbow - length * axis
                    pos[i] = elbow + .685 * length * axis + radius * (1 - min(.39, length * .52))
                    if any(b == bones[side+'手首'] for b, _ in influences[i]):
                        influences[i] = [(bones[side+'手捩'], 1)]
        tex = Path(model.textures[mat.texture_index].replace('\\', '/'))
        groups[tex.stem, 0 if mat.flag & 1 else 2].extend(tri)

    DEST.mkdir(exist_ok=True)
    used = np.unique(np.concatenate(list(groups.values())))
    ids = np.full(len(vertices), -1, dtype=int)
    ids[used] = np.arange(len(used))
    active = {i for v in used for i, _ in influences[v]}
    for name, i in bones.items():
        if name in ('上半身2','頭','首') or name[1:].startswith(('親指','人指','中指','薬指','小指','手捩','腕捩','手首','ひじ','腕','肩')):
            active.add(i)
    for i in sorted(bones.values(), reverse=True):
        parent = model.bones[i].parent_index
        if i in active and parent >= 0:
            assert parent < i
            active.add(parent)
    remap = {b: i for i, b in enumerate(sorted(active))}
    assert len(used) < 65536 and len(active) < 128
    with (DEST/'Rig.bytes').open('wb') as f:
        def write(fmt, *args):
            f.write(pack('<' + fmt, *args))

        def label(s):
            data = s.encode()
            write('B', len(data))
            f.write(data)

        write('4si', b'SCR1', len(active))
        for i in remap:
            b = model.bones[i]
            label(b.name)
            parent = b.parent_index
            if b.name[1:] in ('ひじ', '手首'):
                # Main twist bones deform only the sleeve, never move IK targets.
                parent = model.bones[parent].parent_index
            write('i3f', remap[parent] if parent >= 0 else -1, *joints[i])
        write('i', len(used))
        for i in used:
            v = vertices[i]
            pairs = [(remap[b], w) for b, w in influences[i]]
            pairs += [(0, 0)] * (4 - len(pairs))
            indices4, weights4 = zip(*pairs)
            write('8f4B4f', *pos[i], *v.normal.to_tuple(), v.uv.x, 1-v.uv.y, *indices4, *weights4)
        write('i', len(groups))
        for (name, cull), faces in groups.items():
            if name != 'Shirt':
                copyfile(SOURCE.parent/'tex'/(name+'.png'), DEST/(name+'.png'))
            label(name)
            write('ii', cull, len(faces)*3)
            f.write(ids[np.asarray(faces)].astype('<u2').tobytes())
        write('i', len(MORPHS))
        for name in MORPHS:
            morph = next(a for a in model.morphs if a.name == name and a.morph_type == 1)
            delta = [(ids[d.vertex_index], np.array(d.position_offset.to_tuple())/scale)
                     for d in morph.offsets if ids[d.vertex_index] >= 0]
            assert delta
            label(name)
            write('i',len(delta))
            for i, offset in delta:
                write('H3f', i, *offset)
    print(len(used), 'vertices,', len(remap), 'bones,', len(groups), 'draw groups,', len(MORPHS), 'expressions')


if __name__ == '__main__':
    convert()
