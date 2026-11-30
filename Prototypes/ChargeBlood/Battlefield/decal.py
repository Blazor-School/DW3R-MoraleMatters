"""Paint the albedo and opacity inputs for the staged DW3R decal test."""
from pathlib import Path
import numpy as np
from PIL import Image

dest=Path('build/ChargeBloodBattlefield/Materials')
dest.mkdir(parents=True,exist_ok=True)
y,x=np.mgrid[-1:1:384j,-1:1:384j]
rng=np.random.default_rng(734)
def blot(cx,cy,rx,ry,phase):
    dx,dy=(x-cx)/rx,(y-cy)/ry
    a=np.arctan2(dy,dx)
    return np.clip((1+.18*np.sin(3*a+phase)+.10*np.sin(5*a-phase)+.035*np.cos(9*a)-np.hypot(dx,dy))*12,0,1)

mask=blot(0,0,.48,.35,.6)
for angle in rng.uniform(0,2*np.pi,11):
    radius=rng.uniform(.49,.84)
    size=rng.uniform(.025,.10)
    mask=np.maximum(mask,blot(radius*np.cos(angle),radius*.83*np.sin(angle),size*1.35,size,angle))
rgb=np.zeros((*mask.shape,3),dtype=np.uint8)
rgb[:,:,0]=128-42*mask
rgb[:,:,1]=13-9*mask
rgb[:,:,2]=18-11*mask
Image.fromarray(rgb).save(dest/'StainColor.png')
Image.fromarray((255*mask).astype(np.uint8)).convert('RGB').save(dest/'StainMask.png')
