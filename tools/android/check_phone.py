"""Android smoke test for the Unity build. Only playback is inspected in memory."""
import argparse
from pathlib import Path
import re
import subprocess
import sys
import time
from zipfile import ZipFile

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
UNITY = ROOT / 'unity'
APK = UNITY / 'build/ChineseSignCompanion.apk'
VERSION = (UNITY / 'ProjectSettings/ProjectVersion.txt').read_text().splitlines()[0].split()[1]
ENGINE = Path('C:/Program Files/Unity/Hub/Editor') / VERSION / 'Editor/Data/PlaybackEngines/AndroidPlayer'
BUILD = ENGINE / 'SDK/build-tools/36.0.0'
PACKAGE = 'com.syfanyi.signcompanion'
ACTIVITY = 'com.unity3d.player.UnityPlayerGameActivity'
STEPS = ['VIDEO_READY', 'CAMERA_READY', 'CAPTURE_STARTED', 'CAPTURE_DONE', 'CAMERA_CLOSED', 'VIDEO_READY']


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def run(*command, timeout=20):
    return subprocess.run(command, check=True, capture_output=True, timeout=timeout).stdout


def check_apk():
    subprocess.run([sys.executable, '-I', ROOT / 'tools/check_apk.py'], check=True, timeout=60)
    run(ENGINE / 'OpenJDK/bin/java.exe', '-jar', BUILD / 'lib/apksigner.jar', 'verify', APK)
    info = run(BUILD / 'aapt.exe', 'dump', 'badging', APK).decode()
    for item in [f"package: name='{PACKAGE}'", f"launchable-activity: name='{ACTIVITY}'",
                 "uses-permission: name='android.permission.CAMERA'", "native-code: 'arm64-v8a'"]:
        require(item in info, 'APK 缺少 ' + item)
    with ZipFile(APK) as apk:
        meta = apk.read('assets/bin/Data/Managed/Metadata/global-metadata.dat')
        for step in [*STEPS, 'CAPTURE_INSUFFICIENT']:
            require(('SYFANYI ' + step).encode() in meta, '请重新构建 APK，缺少状态信号 ' + step)
    print('APK 签名、清单、资源及状态信号检查通过', flush=True)


def descriptor(image):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    crop = cv2.resize(gray, (64, 64), interpolation=cv2.INTER_AREA)[10:50, 12:52].astype(np.float32)
    require(crop.std() > 8, '视频画面缺少对比度')
    return (crop - crop.mean()) / crop.std()


def hello_frames():
    video = cv2.VideoCapture(str(UNITY / 'Assets/CSL/Left/9001.mp4'))
    frames = []
    while True:
        ok, image = video.read()
        if not ok:
            break
        require(image.shape[:2] == (256, 256), '问候视频尺寸已改变，请重新核对取景范围')
        # Unity UVs start at the bottom. The 192 px side view starts 8 px below the top.
        frames.append(descriptor(image[8:200, 11:203]))
    video.release()
    require(len(frames) == 15, '问候视频已改变，请重新核对动作帧区间')
    return np.array(frames)


def inspect_playback(screen, reference):
    # Unity draws non-native controls. Derive tab and record centres from the
    # measured left tab and bottom pause button, including device safe insets.
    height, width = screen.shape[:2]
    require(height > width, '请保持手机竖屏并关闭分屏')
    blue = cv2.inRange(screen, (151, 40, 0), (255, 155, 99))
    boxes = cv2.connectedComponentsWithStats(blue)[2][1:]
    tabs = [(x, y, w, h) for x, y, w, h, a in boxes if
            3.5*h < w < 5*h and x < width/2 and y < height*.32 and a > .6*w*h]
    require(len(tabs) == 1, '未找到唯一的文字转手语页签')
    x, y, w, h = map(int, tabs[0])
    pauses = [(px + pw/2, py + ph/2) for px, py, pw, ph, a in boxes if
              2*ph < pw < 3.2*ph and .9*h < ph < 1.15*h and py > height*.65
              and abs(px + pw/2 - (x+w+4*h/46)) < .2*h and a > .6*pw*ph]
    require(len(pauses) == 1, '未找到唯一的暂停键')
    cx, cy = pauses[0]
    text = (round(x+w/2), round(y+h/2))
    camera = (round(2*cx-text[0]), text[1])
    record = (text[0], round(cy-24.5*h/46))
    require(0 < camera[0] < width and text[1] < record[1] < height, '页签坐标越界')
    # Locate only the green-backed reference clip. Compare upper-body motion.
    b, g, r = cv2.split(screen[y+2*h:round(cy-h)].astype(np.int16))
    mask = ((g > 70) & (10*g > 13*r) & (10*g > 11*b)).astype(np.uint8)
    vx, vy, vw, vh = cv2.boundingRect(mask)
    require(abs(vw-vh) < 4 and vw > w and abs(vx+vw/2-cx) < .1*h, '没有看到完整方形视频')
    vy += y+2*h
    frame = descriptor(screen[vy:vy+vh, vx:vx+vw])
    scores = (reference * frame).mean(axis=(1, 2))
    require(scores.max() >= .94, '视频与内置问候示范不一致')
    return int(scores.argmax()), (text, camera, record)


def check_events(log, wanted):
    crash = re.search(r'FATAL EXCEPTION|Fatal signal \d+|Abort message|[A-Za-z.]+Exception:|VideoPlayer Error', log)
    if crash:
        raise RuntimeError('应用异常 ' + crash[0])
    missing = re.search(r'(?m)^SYFANYI CAPTURE_INSUFFICIENT (\d+) (\d+)\s*$', log)
    if missing:
        frames, visible = map(int, missing.groups())
        require(frames >= 8, f'相机只处理了 {frames} 帧，未执行分类')
        raise RuntimeError(f'双肩仅在 {visible}/{frames} 帧内可见，未执行分类')
    seen = re.findall(r'(?m)^SYFANYI ([A-Z_]+)\s*$', log)
    require(seen == STEPS[:len(seen)], f'应用状态顺序异常，已读取 {len(seen)} 个状态')
    return len(seen) >= wanted


class Phone:
    def __init__(self, serial):
        require(bool(re.fullmatch(r'[a-zA-Z0-9_.:\[\]-]+', serial)), '请提供单台设备的完整序列号')
        self.adb = [ENGINE / 'SDK/platform-tools/adb.exe', '-s', serial]
        require(self.command('get-serialno') == serial, '指定设备与响应设备不一致')

    def command(self, *args, timeout=20):
        return run(*self.adb, *args, timeout=timeout).decode('utf8', 'replace').strip()

    def foreground(self):
        focus = self.command('shell', 'dumpsys', 'window')
        require(re.search(r'mCurrentFocus=Window\{[^\n}]*\s'+re.escape(PACKAGE)+r'/', focus),
                '应用未在前台，停止截图及点击')

    def wait(self, step, seconds):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            log = self.command('logcat', '-b', 'main', '-b', 'crash', '-d', '-T', self.since,
                               '--pid='+self.pid, '-v', 'raw', 'Unity:I', 'AndroidRuntime:E', 'libc:F', '*:S')
            ready = check_events(log, step)
            require(self.command('shell', 'pidof', '-s', PACKAGE) == self.pid, '应用已退出或重启')
            if ready:
                print(STEPS[step-1], flush=True)
                return
            time.sleep(.4)
        if step == 2:
            raise RuntimeError('未收到相机就绪信号。请检查手机权限、摄像头占用及系统隐私开关。')
        if step == 4:
            raise RuntimeError('未收到识别调用结束信号。请检查头部、双肩、双手是否完整入镜。')
        raise RuntimeError('等待超时 ' + STEPS[step-1])

    def playback(self):
        reference = hello_frames()
        pointing = False
        start = time.monotonic()
        deadline = start + 22
        while time.monotonic() < deadline:
            self.foreground()
            png = run(*self.adb, 'exec-out', 'screencap', '-p')
            screen = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
            require(screen is not None, '无法读取播放页面')
            try:
                index, buttons = inspect_playback(screen, reference)
            except RuntimeError:
                # Decoder callbacks can precede the first visible frame during splash/fade.
                if time.monotonic() > start + 3:
                    raise
                time.sleep(.2)
                continue
            if index in (3, 4, 5):
                pointing = True
            if pointing and index in (7, 8, 9, 10):
                print('已看到先指向对方再竖起拇指的两段视频帧', flush=True)
                return buttons
            time.sleep(.14)
        raise RuntimeError('未依次看到两段问候动作，检查播放是否停顿或 USB 传输是否过慢')

    def tap(self, xy):
        self.foreground()
        self.command('shell', 'input', 'tap', *map(str, xy))

    def test(self):
        require(int(self.command('shell', 'getprop', 'ro.build.version.sdk')) >= 28, '需要 Android 9 或以上')
        require('arm64-v8a' in self.command('shell', 'getprop', 'ro.product.cpu.abilist').split(','), '需要 ARM64')
        require('Success' in self.command('install', '-r', APK, timeout=180), '安装未成功')
        self.since = str(int(self.command('shell', 'date', '+%s'))) + '.000'
        launch = self.command('shell', 'am', 'start', '-W', '-n', PACKAGE+'/'+ACTIVITY, timeout=60)
        require('Status: ok' in launch, '启动未成功')
        self.pid = self.command('shell', 'pidof', '-s', PACKAGE)
        require(self.pid.isdigit(), '未找到应用进程')
        self.wait(1, 30)
        text, camera, record = self.playback()
        print('若手机弹窗，请确认允许本应用使用相机。头、上身和双手请完整入镜。', flush=True)
        closed = False
        try:
            self.tap(camera)
            self.wait(2, 60)
            print('放下双手，看到开始提示后做一个词，再放下双手。', flush=True)
            time.sleep(2)
            self.tap(record)
            self.wait(3, 8)
            self.wait(4, 12)
            time.sleep(.6)
            self.tap(text)
            self.wait(5, 8)
            closed = True
        finally:
            if not closed:
                self.command('shell', 'am', 'force-stop', '--user', 'current', PACKAGE)
        self.wait(6, 15)
        self.playback()
        self.wait(6, 5)
        print('手机播放、相机、识别调用及恢复播放均完成。请另行核对手语含义。')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Unity 安卓应用真机流程验证')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check-apk', action='store_true', help='只检查 APK，不访问手机')
    mode.add_argument('--serial', help='安装并测试的已授权调试设备序列号')
    args = parser.parse_args()
    try:
        check_apk()
        if not args.check_apk:
            Phone(args.serial).test()
    except subprocess.CalledProcessError as error:
        details = re.search(rb'INSTALL_[A-Z_]+', error.stderr) if error.stderr else None
        reason = details[0].decode() if details else f'退出码 {error.returncode}'
        sys.exit(f'失败，{Path(error.cmd[0]).name} {reason}')
    except subprocess.TimeoutExpired as error:
        sys.exit(f'失败，{Path(error.cmd[0]).name} 超时')
    except (OSError, RuntimeError) as error:
        sys.exit(f'失败，{error}')
