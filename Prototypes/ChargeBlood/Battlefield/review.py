"""Assemble matched studio controls and independent fixed-camera combat runs."""
import csv,re,subprocess
import numpy as np
from pathlib import Path
from datetime import datetime
from PIL import Image,ImageDraw,ImageFont
from imageio_ffmpeg import get_ffmpeg_exe

base=Path('build/ChargeBloodBattlefield')
out=base/'Review'
font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',21)
def plate(name,labels,rows,cell):
    w,h=cell
    image=Image.new('RGB',(12+(w+10)*len(labels),60+len(rows)*(h+36)),'#16191b')
    draw=ImageDraw.Draw(image)
    for j,label in enumerate(labels):
        draw.text((12+j*(w+10),14),label,font=font,fill='white')
    for i,(caption,files) in enumerate(rows):
        y=54+i*(h+36)
        draw.text((12,y),caption,font=font,fill='white')
        for j,f in enumerate(files):
            with Image.open(f) as src:
                image.paste(src.convert('RGB').resize(cell,Image.Resampling.LANCZOS),(12+j*(w+10),y+30))
    image.save(out/name)
quantities=['1x','1.5x','2x','3x']
def studio():
    plate('Quantity - studio.png',quantities,[(f'{t} ms',[base/'Studio'/q/f'{t:03}-opaque.png' for q in quantities]) for t in (100,150,200)],(460,259))
    plate('Material - studio.png',['Opaque','Transmission and absorption'],[(f'{q} at 150 ms',[base/'Studio'/q/f'150-{m}.png' for m in ['opaque','transmission']]) for q in quantities],(500,281))
def instant(line):
    return datetime.fromisoformat(line[1:27])

def capture_offset(folder,lines,start):
    # Match native shots to recorded game motion. Exclude the HUD and messages.
    shifts=[]
    for t in [10,30]:
        shotline=next((l for l in lines if f'[Battlefield] TIME {t}.' in l),None)
        if not shotline: continue
        expected=(instant(shotline)-instant(start)).total_seconds()
        window=expected-1.5
        pixels=subprocess.check_output([get_ffmpeg_exe(),'-loglevel','error','-ss',f'{window:.4f}','-i',str(folder/'Battle.mp4'),'-t','3','-vf','scale=192:108,fps=60','-pix_fmt','rgb24','-f','rawvideo','pipe:1'])
        frames=np.frombuffer(pixels,np.uint8).reshape(-1,108,192,3)[:,24:68,14:150,:].astype(np.int16)
        ref=np.asarray(Image.open(folder/f'{t}.png').convert('RGB').resize((192,108),Image.Resampling.BILINEAR))[24:68,14:150,:]
        scores=np.minimum(np.abs(frames-ref),40).mean(axis=(1,2,3))
        shifts.append(window+scores.argmin()/60-expected)
    return float(np.median(shifts)) if shifts else 0.

def result(name):
    folder=out/name
    lines=(folder/'UE4SS.log').read_text(errors='replace').splitlines()
    start=next(l for l in lines if f'[Battlefield] START {name} ' in l)
    hits=[l for l in lines if '[Battlefield] HIT ' in l]
    visible=[l for l in hits if re.search(r'slot=[12]',l)]
    if visible:
        locations={}
        for line in lines:
            m=re.search(r'CHARGE id=(\d+) range=(\d+) at (-?\d+) (-?\d+) (-?\d+)',line)
            if m: locations[int(m[1])]=[int(x) for x in m.groups()[1:]]
        event=lambda l:int(re.search(r'id=(\d+)',l)[1])
        hit=min(visible,key=lambda l:locations.get(event(l),[1e9])[0])
        offset=(instant(hit)-instant(start)).total_seconds()+capture_offset(folder,lines,start)
        for ms,file in [(110,'Hit.png'),(200,'Hit - 200ms.png')]:
            subprocess.run([get_ffmpeg_exe(),'-y','-loglevel','error','-ss',str(max(.01,offset+ms/1000)),'-i',str(folder/'Battle.mp4'),'-frames:v','1',str(folder/file)],check=True)
        if name in ['A','HalfMore','HalfFixed','B','BFixed','Triple']:
            subprocess.run([get_ffmpeg_exe(),'-y','-loglevel','error','-ss',str(max(0,offset-.55)),'-i',str(folder/'Battle.mp4'),'-t','1.65','-an','-c:v','libx264','-crf','16',str(folder/'Charge.mp4')],check=True)
    stats=next(l for l in reversed(lines) if '[Battlefield] TIME ' in l)
    gone=[int(m.group(1)) for l in lines if (m:=re.search(r'VICTIM_GONE.*?sameHit=(\d+)',l))]
    return [name,len(hits),*re.search(r'displayedMiss=(\d+) stains=(\d+) deposited=(\d+)',stats).groups(),len(gone),sum(n>0 for n in gone)]

def fixed_dose():
    survey=out/'Survey'
    doses=['0x',*quantities]
    files=[survey/f'Dose {dose}.png' for dose in doses]
    if not all(p.exists() for p in files): return
    crops=[]
    counts=[]
    for dose,path in zip(doses,files):
        with Image.open(path) as image:
            crop=image.convert('RGB').crop((540,565,995,860))
            cropped=survey/f'Contact {dose}.png'
            crop.save(cropped)
            crops.append(cropped)
            values=np.asarray(crop,dtype=np.int16)
        if dose=='0x': background=values
        excess=values[:,:,0]-values[:,:,1]
        delta=excess-(background[:,:,0]-background[:,:,1])
        counts.append((dose,int(((excess>8)&(delta>20)).sum())))
    with (out/'Fixed hit coverage.csv').open('w',newline='') as stream:
        writer=csv.writer(stream);writer.writerow(['dose','pixels_in_contact_crop_gaining_red']);writer.writerows(counts)
    plate('Quantity - fixed hit.png',['Off','1×','1.5×','2×','3×'],[('Same paused hit at gameplay distance',files)],(435,245))
    plate('Quantity - fixed hit detail.png',['Off','1×','1.5×','2×','3×'],[('Identical crop of the confirmed hit',crops)],(410,266))

def combat_video(names,src='Charge.mp4',dest='Quantity - real Charges.mp4',titles=('1×','1.5×','2×','3×'),duration=None):
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as tmp:
        labels=Image.new('RGBA',(1920,1144),(0,0,0,0))
        draw=ImageDraw.Draw(labels)
        for i,label in enumerate(titles):
            x,y=(i%2)*960,(i//2)*572
            draw.rectangle((x,y,x+959,y+31),fill='#16191b')
            draw.text((x+12,y),label,font=font,fill='white')
        overlay=Path(tmp)/'labels.png'
        labels.save(overlay)
        args=[get_ffmpeg_exe(),'-y','-loglevel','error']
        for name in names: args+=['-i',str(out/name/src)]
        scales=';'.join(f'[{i}:v]scale=960:540,pad=960:572:0:32[v{i}]' for i in range(4))
        filters=scales+';[v0][v1][v2][v3]xstack=inputs=4:layout=0_0|960_0|0_572|960_572[grid];[grid][4:v]overlay'
        args+=['-i',str(overlay),'-filter_complex',filters]
        if duration is not None: args+=['-t',str(duration)]
        subprocess.run(args+['-an','-c:v','libx264','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',str(out/dest)],check=True)

def ground_detail(folder,files):
    from scipy.ndimage import maximum_filter,uniform_filter
    log=(folder/'UE4SS.log').read_text(errors='replace')
    with Image.open(files[0]) as image: clean=np.asarray(image.convert('RGB'),dtype=np.int16)
    sites=np.zeros(clean.shape[:2],bool)
    for sx,sy in re.findall(r'MARK_SCREEN id=\d+ x=([-\d.]+) y=([-\d.]+)',log):
        x,y=round(float(sx)),round(float(sy))
        if 0<=y<sites.shape[0] and 0<=x<sites.shape[1]: sites[y,x]=True
    nearby=maximum_filter(sites,size=61)
    measures=[]
    for file in files:
        with Image.open(file) as image: rgb=np.asarray(image.convert('RGB'),dtype=np.int16)
        excess=rgb[:,:,0]-rgb[:,:,1]
        change=(excess>8)&(excess-(clean[:,:,0]-clean[:,:,1])>20)
        contact=change&nearby
        measures.append([file.stem,int(change.sum()),int(contact.sum())])
    density=uniform_filter(contact.astype(float),size=(180,320),mode='constant')
    y,x=np.unravel_index(density.argmax(),density.shape)
    x=int(np.clip(x,160,sites.shape[1]-160));y=int(np.clip(y,90,sites.shape[0]-90))
    crops=[]
    for file in files:
        crop=folder/(file.stem+' - detail.png')
        with Image.open(file) as image: image.crop((x-160,y-90,x+160,y+90)).save(crop)
        crops.append(crop)
    plate('Lifetime - ground detail.png',['Hidden','10 seconds','30 seconds','65 seconds'],[('Most visible 320 × 180 ground crop in the 65-second exposure',crops)],(480,270))
    with (out/'Ground coverage.csv').open('w',newline='') as stream:
        writer=csv.writer(stream);writer.writerow(['exposure','red_gain_whole_frame','red_gain_near_projected_clusters']);writer.writerows(measures)

def battlefield():
    fixed_dose()
    b='BFixed' if (out/'BFixed/Battle.mp4').exists() else 'B'
    half='HalfMore'
    if (out/'HalfFixed/Battle.mp4').exists() and re.search(r'\[Battlefield\] HIT .*slot=[12]',(out/'HalfFixed/UE4SS.log').read_text(errors='replace')):
        half='HalfFixed'
    d='DFixed' if (out/'DFixed/Battle.mp4').exists() else 'D'
    treatments=['A',b,'C',d]
    if all((out/n/'60.png').exists() for n in treatments):
        plate('Battlefield - time series.png',['1× airborne','2× airborne','1× with stains','2× with stains'],[(f'{t} s',[out/n/f'{t:02}.png' for n in treatments]) for t in [0,10,30,60]],(518,291))
        if b=='BFixed' and d=='DFixed':
            combat_video(treatments,'Battle.mp4','Battlefield - 60 seconds.mp4',['A · 1× airborne','B · 2× airborne','C · 1× with stains','D · 2× with stains'],60)
    with (out/'Observations.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['condition','native_charges','airborne_excess_hits','active_stains_at_end','total_stains','victims_hidden_or_invalid','with_own_stains_at_removal'])
        for name in dict.fromkeys(['Off','A','HalfMore',half,'B',b,'Triple','C','D',d,'Short','Medium']):
            if (out/name/'Battle.mp4').exists(): w.writerow(result(name))
    names=['A',half,b,'Triple']
    if all((out/n/'Hit.png').exists() for n in names):
        plate('Quantity - combat.png',quantities,[('110 ms after the displayed Charge closest to the camera target',[out/n/'Hit.png' for n in names]),('200 ms, same event in each column',[out/n/'Hit - 200ms.png' for n in names])],(520,292))
        combat_video(names)
    if (out/'DFixed/Frozen - hidden.png').exists():
        plate('Stains - frozen battlefield.png',['Hidden','Shown'],[('Same paused battlefield after 60 seconds',[out/'DFixed'/f'Frozen - {state}.png' for state in ['hidden','shown']])],(900,506))
    lifetimes=[0,10,30,65]
    files=[out/'DFixed'/f'Lifetime {t}s.png' for t in lifetimes]
    if all(f.exists() for f in files):
        plate('Lifetime - same battlefield.png',['Hidden','10 seconds','30 seconds','65 seconds'],[('One battle at 60 seconds; identical landed clusters and view',files)],(518,291))
        ground_detail(out/'DFixed',files)
    surfaces=[s for s in ['outcrop','path','grass'] if (out/'Survey'/f'{s} - after.png').exists()]
    if surfaces:
        states=['before','after']
        labels=['Clean surface','Projected mesh']
        if all((out/'Survey'/f'{s} - decal.png').exists() for s in surfaces):
            states.append('decal');labels.append('Deferred decal')
        plate('Receivers - staged in game.png',labels,[(s.title()+' | translated Charge release',[out/'Survey'/f'{s} - {state}.png' for state in states]) for s in surfaces],(640,360))
if __name__=='__main__':
    studio()
    battlefield()
