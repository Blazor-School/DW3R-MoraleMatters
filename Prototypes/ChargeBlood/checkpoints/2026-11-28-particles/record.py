"""Record the sandbox game window around the native Charge observer event."""
import argparse
import subprocess
import time
from pathlib import Path

from imageio_ffmpeg import get_ffmpeg_exe


def record(root, hwnd):
    log = root/'Combat/DW3CE_RE/Binaries/Win64/ue4ss/UE4SS.log'
    raw = root/'Combat window.mkv'
    if raw.exists():
        raise FileExistsError(raw)
    clip = root/'Review/Charge combat.mp4'
    if clip.exists():
        raise FileExistsError(clip)
    deadline = time.monotonic()+300
    while 'preparing 25 solved poses' not in log.read_text(errors='replace'):
        if time.monotonic()>deadline:
            raise TimeoutError('Combat preparation did not start')
        time.sleep(.2)
    ffmpeg = get_ffmpeg_exe()
    completed = False
    with (root/'window-recorder.log').open('wb') as stderr:
        capture = subprocess.Popen([ffmpeg,'-hide_banner','-loglevel','warning','-filter_complex',
            f'gfxcapture=hwnd={hwnd}:capture_cursor=0:max_framerate=60,hwdownload,format=bgra,setpts=PTS-STARTPTS,fps=60',
            '-c:v','libx264','-preset','veryfast','-crf','16','-pix_fmt','yuv420p',str(raw)],stdin=subprocess.PIPE,stderr=stderr)
        try:
            while capture.poll() is None:
                evidence = log.read_text(errors='replace')
                if 'completed continuous burst' in evidence:
                    completed = True
                    time.sleep(1.4)
                    break
                if '[ChargeParticleCombat] failed' in evidence or '[ChargeParticleCombat] no confirmed' in evidence or time.monotonic()>deadline:
                    raise RuntimeError('No completed burst recorded. See UE4SS.log')
                time.sleep(.1)
        finally:
            if capture.poll() is None:
                capture.communicate(b'q\n',timeout=25)
        if capture.returncode:
            raise RuntimeError(f'Window capture exited {capture.returncode}')
        if not completed:
            raise RuntimeError('Window capture ended before the confirmed burst finished')
    subprocess.run([ffmpeg,'-hide_banner','-loglevel','error','-sseof','-6','-i',str(raw),'-an','-c:v','libx264',
                    '-crf','16','-movflags','+faststart',str(clip)],check=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('hwnd',type=int)
    args=parser.parse_args()
    record(args.root,args.hwnd)
