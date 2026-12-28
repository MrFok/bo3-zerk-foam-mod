"""Launch BO3 through Steam in a small window, capture only its window, close it, restore settings.
Reads nothing from and injects nothing into the game process."""
import argparse, ctypes as C, ctypes.wintypes as W, hashlib, json, re, shutil, subprocess, sys, time
from pathlib import Path
sys.coinit_flags = 0  # record.py needs the multithreaded COM apartment
u, g = C.windll.user32, C.windll.gdi32
u.SetProcessDpiAwarenessContext(C.c_void_p(-4))
for f, r, a in ((u.GetDC, W.HDC, [W.HWND]), (u.PrintWindow, W.BOOL, [W.HWND, W.HDC, W.UINT]), (u.ReleaseDC, C.c_int, [W.HWND, W.HDC]),
                (g.CreateCompatibleDC, W.HDC, [W.HDC]), (g.CreateCompatibleBitmap, W.HBITMAP, [W.HDC, C.c_int, C.c_int]),
                (g.SelectObject, W.HGDIOBJ, [W.HDC, W.HGDIOBJ]), (g.DeleteObject, W.BOOL, [W.HGDIOBJ]), (g.DeleteDC, W.BOOL, [W.HDC]),
                (g.GetDIBits, C.c_int, [W.HDC, W.HBITMAP, W.UINT, W.UINT, C.c_void_p, C.c_void_p, W.UINT]),
                (u.PostMessageW, W.BOOL, [W.HWND, W.UINT, W.WPARAM, W.LPARAM])):
    f.restype, f.argtypes = r, a
EXE = 'BlackOps3.exe'

def pids():
    try:
        import psutil
        return [p.pid for p in psutil.process_iter(['name']) if (p.info['name'] or '').lower() == EXE.lower()]
    except ImportError: pass
    out = subprocess.run(['tasklist', '/FI', f'IMAGENAME eq {EXE}', '/FO', 'CSV', '/NH'], capture_output=True, text=True).stdout
    return [int(m) for m in re.findall(r'"BlackOps3\.exe","(\d+)"', out, re.I)]

def windows():
    want, found = set(pids()), []
    @C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def cb(h, _):
        p = W.DWORD(); u.GetWindowThreadProcessId(h, C.byref(p))
        if p.value in want and u.IsWindowVisible(h):
            t = C.create_unicode_buffer(256); u.GetWindowTextW(h, t, 256); r = W.RECT(); u.GetWindowRect(h, C.byref(r))
            found.append((h, t.value, (r.left, r.top, r.right-r.left, r.bottom-r.top)))
        return True
    u.EnumWindows(cb, 0)
    return sorted(found, key=lambda w: -w[2][2]*w[2][3])

def shot(path):
    from PIL import Image
    ws = windows()
    if not ws: return 'no window'
    h, title, (x, y, w, ht) = ws[0]
    dc = u.GetDC(None); mem = g.CreateCompatibleDC(dc); bmp = g.CreateCompatibleBitmap(dc, w, ht); g.SelectObject(mem, bmp)
    ok = u.PrintWindow(h, mem, 2)
    head = (C.c_uint32*10)(40, w, (-ht) & 0xffffffff, 1 | (32 << 16)); buf = C.create_string_buffer(w*ht*4)
    g.GetDIBits(mem, bmp, 0, ht, buf, head, 0); g.DeleteObject(bmp); g.DeleteDC(mem); u.ReleaseDC(None, dc)
    im = Image.frombuffer('RGB', (w, ht), buf, 'raw', 'BGRX', 0, 1); im.save(path)
    lo_hi = im.convert('L').getextrema()
    return f'{title!r} {w}x{ht}@{x},{y} ok={ok} brightness={lo_hi} -> {path}'

def errors(text, ours=('_clientids.gsc', '_zm_ffotd.csc')):
    """Script errors with one of our files in the call stack, and the files behind the rest: custom maps bring their own errors."""
    mine, other = [], {}
    for block in text.split('* script error *')[1:]:
        block = block.split('*'*36)[0][:1500]
        files = re.findall(r"file '([^']+)'", block)
        if any(f.endswith(ours) for f in files): mine.append(block)
        else: other[files[0] if files else 'unknown'] = other.get(files[0] if files else 'unknown', 0)+1
    return mine, other

def key(vk, hold=.08):
    ws = windows()
    if not ws: return
    h, sc = ws[0][0], u.MapVirtualKeyW(vk, 0)
    u.PostMessageW(h, 0x100, vk, 1 | sc << 16); time.sleep(hold); u.PostMessageW(h, 0x101, vk, 1 | sc << 16 | 0xC0000000)

def mute(on, level=None):
    # Windows remembers this per program, so stop always unmutes before closing. Returns the volume before the change.
    try: from pycaw.pycaw import AudioUtilities
    except ImportError: sys.exit('Sound control needs pycaw: add --with pycaw')
    found = [d for d in AudioUtilities.GetAllSessions() if d.Process and d.Process.name().lower() == EXE.lower()]
    before = [d.SimpleAudioVolume.GetMasterVolume() for d in found]
    for d in found:
        if level is not None: d.SimpleAudioVolume.SetMasterVolume(level, None)
        d.SimpleAudioVolume.SetMute(int(on), None)
    return before

def trigger(down):
    ws = windows()
    if ws: u.PostMessageW(ws[0][0], 0x201 if down else 0x202, int(down), 400 << 16 | 640)

def click():
    ws = windows()
    if ws:
        u.PostMessageW(ws[0][0], 0x201, 1, 400 << 16 | 640); time.sleep(.15); u.PostMessageW(ws[0][0], 0x202, 0, 400 << 16 | 640)

def main():
    p = argparse.ArgumentParser(); p.add_argument('action', choices=['start', 'shot', 'stop', 'status', 'key', 'run'])
    p.add_argument('--game', type=Path, required=True); p.add_argument('--work', type=Path, required=True)
    p.add_argument('--steam', default=r'C:\Program Files (x86)\Steam\steam.exe'); p.add_argument('--mod', default='')
    p.add_argument('--developer', type=int, default=2, help='2 ends the match at any script error, also one in the map itself')
    p.add_argument('--map', default='zm_zod'); p.add_argument('--pos', default='-1600,120'); p.add_argument('--size', default='1280x720')
    p.add_argument('--fps', type=int, default=0, help='frame cap for this run only; 30 with --record, or the game starves the recorder'); p.add_argument('--every', type=float, default=5); p.add_argument('--count', type=int, default=1); p.add_argument('--extra', default=''); p.add_argument('--seconds', type=int, default=150); p.add_argument('--record', type=Path, help='film the game window and its sound to this mp4; the game stays too quiet to hear'); p.add_argument('--from', dest='begin', default='TEST ready', help='with --record: start filming once the game log shows this text'); p.add_argument('--until', default='', help='stop early once the game log shows this text'); p.add_argument('--sound', action='store_true', help='do not mute the game'); p.add_argument('--click', action='store_true', help='left click before each capture; skips the intro movie'); p.add_argument('--vk', type=lambda v: int(v, 0), default=0x0D)
    a = p.parse_args(); ini = a.game/'players/config.ini'; back = a.work/'players-backup'; volume = a.work/'volume.txt'
    if a.action == 'run':
        # start, capture until the time is up or the first script error, then always close and restore
        base = [sys.executable, '-B', __file__]; common = ['--game', str(a.game), '--work', str(a.work)]
        a.work.mkdir(parents=True, exist_ok=True); began = time.time()
        subprocess.run([*base, 'start', *common, '--steam', a.steam, '--mod', a.mod, '--map', a.map, f'--pos={a.pos}', '--developer', str(a.developer), '--size', a.size, '--fps', str(a.fps or 30*bool(a.record)), f'--extra={a.extra}', *['--sound']*a.sound], check=True)
        log, seen, film = a.game/'console_mp.log', False, None
        text = lambda: log.read_text(encoding='latin-1') if log.exists() and log.stat().st_mtime >= began else ''
        try:
            while time.time()-began < a.seconds:
                time.sleep(.1 if film else a.every)
                if pids(): seen = True
                elif seen: print('GAME CLOSED OR CRASHED' if 'Common Initialization Complete' in text() else 'CRASHED WHILE STARTING'); break
                if film:  # the test script says when to hold the trigger down
                    script = text(); trigger(script.rfind('TEST fire') > script.rfind('TEST hold'))
                elif a.record and a.begin in text() and windows():
                    import record
                    old = mute(False, record.QUIET)
                    if not old: continue
                    volume.write_text(str(old[0])); a.record.parent.mkdir(parents=True, exist_ok=True)
                    film = record.Film(windows()[0][0], pids()[0], a.record); print('filming', a.record, flush=True)
                elif not a.sound: mute(True)
                if windows() and not film:
                    if a.click and 'Common Initialization Complete' in text(): click()  # the start itself needs no clicks
                    print(round(time.time()-began), shot(a.work/f'shot-{time.strftime("%H%M%S")}-{int(time.time()*10)%10}.png').split('->')[-1], flush=True)
                bad = errors(text())[0]
                if bad: print('FIRST SCRIPT ERROR\n'+bad[0]); break
                if a.until and a.until in text(): print('DONE', a.until); break
        finally:
            if film:
                try: film.stop(gain=1/record.QUIET)
                except Exception as e: print('FILM FAILED', repr(e)); film = None
            if log.exists() and log.stat().st_mtime >= began: shutil.copy2(log, a.work/'console_mp.log'); print('script errors outside our files:', errors(text())[1] or 'none')
            subprocess.run([*base, 'stop', *common])
            if film: print('film', film.save())
    elif a.action == 'start':
        if pids(): sys.exit('Game already running, leaving it alone.')
        if not a.sound: mute(True)  # fails early if pycaw is missing
        if back.exists(): sys.exit(f'Unrestored backup at {back}. Run stop first.')
        shutil.copytree(a.game/'players', back)
        x, y = a.pos.split(','); t = ini.read_text(encoding='utf-8')
        for k, v in {'FullScreenMode': '0', 'WindowX': x, 'WindowY': y, 'WindowSize': a.size, **({'MaxFPS': str(a.fps)} if a.fps else {})}.items():
            t, n = re.subn(rf'(?m)^{k} = "[^"]*"', f'{k} = "{v}"', t)
            if n != 1: sys.exit(f'{k} not found in config.ini')
        ini.write_text(t, encoding='utf-8')
        args = (['+set', 'fs_game', a.mod] if a.mod else []) + ['+set', 'developer', str(a.developer), '+set', 'logfile', '2'] + a.extra.split() + ['+devmap', a.map]
        subprocess.Popen([a.steam, '-applaunch', '311210', *args]); print('launched', args)
        end = time.time()+90
        while not a.sound and time.time() < end and not mute(True): time.sleep(.2)
    elif a.action == 'shot':
        a.work.mkdir(parents=True, exist_ok=True)
        for i in range(a.count):
            if i: time.sleep(a.every)
            print(time.strftime('%H:%M:%S'), 'pids', pids(), shot(a.work/f'shot-{time.strftime("%H%M%S")}.png'), flush=True)
    elif a.action == 'key':
        key(a.vk)
        print('sent key', hex(a.vk))
    elif a.action == 'status':
        print(pids(), windows())
    else:
        try:
            if mute(False, float(volume.read_text()) if volume.exists() else None): volume.unlink(missing_ok=True)
            elif volume.exists(): print(f'SOUND NOT RESTORED: the game closed first. Set BlackOps3 back to {volume.read_text()} in the Windows volume mixer.')
        except SystemExit as e: print(e)
        for h, *_ in windows(): u.PostMessageW(h, 0x10, 0, 0)
        end = time.time()+60
        while pids() and time.time() < end: time.sleep(1)
        if pids(): subprocess.run(['taskkill', '/F', '/IM', EXE], capture_output=True); print('had to force close')
        end = time.time()+30
        while pids() and time.time() < end: time.sleep(1)
        if pids(): sys.exit('Still running; settings not restored.')
        marker = a.game/'blackops3.start'  # empty file left by a crash; it makes the next start stop at a Safe Mode question
        if marker.exists() and not marker.stat().st_size: marker.unlink()
        if back.exists():
            for f in back.rglob('*'):
                if f.is_file():
                    d = a.game/'players'/f.relative_to(back)
                    if not d.exists() or d.read_bytes() != f.read_bytes(): shutil.copy2(f, d); print('restored', f.relative_to(back))
            back.rename(a.work/('players-restored-'+time.strftime('%H%M%S')))
        print('closed and restored')
if __name__ == '__main__': main()
