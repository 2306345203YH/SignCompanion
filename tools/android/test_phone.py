"""Offline tests only. Build screen fixtures from the real app clip. Never call adb."""
import unittest
from unittest.mock import patch

import cv2
import numpy as np

from check_phone import Phone, check_events, descriptor, hello_frames, inspect_playback, UNITY, PACKAGE, STEPS


def screen(width, height, frame, top=0, bottom=0):
    # Mirror the uGUI layout with the same insets. No device image is stored.
    pixels = np.full((height, width, 3), 255, dtype=np.uint8)
    safe = height-top-bottom
    scale = min(width/390, safe/635)
    w, h = min(480, width/scale), min(850, safe/scale)
    half = (w-44)/2
    third = (w-52)/3

    def point(x, y):
        return round(width/2+(x-w/2)*scale), round(top+safe/2+(y-h/2)*scale)

    def blue(x, y, width, height):
        p, q = point(x,y), point(x+width,y+height)
        cv2.rectangle(pixels,p,q,(205,85,18),-1)
        cv2.rectangle(pixels,point(x+width*.35,y+15),point(x+width*.65,y+25),(255,255,255),-1)

    blue(18,60,half,46)
    blue(w-102,116,84,49)
    blue(26+third,h-80,third,47)
    side = min(h-394,w-36)
    x, y = point((w-side)/2,263+(h-394-side)/2)
    n = round(side*scale)
    pixels[y:y+n,x:x+n] = cv2.resize(frame,(n,n))
    return pixels, (point(18+half/2,83), point(26+half*1.5,83), point(18+half/2,h-81))


class PhoneTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reference = hello_frames()
        video = cv2.VideoCapture(str(UNITY / 'Assets/CSL/Left/9001.mp4'))
        cls.raw = [video.read()[1] for i in range(len(cls.reference))]
        # Reproduce the side view's bottom-left UV rectangle in source pixels.
        cls.frames = [image[256-56-192:256-56,11:11+192] for image in cls.raw]
        video.release()

    def test_display_and_actual_video_frames(self):
        for width, height, top, bottom in [(720,1280,36,38),(1080,2400,78,0),(800,1200,0,63),(540,1290,0,0)]:
            for i, frame in enumerate(self.frames):
                with self.subTest(width=width, frame=i):
                    image, expected = screen(width,height,frame,top,bottom)
                    index, buttons = inspect_playback(image,self.reference)
                    self.assertLessEqual(np.abs(np.subtract(buttons,expected)).max(),2)
                    self.assertEqual(index,i)

    def test_full_view_retains_greeting_frame(self):
        full = np.array([descriptor(frame) for frame in self.raw])
        for width, height, top, bottom in [(720,1280,36,38),(1080,2400,78,0),(800,1200,0,63),(540,1290,0,0)]:
            for i, frame in enumerate(self.raw):
                with self.subTest(width=width,frame=i):
                    image, expected = screen(width,height,frame,top,bottom)
                    index, buttons = inspect_playback(image,full)
                    self.assertLessEqual(np.abs(np.subtract(buttons,expected)).max(),2)
                    self.assertEqual(index,i)

    def test_blank_or_wrong_screen(self):
        with self.assertRaises(RuntimeError):
            inspect_playback(np.zeros((1200,720,3),np.uint8),self.reference)
        with self.assertRaises(RuntimeError):
            inspect_playback(screen(720,1280,np.zeros_like(self.frames[0]))[0],self.reference)
        with self.assertRaises(RuntimeError):
            inspect_playback(screen(720,1280,cv2.flip(self.frames[3],0))[0],self.reference)

    def test_wrong_hello_framing(self):
        for i in (3,9):
            image = self.raw[i]
            for name, frame in [('uncropped',image), ('front offset',image[8:200,32:224]),
                                ('wrong origin',image[56:248,11:203]), ('mirrored',cv2.flip(self.frames[i],1))]:
                with self.subTest(frame=i, error=name), self.assertRaisesRegex(RuntimeError,'示范不一致'):
                    inspect_playback(screen(720,1280,frame)[0],self.reference)

    def test_order_and_crash(self):
        log = '\r\n'.join('SYFANYI '+step for step in STEPS)
        self.assertTrue(check_events(log,6))
        self.assertFalse(check_events('SYFANYI VIDEO_READY',6))
        with self.assertRaises(RuntimeError):
            check_events(log.replace('CAMERA_READY','CAMERA_CLOSED'),6)
        for failure in ['FATAL EXCEPTION', 'Fatal signal 11', 'AndroidJavaException: private']:
            with self.assertRaisesRegex(RuntimeError, '应用异常') as result:
                check_events(log+'\n'+failure,6)
            self.assertNotIn('private',str(result.exception))

    def test_incomplete_capture(self):
        for counts, message in [('7 7', '只处理了 7 帧'), ('25 7', '双肩仅在 7/25 帧')]:
            with self.assertRaisesRegex(RuntimeError, message):
                check_events('SYFANYI CAPTURE_INSUFFICIENT ' + counts, 4)

    @patch('check_phone.run')
    def test_wrong_serial_no_action(self, run):
        run.return_value = b'other'
        with self.assertRaises(RuntimeError):
            Phone('EXAMPLE')
        self.assertEqual(run.call_count,1)
        self.assertEqual(run.call_args.args[1:],('-s','EXAMPLE','get-serialno'))

    @patch('check_phone.run')
    def test_focus_blocks_unrelated_tap(self,run):
        run.side_effect = [b'EXAMPLE',b'mCurrentFocus=Window{1 u0 com.other/.App}']
        with self.assertRaisesRegex(RuntimeError,'前台'):
            Phone('EXAMPLE').tap((12,34))
        self.assertEqual(run.call_count,2)

    @patch('check_phone.run')
    def test_device_scope_and_playback_only_screens(self, run):
        responses = []
        events = iter((1,2,3,4,5,6,6))
        screens = iter((10,3,10,5,9))
        package = PACKAGE.encode()
        foreground = b'mCurrentFocus=Window{a u0 '+package+b'/com.unity3d.player.UnityPlayerGameActivity}'
        def mock_device(*command,**kwargs):
            self.assertEqual(command[1:3],('-s','EXAMPLE'))
            args=tuple(map(str,command[3:]))
            responses.append(args[0])
            if args[:2]==('shell','input'):
                return b''
            if args[:2]==('shell','getprop'):
                return b'28' if args[2].endswith('sdk') else b'arm64-v8a'
            if args[0]=='logcat':
                self.assertIn('--pid=42',args)
                self.assertNotIn('-c',args)
                return '\n'.join('SYFANYI '+step for step in STEPS[:next(events)]).encode()
            if args[0]=='exec-out':
                taps = sum(1 for c in run.call_args_list if c.args[3:5]==('shell','input'))
                self.assertIn(taps,(0,3))
                image, _ = screen(540,960,self.frames[next(screens)])
                return cv2.imencode('.png',image)[1].tobytes()
            return {('get-serialno',):b'EXAMPLE', ('install','-r'):b'Success',('shell','date'):b'1783456789',
                    ('shell','am'):b'Status: ok', ('shell','pidof'):b'42', ('shell','dumpsys'):foreground}[args[:2]]
        run.side_effect=mock_device
        with patch('check_phone.time.sleep'), patch('builtins.print'):
            Phone('EXAMPLE').test()
        self.assertEqual(responses.count('exec-out'),5)
        self.assertEqual(responses.count('install'),1)

    @patch('check_phone.run')
    def test_camera_error_stops_only_this_package(self, run):
        run.return_value = b'EXAMPLE'
        phone = Phone('EXAMPLE')
        launch = ['28','arm64-v8a','Success','1783456789','Status: ok','42']
        with patch.object(phone,'command',side_effect=launch+['']) as command, \
             patch.object(phone,'playback',return_value=((1,2),(3,4),(5,6))) as playback, \
             patch.object(phone,'wait',side_effect=[None,RuntimeError('permission timeout')]), \
             patch.object(phone,'tap') as tap, patch('builtins.print'):
            with self.assertRaisesRegex(RuntimeError,'permission timeout'):
                phone.test()
            command.assert_called_with('shell','am','force-stop','--user','current',PACKAGE)
            tap.assert_called_once_with((3,4))
            playback.assert_called_once()


if __name__ == '__main__':
    unittest.main()
