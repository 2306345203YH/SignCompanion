"""Compile HandTracker with the local SDK and compare crop transforms to extract_hands.py."""
import io
import itertools
import os
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from zipfile import ZipFile

from PIL import Image
import numpy as np

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(HERE.parents[1]))
from extract_hands import detect, create_detector, WORK
ANDROID=Path('C:/Program Files/Unity/Hub/Editor/6000.5.5f1/Editor/Data/PlaybackEngines/AndroidPlayer')
SDK=ANDROID/'SDK'
JDK=ANDROID/'OpenJDK/bin'
CACHE=Path.home()/'.gradle/caches/9.1.0/transforms'


def build(path):
    jars=[next(CACHE.glob(f'*/workspace/transformed/jetified-tasks-{name}-0.10.35-runtime.jar'))
          for name in ['core','vision']]
    platform=SDK/'platforms/android-36/android.jar'
    cp=os.pathsep.join(map(str,[platform,*jars,path]))
    subprocess.run([JDK/'javac','-cp',cp,'-d',path,
                    ROOT/'unity/Assets/Plugins/Android/HandTracker.java',HERE/'CropCheck.java'],check=True)
    subprocess.run([JDK/'java','-cp',SDK/'build-tools/36.0.0/lib/d8.jar','com.android.tools.r8.D8',
                    '--min-api','28','--lib',platform,'--classpath',jars[0],'--classpath',jars[1],
                    '--output',path,*path.rglob('HandTracker*.class')],check=True)
    assert (path/'classes.dex').read_bytes().startswith(b'dex\n')
    return [JDK/'java','-cp',cp,'com.syfanyi.signcompanion.CropCheck']


class Reference:
    def __init__(self, detector):
        self.detector=detector
        self.crop=None

    def detect(self, frame):
        self.crop=frame.numpy_view().copy()
        if self.detector:
            res=self.detector.detect(frame)
            if res.hand_landmarks:
                self.xyz=np.array([(p.x,p.y,p.z) for p in res.hand_landmarks[0]],np.float32)
                self.real=True
                return res
        self.real=False
        self.xyz=np.linspace(-.25,1.25,63,dtype=np.float32).reshape(21,3)
        hand=[SimpleNamespace(x=float(x),y=float(y),z=float(z)) for x,y,z in self.xyz]
        side=SimpleNamespace(category_name='Left',score=.8)
        return SimpleNamespace(handedness=[[side]],hand_landmarks=[hand])


def samples():
    rng=np.random.default_rng(105)
    for i,(rot,flip,mirror) in enumerate(itertools.product(range(0,360,90),[False,True],[False,True])):
        image=rng.integers(0,256,(127,83,3) if i%2 else (83,127,3),np.uint8)
        pose=np.zeros((33,4),np.float32)
        x,y=rng.uniform(.1,.9,2)
        pose[11]=x-.13,y,0,.5
        pose[12]=x+.13,y+.03,0,1
        yield image,rot,flip,mirror,pose,None
    for visibility,shift in [(.49,.3),(1,.001),(1,1.0),(.5,.125),(1,.22)]:
        pose=np.zeros((33,4),np.float32)
        pose[11]=.5-shift,.8,0,visibility
        pose[12]=.5+shift,.8,0,1
        yield rng.integers(0,256,(480,640,3),np.uint8),270,False,False,pose,None
    with create_detector() as detector:
        for code in ('1925','2092','5094','1325','5742'):
            poses=np.load(WORK/f'pose/1/{code}.npy')
            with ZipFile(WORK/f'csl/1/{code}.zip') as z:
                for i,name in enumerate(sorted(z.namelist())):
                    with Image.open(io.BytesIO(z.read(name))) as f:
                        yield np.asarray(f.convert('RGB')),90*(i%4),bool(i&4),bool(i&8),poses[i],detector


def check(cmd):
    reference=[]
    request=io.BytesIO()
    for rgb,rot,flip,mirror,pose,detector in samples():
        frame=Reference(detector)
        target=detect(frame,rgb,pose)
        raw=np.rot90(rgb[:,::-1] if mirror else rgb,rot//90)
        if not flip: raw=raw[::-1]
        h,w=raw.shape[:2]
        request.write(struct.pack('>iii??',w,h,rot,flip,mirror))
        request.write(pose.astype('>f4').tobytes())
        request.write(np.pad(raw,((0,0),(0,0),(0,1)),constant_values=255).tobytes())
        if frame.crop is not None: request.write(frame.xyz.astype('>f4').tobytes())
        reference.append((frame,target[0,2:]))
    data=struct.pack('>i',len(reference))+request.getvalue()
    result=subprocess.run(cmd,input=data,stdout=subprocess.PIPE,check=True)
    response=io.BytesIO(result.stdout)
    real=skipped=pixels=0
    maximum=0
    for frame,target in reference:
        size=struct.unpack('>i',response.read(4))[0]
        if frame.crop is None:
            assert size==0
            skipped+=1
            continue
        assert size==frame.crop.shape[0]
        rgba=np.frombuffer(response.read(size*size*4),np.uint8).reshape(size,size,4)
        assert np.array_equal(rgba[:,:,:3],frame.crop) and np.all(rgba[:,:,3]==255)
        points=np.frombuffer(response.read(63*4),'>f4')
        maximum=max(maximum,float(np.abs(points-target).max()))
        np.testing.assert_allclose(points,target,rtol=0,atol=1.2e-7)
        pixels+=size*size
        real+=frame.real
    assert real and skipped==2 and not response.read()
    print(f'PASS javac + D8 API 28, 16 orientations, {len(reference)} cases, {skipped} skips, '
          f'{pixels} RGBA pixels, {real} real hand frames, max xyz error {maximum}')


if __name__=='__main__':
    with TemporaryDirectory(dir=HERE) as tmp:
        check(build(Path(tmp)))
