"""Collect labeled native exposures from a grass-test session."""
from pathlib import Path
import re,shutil
from datetime import datetime
from PIL import Image,ImageDraw,ImageFont

base=Path('build/ChargeBloodGrass')
out=base/'Review'
live=base/'Live'
log=live/'DW3CE_RE/Binaries/Win64/ue4ss/UE4SS.log'
font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',22)

def collect():
    shots=sorted((live/'User/Saved/Screenshots/Windows').glob('ScreenShot*.png'),key=lambda f:f.stat().st_mtime)
    for time,name in re.findall(r'^\[([\d :.\-]+)\].*\[Grass\] SHOT ([\w-]+)',log.read_text(errors='replace'),re.M):
        stamp=datetime.fromisoformat(time[:26]).timestamp()
        matches=[f for f in shots if -.12 < f.stat().st_mtime-stamp < 1.]
        if matches:
            file=min(matches,key=lambda f:abs(f.stat().st_mtime-stamp))
            shutil.copy2(file,out/(name+'.png'))

def plate(name,rows,columns,width):
    height=width*9//16
    canvas=Image.new('RGB',(len(columns)*width,len(rows)*(height+35)+35),'#171a1c')
    draw=ImageDraw.Draw(canvas)
    for i,title in enumerate(columns):draw.text((10+i*width,2),title,font=font,fill='white')
    for i,(caption,files) in enumerate(rows):
        y=35+i*(height+35)
        draw.text((10,y+2),caption,font=font,fill='white')
        for j,f in enumerate(files):
            with Image.open(out/(f+'.png')) as im:canvas.paste(im.convert('RGB').resize((width,height),Image.Resampling.LANCZOS),(width*j,y+35))
    canvas.save(out/(name+'.png'))

if __name__=='__main__':
    collect()
    for view in ['close','wide']:
        pairs=[('Existing techniques',['clean','mesh','decal']),('Large footprint, original receiver settings',['large','deep','bareLarge']),('Same footprint, grass receives decals',['receive','blades','bright'])]
        plate(view+' receiver controls',[(caption,[view+'_'+n for n in names]) for caption,names in pairs],['Control 1','Control 2','Control 3'],560)
    plate('Occlusion',[('Vegetation visible',['close_clean','close_mesh','close_decal']),('Same vegetation hidden',['close_bare','close_bareMesh','close_bareDecal'])],['Clean','Ground mesh','Deferred decal'],600)
