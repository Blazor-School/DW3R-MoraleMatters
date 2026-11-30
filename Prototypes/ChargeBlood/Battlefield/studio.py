"""Identical camera, light and game pulse transforms for the four isolated releases."""
import importlib.util
import math
from pathlib import Path
from types import SimpleNamespace

parent=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('studio',parent/'Fluid/render.py')
studio=importlib.util.module_from_spec(spec)
spec.loader.exec_module(studio)
root=Path('build/ChargeBloodBattlefield')
full=Path('build/ChargeBloodParticle/Strike/frames')
half=root/'Half/frames'
read=studio.read_frame
for label,extra in [('1x',[]),('1.5x',[(half,-23,.017,-9)]),('2x',[(full,-23,.017,-9)]),
                    ('3x',[(full,-23,.017,-9),(full,28,.034,9)])]:
    def combined(path):
        age=(int(path.stem)-1)*.005
        points,faces=read(path)
        for folder,degrees,delay,offset in extra:
            sample=round((age-delay)*60)/60
            frame=math.floor(sample*200+.5)+1
            pts,tri=read(folder/f'{frame:04}.flm')
            c,s=math.cos(math.radians(degrees)),math.sin(math.radians(degrees))
            base=len(points)
            points.extend((c*x-s*y-s*offset/90,s*x+c*y+c*offset/90,z) for x,y,z in pts)
            faces.extend((a+base,b+base,c+base) for a,b,c in tri)
        return points,faces
    studio.read_frame=combined
    studio.render(SimpleNamespace(frames=full,output=root/'Studio'/label,ages=[100,150,200],materials=['opaque','transmission'],scale=.90,wide=True,side=True))
