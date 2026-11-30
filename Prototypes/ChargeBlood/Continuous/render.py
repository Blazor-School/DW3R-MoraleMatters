"""Orthographic screen-space fluid reconstruction from the recorded material points."""
import argparse
from functools import lru_cache
from pathlib import Path
import json
import subprocess
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter, maximum_filter, map_coordinates


ROOT = Path("build/ChargeBloodContinuous")
STRIKE = Path("build/ChargeBloodParticle/Strike/particles")
VOLUME = .00297 ** 3
VIEWS = (
    ("Side", (3.35, 0, .75), (0, -1, .17), 8.4),
    ("Impact detail", (1.61, -.25, .20), (-.32, -1, .40), 2.35),
    ("Overhead", (4.1, 0, 0), (0, -.0001, 1), 13.5),
    ("Gameplay distance", (3.3, 0, .35), (-.65, -1, .66), 12.5),
)


@lru_cache(maxsize=24)
def archive(ms):
    return np.load(STRIKE / f"{ms:03}.npy")


def state(folder, ms):
    points, kinds = [], []
    if ms >= 400:
        with np.load(folder / f"{ms:04}.npz") as frame:
            n = int(frame["n"])
            points.append(frame["p"][:n])
            kinds.append(frame["k"][:n])
        if n == 203163:
            return points[0], kinds[0]
    for delay, degrees, offset in ((0, 0, 0), (17, -23, -.09), (34, 28, .09)):
        age = ms - delay
        if not 0 <= age < 400:
            continue
        lo = age // 5 * 5
        local = .90 * (archive(lo) + (archive(lo+5)-archive(lo)) * ((age-lo)/5))
        c, s = np.cos(np.deg2rad(degrees)), np.sin(np.deg2rad(degrees))
        x, y, z = local.T
        points.append(np.column_stack((c*x-s*(y+offset), s*x+c*(y+offset), z+1.2)))
        kinds.append(np.zeros(len(x), dtype="u1"))
    return np.concatenate(points), np.concatenate(kinds)


def unit(v):
    return np.asarray(v, "f4") / np.linalg.norm(v)


def sample_bed(bed, x, y):
    return map_coordinates(bed, [(y + 14)/.05, (x + 4)/.05], order=1, mode="nearest")


def font(size):
    return ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", size)


class View:
    def __init__(self, spec, terrain, surface, blades, w, h):
        self.name, aim, facing, extent = spec
        self.w, self.h, self.pitch = w, h, extent/w
        self.front = unit(facing)
        self.right = unit(np.cross([0, 0, 1], self.front))
        self.up = np.cross(self.front, self.right)
        self.aim = np.asarray(aim, "f4")
        self.aim[2] += sample_bed(terrain, np.array([aim[0]]), np.array([aim[1]]))[0]
        sy, sx = np.indices((h,w),dtype="f4")
        center = self.aim + (sx[...,None]-w/2)*self.pitch*self.right - (sy[...,None]-h/2)*self.pitch*self.up
        depth = -center[...,2] / self.front[2]
        for _ in range(7):
            ground = center + depth[...,None]*self.front
            depth = (sample_bed(terrain, ground[...,0], ground[...,1])-center[...,2])/self.front[2]
        ground = center + depth[...,None]*self.front
        self.floor = depth.astype("f4")
        x, y = ground[...,0], ground[...,1]
        # Fixed, world-space receiver grain and soft directional light.
        grain = np.random.default_rng(823).random((512,512),dtype="f4")-.5
        noise = sum(a*map_coordinates(grain,[y*b,x*b],order=1,mode="grid-wrap")
                    for a,b in ((.18,1.2),(.105,7),(.068,37),(.05,195)))
        nx = (sample_bed(terrain,x+.02,y)-sample_bed(terrain,x-.02,y))/.04
        ny = (sample_bed(terrain,x,y+.02)-sample_bed(terrain,x,y-.02))/.04
        light = np.clip((1+.42*nx+.25*ny)/np.sqrt(1+nx*nx+ny*ny),.44,1.2)
        ground_tint = (.67,.66,.61) if surface in ("flat","slope","uneven") else (.48,.36,.24)
        self.base = (np.array(ground_tint,"f4")*(.80+.16*light[...,None]+noise[...,None])).astype("f4")
        if surface=="grass":
            self.blade_id=np.full((h,w),-1,"i4")
            self.blade_level=np.zeros((h,w),"i4")
            j,i=np.indices(blades.shape)
            bx=-4+(i.ravel()+.5)*.05
            by=-14+(j.ravel()+.5)*.05
            bz=sample_bed(terrain,bx,by)
            for frac in np.linspace(0,1,18):
                dz=blades.ravel()*frac
                p=np.column_stack((bx+.08*dz,by,bz+dz))
                u,v,d=self.project(p)
                u=np.rint(u).astype(int);v=np.rint(v).astype(int)
                inside=(u>=0)&(v>=0)&(u<w)&(v<h)
                idx=np.flatnonzero(inside)
                np.maximum.at(self.floor,(v[idx],u[idx]),d[idx])
                idx=idx[d[idx]>=self.floor[v[idx],u[idx]]-1e-5]
                self.blade_id[v[idx],u[idx]]=idx
                self.blade_level[v[idx],u[idx]]=np.clip(int(frac*12),0,11)
                self.base[v[idx],u[idx]]=np.array([.24,.34,.14])*(.65+.55*frac)

    def project(self,p):
        r=p-self.aim
        # Explicit scalar projection also handles flat screens without allocating matrices.
        def dot(a):
            return r[:,0]*a[0]+r[:,1]*a[1]+r[:,2]*a[2]
        return self.w/2+dot(self.right)/self.pitch,self.h/2-dot(self.up)/self.pitch,dot(self.front)

    def render(self,p,k,blood):
        w,h=self.w,self.h
        x,y,z=self.project(p)
        u=np.floor(x).astype(int);v=np.floor(y).astype(int)
        ok=(u>=0)&(u<w-1)&(v>=0)&(v<h-1)
        u,v,z,x,y,k=(a[ok] for a in (u,v,z,x,y,k))
        idx=v*w+u
        # Projection conserves parcel volume across the four neighboring pixels.
        def thickness(mask):
            depth=np.zeros(w*h)
            ix=idx[mask];fx=x[mask]-u[mask];fy=y[mask]-v[mask]
            for step,weight in ((0,(1-fx)*(1-fy)),(1,fx*(1-fy)),(w,(1-fx)*fy),(w+1,fx*fy)):
                depth+=np.bincount(ix+step,weights=weight,minlength=w*h)
            radius=max(.55,.0033/self.pitch)
            return gaussian_filter(depth.reshape(h,w).astype("f4"),radius)*VOLUME/self.pitch**2
        in_front=z>=self.floor[v,u]-max(.004,self.pitch*.75/self.front[2])
        free=(k!=3)&in_front
        t=thickness(free)
        pigment=thickness((k==3)&in_front)
        base=self.base * np.exp(-pigment[...,None]*np.array([330,2000,1550],"f4"))
        # Near depth supplies the fluid interface normal. Empty samples receive
        # an extrapolated neighbor depth only for the finite-difference stencil.
        d=np.full(w*h,-1e4,"f4")
        np.maximum.at(d,idx[free],z[free])
        d=d.reshape(h,w);dil=maximum_filter(d,3)
        d=np.where(d>-100,d,dil)
        seen=d>-100
        smooth=gaussian_filter(np.where(seen,d,0),.95)/np.maximum(gaussian_filter(seen.astype("f4"),.95),1e-5)
        gy,gx=np.gradient(smooth,self.pitch)
        normal=self.front-np.clip(gx,-4,4)[...,None]*self.right+np.clip(gy,-4,4)[...,None]*self.up
        normal/=np.maximum(.001,np.linalg.norm(normal,axis=-1))[...,None]
        key=unit((-.45,-.65,1))
        half=unit(key+self.front)
        ndl=np.maximum(0,normal@key);ndh=np.maximum(0,normal@half)
        if blood:
            transmission=np.exp(-t[...,None]*np.array([460,3650,2470],"f4"))
            intrinsic=np.array([.31,.019,.036],"f4")*(.50+.48*ndl[...,None])
            color=base*transmission+intrinsic*(1-transmission)
            sheen=.17*ndh**45+.05*ndh**6
        else:
            transmission=np.exp(-t[...,None]*np.array([48,20,16],"f4"))
            color=base*transmission+np.array([.16,.35,.39],"f4")*(1-transmission)
            coverage=1-np.exp(-t*2300)
            color*=1-.19*coverage[...,None]*(1-ndl[...,None])
            sheen=.29*ndh**42+.08*ndh**6
        color+=sheen[...,None]*(1-np.exp(-t[...,None]*2100))
        return Image.fromarray((np.clip(color,0,1)*255+.5).astype("u1"))


def run(surface,fluid,indices,still):
    folder=ROOT/f"{surface}-{fluid}"; out=ROOT/"Review"/folder.name
    out.mkdir(parents=True,exist_ok=True)
    bed=np.load(folder/"terrain.npy");blades=np.load(folder/"blades.npy")
    views=[View(s,bed,surface,blades,640,332) for s in VIEWS]
    images={}
    if indices is None:
        last=int(json.loads((folder/"result.json").read_text())["last_ms"])
        indices=range(0,last+1,25)
    if not still:
        sink=subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(),"-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s","1280x748","-r","40","-i","-","-an","-c:v","libx264","-crf","16","-pix_fmt","yuv420p",str(out/"normal.mp4")],stdin=subprocess.PIPE)
    title=font(23);caption=font(17)
    for ms in indices:
        p,k=state(folder,ms)
        sheet=Image.new("RGB",(1280,748),(24,27,29));draw=ImageDraw.Draw(sheet)
        draw.text((14,6),f"Charge Attack   /   {surface.capitalize()}   /   {fluid.capitalize()}",font=title,fill="#f2eee4")
        draw.text((1000,11),f"External simulation     {ms/1000:0.3f} s",font=caption,fill="#e0ded7")
        for i,view in enumerate(views):
            x=(i%2)*640;y=42+(i//2)*353
            sheet.paste(view.render(p,k,fluid=="blood"),(x,y))
            draw.text((x+12,y+332),view.name,font=caption,fill="#d9ddda")
        if still or ms in (150,500,550,625,700,800,1000,indices[-1]):
            sheet.save(out/f"{ms:04}.jpg",quality=95)
        if not still:sink.stdin.write(sheet.tobytes())
    if not still:
        sink.stdin.close()
        if sink.wait():raise RuntimeError("Normal speed encode failed")
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-v","error","-y","-i",str(out/"normal.mp4"),"-vf","setpts=4*PTS","-r","40","-c:v","libx264","-crf","16","-pix_fmt","yuv420p",str(out/"quarter.mp4")],check=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("surface");ap.add_argument("fluid");ap.add_argument("--stills",type=int,nargs="+")
    args=ap.parse_args();run(args.surface,args.fluid,args.stills,bool(args.stills))
