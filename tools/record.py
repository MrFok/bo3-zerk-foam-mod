"""Film one program's window and only that program's sound (Windows 10 2004 or newer, ffmpeg 8 or newer).

Other programs are never recorded, neither their windows nor their sound. Needs comtypes and NumPy.
"""
import sys
sys.coinit_flags = 0  # the sound tap needs the multithreaded COM apartment
import ctypes as C, ctypes.wintypes as W, re, subprocess, threading, time
from pathlib import Path

import comtypes
import numpy as np
from comtypes import COMMETHOD, GUID, HRESULT, IUnknown

RATE = 48000
QUIET = 0.001  # session volume while recording: too soft to hear, turned back up in the file


class Format(C.Structure):
    _pack_ = 1
    _fields_ = [('tag', W.WORD), ('channels', W.WORD), ('rate', W.DWORD), ('bytes', W.DWORD),
                ('align', W.WORD), ('bits', W.WORD), ('extra', W.WORD)]


class Target(C.Structure):  # AUDIOCLIENT_ACTIVATION_PARAMS: tap this process and its children
    _fields_ = [('kind', C.c_int), ('pid', W.DWORD), ('mode', C.c_int)]


class Blob(C.Structure):  # PROPVARIANT holding a VT_BLOB
    _fields_ = [('vt', W.WORD), ('pad', W.WORD*3), ('size', W.ULONG), ('data', C.c_void_p)]


class IAgileObject(IUnknown):
    _iid_ = GUID('{94EA2B94-E9CC-49E0-C0FF-EE64CA8F5B90}')
    _methods_ = []


class IAsyncOperation(IUnknown):
    _iid_ = GUID('{72A22D78-CDE4-431D-B8CC-843A71199B6D}')
    _methods_ = [COMMETHOD([], HRESULT, 'GetActivateResult', (['in'], C.POINTER(HRESULT)), (['in'], C.POINTER(C.POINTER(IUnknown))))]


class ICompletionHandler(IUnknown):
    _iid_ = GUID('{41D949AB-9862-444A-80F6-C261334DA5EB}')
    _methods_ = [COMMETHOD([], HRESULT, 'ActivateCompleted', (['in'], C.POINTER(IAsyncOperation)))]


class IAudioClient(IUnknown):
    _iid_ = GUID('{1CB9AD4C-DBFA-4C32-B178-C2F568A703B2}')
    _methods_ = [
        COMMETHOD([], HRESULT, 'Initialize', (['in'], C.c_int), (['in'], W.DWORD), (['in'], C.c_longlong),
                  (['in'], C.c_longlong), (['in'], C.POINTER(Format)), (['in'], C.c_void_p)),
        *(COMMETHOD([], HRESULT, name) for name in ('GetBufferSize', 'GetStreamLatency', 'GetCurrentPadding',
                                                    'IsFormatSupported', 'GetMixFormat', 'GetDevicePeriod')),
        COMMETHOD([], HRESULT, 'Start'), COMMETHOD([], HRESULT, 'Stop'), COMMETHOD([], HRESULT, 'Reset'),
        COMMETHOD([], HRESULT, 'SetEventHandle', (['in'], W.HANDLE)),
        COMMETHOD([], HRESULT, 'GetService', (['in'], C.POINTER(GUID)), (['in'], C.POINTER(C.POINTER(IUnknown))))]


class IAudioCaptureClient(IUnknown):
    _iid_ = GUID('{C8ADBD64-E71E-48A0-A4DE-185C395CD317}')
    _methods_ = [
        COMMETHOD([], HRESULT, 'GetBuffer', (['in'], C.POINTER(C.c_void_p)), (['in'], C.POINTER(W.UINT)),
                  (['in'], C.POINTER(W.DWORD)), (['in'], C.c_void_p), (['in'], C.POINTER(C.c_ulonglong))),
        COMMETHOD([], HRESULT, 'ReleaseBuffer', (['in'], W.UINT)),
        COMMETHOD([], HRESULT, 'GetNextPacketSize', (['in'], C.POINTER(W.UINT)))]


class Handler(comtypes.COMObject):
    _com_interfaces_ = [ICompletionHandler, IAgileObject]

    def __init__(self):
        super().__init__()
        self.done = threading.Event()

    def ActivateCompleted(self, operation):
        self.done.set()
        return 0


def now():
    """Seconds on the clock that Windows stamps sound packets with."""
    count, rate = C.c_longlong(), C.c_longlong()
    C.windll.kernel32.QueryPerformanceCounter(C.byref(count)); C.windll.kernel32.QueryPerformanceFrequency(C.byref(rate))
    return count.value/rate.value


class Sound(threading.Thread):
    """Collects one process's sound, each packet with the time it was played."""

    def __init__(self, pid):
        super().__init__(daemon=True)
        self.pid, self.packets, self.error = pid, [], None
        self.ready, self.finish = threading.Event(), threading.Event()

    def run(self):
        comtypes.CoInitializeEx(0)
        try:
            self.tap()
        except Exception as error:  # reported by stop(), so a sound fault never loses the film
            self.error = error
        finally:
            self.ready.set()

    def tap(self):
        target = Target(1, self.pid, 0)
        blob = Blob(vt=65, size=C.sizeof(target), data=C.cast(C.pointer(target), C.c_void_p))
        handler, operation = Handler(), C.POINTER(IAsyncOperation)()
        activate = C.windll.Mmdevapi.ActivateAudioInterfaceAsync
        activate.restype = HRESULT
        activate.argtypes = [W.LPCWSTR, C.POINTER(GUID), C.c_void_p, C.POINTER(ICompletionHandler), C.POINTER(C.POINTER(IAsyncOperation))]
        activate('VAD\\Process_Loopback', C.byref(IAudioClient._iid_), C.byref(blob), handler.QueryInterface(ICompletionHandler), C.byref(operation))
        if not handler.done.wait(10):
            raise TimeoutError('Windows did not open the sound tap')
        result, unknown = HRESULT(), C.POINTER(IUnknown)()
        operation.GetActivateResult(C.byref(result), C.byref(unknown))
        if result.value:
            raise OSError(f'Sound tap refused: {result.value & 0xffffffff:#x}')
        client = unknown.QueryInterface(IAudioClient)
        # 32-bit float, so a nearly silent program can be turned up again without loss
        client.Initialize(0, 0x20000 | 0x40000, 2_000_000, 0, C.byref(Format(3, 2, RATE, RATE*8, 8, 32, 0)), None)
        C.windll.kernel32.CreateEventW.restype = W.HANDLE
        event = C.windll.kernel32.CreateEventW(None, False, False, None)
        client.SetEventHandle(event)
        service = C.POINTER(IUnknown)()
        client.GetService(C.byref(IAudioCaptureClient._iid_), C.byref(service))
        capture = service.QueryInterface(IAudioCaptureClient)
        client.Start()
        self.ready.set()
        data, frames, flags, stamp, size = C.c_void_p(), W.UINT(), W.DWORD(), C.c_ulonglong(), W.UINT()
        while not self.finish.is_set():
            C.windll.kernel32.WaitForSingleObject(W.HANDLE(event), 200)
            capture.GetNextPacketSize(C.byref(size))
            while size.value:
                capture.GetBuffer(C.byref(data), C.byref(frames), C.byref(flags), None, C.byref(stamp))
                if not flags.value & 2:  # 2 marks a packet of plain silence
                    self.packets.append((stamp.value/1e7, np.frombuffer(C.string_at(data, frames.value*8), '<f4').reshape(-1, 2)))
                capture.ReleaseBuffer(frames.value)
                capture.GetNextPacketSize(C.byref(size))
        client.Stop()

    def track(self, start, seconds):
        """The sound from start on, with silence wherever the program played nothing."""
        out = np.zeros((int(seconds*RATE), 2), np.float32)
        place = None
        for stamp, data in self.packets:
            exact = round((stamp-start)*RATE)
            # Follow on from the last packet unless there was a real gap: rounding would click.
            place = exact if place is None or abs(exact-place) > RATE//50 else place
            a, b = max(place, 0), min(place+len(data), len(out))
            if a < b:
                out[a:b] = data[a-place:b-place]
            place += len(data)
        return out


class Film:
    """Records from the constructor until stop(). hwnd is the window, pid the program it belongs to."""

    def __init__(self, hwnd, pid, out, width=1280, height=720):
        self.out, self.raw = Path(out), Path(out).with_suffix('.raw.nut')
        self.sound = Sound(pid)
        self.sound.start(); self.sound.ready.wait(12)
        self.begin, clock = now(), int(time.time()*1e6)
        # Each frame carries the real time since self.begin, so the sound can be laid exactly under it. Frames are kept
        # raw (about 40 MB/s): compressing while the game runs is too slow, and repeating late frames makes it later still.
        source = (f"gfxcapture=hwnd={hwnd}:max_framerate=60:capture_cursor=0,setpts='(RTCTIME-{clock})/(TB*1000000)',"
                  f'hwdownload,format=bgra,scale={width}:{height},format=nv12')
        self.log = open(self.out.with_suffix('.ffmpeg.log'), 'w+', encoding='utf-8', errors='replace')
        self.process = subprocess.Popen(
            ['ffmpeg', '-y', '-hide_banner', '-filter_complex', source, '-fps_mode', 'passthrough', '-c:v', 'rawvideo', self.raw],
            stdin=subprocess.PIPE, stdout=self.log, stderr=self.log, text=True, creationflags=0x8000)  # above normal priority: the game takes every core it can

    def stop(self, gain=1.0):
        """Ends the recording. Call save() next, best after the program has closed."""
        self.gain, self.seconds = gain, now()-self.begin
        if self.process.poll() is None:
            self.process.stdin.write('q'); self.process.stdin.flush()
        self.process.wait(30)
        self.sound.finish.set(); self.sound.join(5); self.log.close()
        if not self.raw.is_file() or not self.raw.stat().st_size:
            raise RuntimeError(f'No film. See {self.log.name}')

    def save(self):
        """Joins picture and sound. The gain undoes QUIET."""
        seconds, gain = self.seconds, self.gain
        frames = int(re.findall(r'frame=\s*(\d+)', Path(self.log.name).read_text(encoding='utf-8', errors='replace'))[-1])
        track = self.sound.track(self.begin, seconds)*gain
        peak = float(abs(track).max()) if len(track) else 0.0
        command = ['ffmpeg', '-y', '-v', 'error', '-copyts', '-i', self.raw, '-f', 'f32le', '-ar', str(RATE), '-ac', '2', '-i', 'pipe:0',
                   '-vf', 'fps=60:start_time=0', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-af', 'alimiter=limit=0.95:level=0', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', '-t', f'{seconds:.3f}', self.out]
        subprocess.run(command, input=track.astype('<f4').tobytes(), check=True)
        self.raw.unlink()
        return dict(seconds=round(seconds, 1), frames_per_second=round(frames/seconds, 1), peak=round(peak, 4), packets=len(self.sound.packets), sound_error=self.sound.error)
