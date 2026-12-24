"""Run actual Unity camera callbacks and compare preview UV coordinates to HandTracker.orient."""
from pathlib import Path
import os
import shutil
import struct
from subprocess import run
from tempfile import TemporaryDirectory
import numpy as np

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parents[4]/'unity/Assets'
ANDROID = Path('C:/Program Files/Unity/Hub/Editor/6000.5.5f1/Editor/Data/PlaybackEngines/AndroidPlayer')
JDK = ANDROID/'OpenJDK/bin'
CACHE = Path.home()/'.gradle/caches/9.1.0/transforms'


def capture(path):
    for f in (HERE/'Capture.cs',ASSETS/'Scripts/SignCamera.cs',ASSETS/'Scripts/SignRecognizer.cs'):
        shutil.copyfile(f,path/f.name)
    (path/'Capture.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
        '<TargetFramework>net8.0</TargetFramework><OutputType>Exe</OutputType></PropertyGroup></Project>')
    run(['dotnet','run','-c','Release'],cwd=path,check=True)
    jars = [next(CACHE.glob(f'*/workspace/transformed/jetified-tasks-{name}-0.10.35-runtime.jar'))
            for name in ('core','vision')]
    cp = os.pathsep.join(map(str,[ANDROID/'SDK/platforms/android-36/android.jar',*jars,path]))
    tracker = ASSETS/'Plugins/Android/HandTracker.java'
    # The desktop test invokes orient directly, so also check submit forwards both flags in order.
    wiring = 'orient(rgba,oriented,width,height,rotation,verticallyMirrored,mirrorX);'
    assert wiring in ''.join(tracker.read_text('utf8').split())
    run([JDK/'javac','-cp',cp,'-d',path,tracker,HERE/'Orient.java'],check=True)
    run([JDK/'java','-cp',cp,'com.syfanyi.signcompanion.Orient'],cwd=path,check=True)


def compare(path):
    pixels = 0
    with (path/'captures.bin').open('rb') as c, (path/'java.bin').open('rb') as j:
        for i in range(48):
            w,h,rot,flip,left,z,ux,uy,uw,uh = struct.unpack('<iii??5f',c.read(34))
            src = np.frombuffer(c.read(4*w*h),'<i4').reshape(h,w)
            assert np.array_equal(src.ravel(),np.arange(1,w*h+1))
            width,height = (w,h) if rot in (0,180) else (h,w)
            dst = np.frombuffer(j.read(4*w*h),'<i4').reshape(height,width)

            # Inverse-transform screen pixel centres to the unrotated RawImage UV coordinates.
            y,x = np.mgrid[0:height,0:width]
            cx,cy = x+.5-width/2,height/2-y-.5
            a = np.deg2rad(z)
            u = (np.cos(a)*cx+np.sin(a)*cy)/w+.5
            v = (-np.sin(a)*cx+np.cos(a)*cy)/h+.5
            col,row = ((ux+uw*u)*w).astype(int),((uy+uh*v)*h).astype(int)
            shown = src[row,col]
            target = np.rot90(src if flip else src[::-1],-rot//90)
            assert np.array_equal(target,shown),('preview',i)
            expected = shown[:,::-1] if left else shown
            assert np.array_equal(dst,expected),('tracker',i)
            assert not np.array_equal(dst,expected[:,::-1]),('ambiguous reflection',i)
            pixels += width*height
        assert not c.read() and not j.read()
    print('PASS',pixels,'pixels in 48 cases, 48 extra reflections rejected')


if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        capture(Path(tmp))
        compare(Path(tmp))
