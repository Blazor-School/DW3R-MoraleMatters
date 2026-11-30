"""Run a fresh private battle for each treatment and capture its window."""
import argparse, ctypes, re, shutil, subprocess, time
from pathlib import Path
from imageio_ffmpeg import get_ffmpeg_exe

root=Path('build/ChargeBloodBattlefield').resolve()
live=root/'Live'
binary=live/'DW3CE_RE/Binaries/Win64'
scripts=binary/'ue4ss/Mods/GoreProbe/Scripts'
review=root/'Review'
conditions={'A':(1,False,65),'B':(2,False,65),'C':(1,True,65),'D':(2,True,65),
            'HalfMore':(1.5,False,65),'Triple':(3,False,65),'Off':(0,False,65),
            'Short':(2,True,10),'Medium':(2,True,30),'BFixed':(2,False,65),
            'DFixed':(2,True,65),'HalfFixed':(1.5,False,65),'Survey':(1,False,65)}
def window(pid):
    found=[]
    user=ctypes.windll.user32
    @ctypes.WINFUNCTYPE(ctypes.c_bool,ctypes.c_void_p,ctypes.c_void_p)
    def visit(h,_):
        p=ctypes.c_ulong()
        user.GetWindowThreadProcessId(h,ctypes.byref(p))
        if p.value==pid and user.IsWindowVisible(h) and user.GetWindowTextLengthW(h):
            found.append(h)
        return True
    user.EnumWindows(visit,0)
    return found[0] if found else None

def copy_shots(files, out, log_text):
    sampled={int(t) for t in re.findall(r'\[Battlefield\] TIME (\d+)\.',log_text)}
    names=[f'{t:02}.png' for t in (0,10,30,60) if t in sampled]
    if '[Battlefield] PAIRED ' in log_text:
        names+=['Frozen - shown.png','Frozen - hidden.png']
    for label in re.findall(r'\[Battlefield\] SURFACE (\w+) clusters=',log_text):
        names.extend([f'{label} - before.png',f'{label} - after.png'])
        if f'[Battlefield] DECAL {label} ' in log_text: names.append(f'{label} - decal.png')
    if len(files)!=len(names):
        raise RuntimeError(f'{out.name}: expected {len(names)} new native screenshots, found {len(files)}')
    for filename,shot in zip(names,files):
        shutil.copy2(shot,out/filename)

def run(name):
    out=review/name
    out.mkdir(exist_ok=True)
    if (out/'Battle.mp4').exists(): raise FileExistsError(out)
    q,st,life=conditions[name]
    (scripts/'RoundData.lua').write_text(f'return {{name="{name}",quantity={q},stains={str(st).lower()},life={life},half=[[{root.as_posix()}/Half/frames/]],anchor=[[{root.as_posix()}/Camera.txt]]}}')
    userdir=root/('User-'+name)
    if not userdir.exists(): shutil.copytree(live/'User',userdir)
    shotdir=userdir/'Saved/Screenshots/Windows'
    previous={p:p.stat().st_mtime_ns for p in shotdir.glob('ScreenShot*.png')}
    prior_highres={p:p.stat().st_mtime_ns for p in shotdir.glob('HighresScreenshot*.png')}
    exe=binary/'DW3CE_RE-Win64-Shipping.exe'
    proc=subprocess.Popen(f'"{exe}" -UserDir="{userdir}" -windowed -ResX=1920 -ResY=1080 -NoSplash',cwd=live)
    print(name,proc.pid,flush=True)
    cap=None
    log=binary/'ue4ss/UE4SS.log'
    t0=time.monotonic()
    raw=out/'Window.mkv'
    ff=get_ffmpeg_exe()
    stale=log.stat().st_mtime_ns if log.exists() else None
    attempts=0
    try:
        while True:
            if proc.poll() is not None: raise RuntimeError('Sandbox exited')
            s=log.read_text(errors='replace') if log.exists() else ''
            if f'[Battlefield] CAPTURE {name}\n' in s and log.stat().st_mtime_ns!=stale and not cap:
                handle=window(proc.pid)
                if handle:
                    attempts+=1
                    cap=subprocess.Popen([ff,'-y','-loglevel','error','-filter_complex',f'gfxcapture=hwnd={handle}:capture_cursor=0:max_framerate=60,hwdownload,format=bgra,setpts=PTS-STARTPTS,fps=60','-c:v','libx264','-threads','6','-preset','veryfast','-crf','17','-pix_fmt','yuv420p',str(raw)],stdin=subprocess.PIPE)
            if cap and cap.poll() is not None:
                if f'[Battlefield] START {name} ' in s or attempts>=3: raise RuntimeError(f'Recorder exited with {cap.returncode}')
                cap=None
                time.sleep(.75)
            if cap and f'[Battlefield] END {name}\n' in s: break
            if f'[Battlefield] PREPARE {name}\n' in s and '[Battlefield] FAILED' in s: raise RuntimeError(s[s.rfind('[Battlefield] FAILED'):][:500])
            if time.monotonic()-t0>650: raise TimeoutError(name)
            time.sleep(.15)
        time.sleep(.25)
    finally:
        if cap and cap.poll() is None: cap.communicate(b'q\n',timeout=25)
        if proc.poll() is None: proc.terminate();proc.wait(timeout=20)
        if log.exists(): shutil.copy2(log,out/'UE4SS.log')
    from datetime import datetime
    def stamp(label):
        line=next(l for l in s.splitlines() if '[Battlefield] '+label in l)
        return datetime.fromisoformat(line[1:27])
    start=stamp('START '+name)
    tail=(stamp('END '+name)-start).total_seconds()+.25
    duration=(stamp('LIVE_END '+name)-start).total_seconds() if '[Battlefield] LIVE_END ' in s else tail-.25
    shots=sorted((p for p in shotdir.glob('ScreenShot*.png') if previous.get(p)!=p.stat().st_mtime_ns),key=lambda p:p.stat().st_mtime_ns)
    copy_shots(shots,out,s)
    doses=re.findall(r'\[Battlefield\] DOSE_STILL ([\d.]+)',s)
    lifetimes=re.findall(r'\[Battlefield\] LIFETIME_STILL (\d+)',s)
    exposures=[f'Dose {dose}x.png' for dose in doses]+[f'Lifetime {sec}s.png' for sec in lifetimes]
    if exposures:
        frames=sorted((p for p in shotdir.glob('HighresScreenshot*.png') if prior_highres.get(p)!=p.stat().st_mtime_ns),key=lambda p:p.stat().st_mtime_ns)
        if len(frames)!=len(exposures): raise RuntimeError('Missing controlled exposures')
        for filename,frame in zip(exposures,frames): shutil.copy2(frame,out/filename)
    subprocess.run([ff,'-y','-loglevel','error','-sseof',str(-tail),'-i',str(raw),'-t',str(duration),'-c:v','libx264','-preset','veryfast','-crf','17','-movflags','+faststart',str(out/'Battle.mp4')],check=True)
    print('Completed',name,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('names',nargs='+',choices=conditions)
    for name in p.parse_args().names: run(name)
