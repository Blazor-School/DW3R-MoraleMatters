"""Assemble the paused game samples, studio controls and the review metrics."""
import argparse
import csv
import importlib.util
import json
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from imageio_ffmpeg import write_frames, count_frames_and_secs

shared = Path(__file__).resolve().parents[1] / 'FlipStudy' / 'assemble.py'
spec = importlib.util.spec_from_file_location('plates', shared)
plates = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plates)
AGES = [40, 70, 105, 147, 193, 260]
NAMES = ['A   Revised procedural', 'B   Particle simulation']


def coverage(shot, out):
    # Estimate the held background from 12 exposures; exclude the HUD and image edges.
    with (out/'Visible red pixels.csv').open('w',newline='') as file:
        writer=csv.writer(file)
        writer.writerow(['camera','age_ms','A_pixels','B_pixels'])
        for view,start in [('gameplay',0),('close',12)]:
            frames=np.stack([np.asarray(shot(start+i),dtype=np.float32)[235:755,350:1770] for i in range(12)])
            bg=np.median(frames,axis=0)
            background_red=bg[:,:,0]-.5*(bg[:,:,1]+bg[:,:,2])
            counts=[]
            for frame in frames:
                r,g,b=frame.transpose(2,0,1)
                redness=r-.5*(g+b)
                mask=(redness>25)&(redness-background_red>18)&(np.max(np.abs(frame-bg),axis=2)>25)
                counts.append(np.count_nonzero(mask))
            writer.writerows((view,ms,*counts[i*2:i*2+2]) for i,ms in enumerate(AGES))


def movie(path, shot, fps):
    size = (1920, 614)
    encoder = write_frames(str(path),size,fps=fps,codec='libx264',pix_fmt_in='rgb24',pix_fmt_out='yuv420p',
                           macro_block_size=2,output_params=['-crf','15','-movflags','+faststart'])
    encoder.send(None)
    frames = []
    try:
        for k in range(25):
            frame = Image.new('RGB', size, plates.BACK)
            draw = ImageDraw.Draw(frame)
            for col, label in enumerate(NAMES):
                x = col * 960
                draw.text((x+10,4),label,plates.INK,plates.LABEL)
                frame.paste(shot(33+2*k+col).resize((960,540),Image.Resampling.LANCZOS),(x,36))
            speed = '1×' if fps==60 else '0.25×'
            draw.text((10,581),f'{k*1000/60:05.1f} ms     {speed}     Stepped DW3R captures',plates.INK,plates.LABEL)
            frames.append(frame.tobytes())
        for _ in range(3):
            for frame in frames:
                encoder.send(frame)
            for _ in range(round(fps*.35)):
                encoder.send(frames[-1])
    finally:
        encoder.close()
    print(path.name, count_frames_and_secs(str(path)))


def reference_comparison(path, reference, shot):
    width, height = 745, 280
    sheet = Image.new('RGB',(2*width+30,1100),plates.BACK)
    draw = ImageDraw.Draw(sheet)
    draw.text((10,8),'Cinematic reference  ·  supplied still, cropped',plates.INK,plates.TITLE)
    target = plates.read(reference).crop((0,210,2048,765)).resize((1500,407),Image.Resampling.LANCZOS)
    sheet.paste(target,(10,52))
    crop = (380,300,380+width,300+height)
    for row,(age,first) in enumerate([(105,16),(147,18)]):
        y = 466 + row*316
        for column, label in enumerate(NAMES):
            x = 10 + column*(width+10)
            draw.text((x,y),f'{label}  ·  DW3R at {age} ms',plates.INK,plates.LABEL)
            sheet.paste(shot(first+column).crop(crop),(x,y+30))
    sheet.save(path)


def main(root, reference=None):
    out = root/'Review'
    out.mkdir(exist_ok=True)
    folder = root/'Live/User/Saved/Screenshots/Windows'
    log = (root/'Live/DW3CE_RE/Binaries/Win64/ue4ss/UE4SS.log').read_text(errors='replace')
    records = re.findall(r'\[ChargeParticleStudy\] (normal|close|side) (procedural|particles|transmission|alpha blend) ([\d.]+)s,',log)
    files = sorted(folder.glob('ScreenShot*.png'))
    if len(files)!=83 or len(records)!=83 or 'matched capture complete' not in log:
        raise ValueError(f'Incomplete capture: {len(files)} images, {len(records)} logged poses')

    def shot(index):
        return plates.read(files[index])

    if reference:
        reference_comparison(out/'Cinematic reference.png',reference,shot)
    coverage(shot,out)
    for title, start, view, ages in [('Gameplay distance',0,'normal',AGES),('Close-up',12,'close',AGES),('Secondary angle',24,'side',[105,147,193])]:
        rows = []
        for i,ms in enumerate(ages):
            ix = start+2*i
            assert records[ix:ix+2] == [(view,tag,f'{ms/1000:.3f}') for tag in ('procedural','particles')]
            rows.append((ms,[shot(ix),shot(ix+1)]))
        plates.plate(out/(title+'.png'),'DW3R  ·  '+title,NAMES,rows,(768,432))
    # This fixed crop is identical on both sides and at every age.
    crop = (300,225,1740,795)
    rows = [(ms,[shot(12+2*i+col).crop(crop) for col in (0,1)]) for i,ms in enumerate(AGES)]
    plates.plate(out/'Liquid detail.png','DW3R  ·  Matched detail',NAMES,rows,(830,329))
    focus = (365,285,1170,615)
    plates.plate(out/'At 147 ms.png','DW3R  ·  Breakup at close range',NAMES,
                 [(147,[shot(i).crop(focus) for i in (18,19)])],(805,330))
    plates.plate(out/'Game materials.png','DW3R  ·  Same solved surface and light',
                 ['Stock opaque','Cooked glTF transmission','Cooked glTF alpha blend'],
                 [(105,[shot(i).crop((270,295,1010,590)) for i in (30,31,32)])],(700,280))
    plates.plate(out/'Studio materials.png','External Cycles  ·  Same geometry, exposure and lights',
                 ['Stock-like opaque','Wet opaque control','Wet with transmission and absorption'],
                 [(ms,[plates.read(root/'Studio'/f'{ms:03}-{mat}.png').crop((110,190,1190,565))
                       for mat in ('stock','opaque','transmission')]) for ms in (70,105,147)],(585,204))
    for fps,name in [(60,'Normal speed'),(15,'Quarter speed')]:
        movie(out/(name+'.mp4'),shot,fps)
    metrics = [json.loads(f.read_text()) for f in sorted((root/'Strike/frames').glob('*.json'))]
    assert len(metrics)==83
    with (out/'Breakup.csv').open('w',newline='') as file:
        writer=csv.DictWriter(file,fieldnames=metrics[0].keys())
        writer.writeheader()
        writer.writerows(metrics)
    with (out/'Capture index.csv').open('w',newline='') as file:
        writer=csv.writer(file)
        writer.writerow(['file','view','technique','requested_seconds'])
        writer.writerows((f.name,*record) for f,record in zip(files,records))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('--reference',type=Path)
    args=parser.parse_args()
    main(args.root,args.reference)
