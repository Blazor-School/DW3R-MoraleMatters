"""Render the simulated film interface and absorbed pigment on the same receiver."""
import argparse
import json
import subprocess
import numpy as np
import imageio_ffmpeg
from PIL import Image, ImageDraw
from scipy.ndimage import map_coordinates, gaussian_filter
from impact import PHASE, PULSES, rotate
from render import ROOT, VIEWS, View, archive, unit, font, VOLUME, sample_bed


def air_state(folder,ms,age):
    pts=[];snapshot=folder/f"air-{ms:04}.npz"
    if snapshot.is_file():
        with np.load(snapshot) as s:pts.append(s["p"])
    for delay,angle,off in PULSES:
        local=ms-delay
        if not 0<=local<age:continue
        t=local//5*5
        xyz=archive(t)+(archive(t+5)-archive(t))*((local-t)/5)
        pts.append(rotate(.9*xyz+[0,off,1.2],angle))
    return np.concatenate(pts) if pts else np.empty((0,3),"f4")


def fields(folder,ms,shape):
    with np.load(folder/f"film-{ms:04}.npz") as frame:
        free=np.zeros(shape,"f4");pigment=np.zeros_like(free)
        free.flat[frame["idx"]]=frame["h"]+frame["held"]
        pigment.flat[frame["idx"]]=frame["absorbed"]
    return free,pigment


class FilmView(View):
    def __init__(self,spec,bed,surface,blades,w,h,grid):
        super().__init__(spec,bed,surface,blades,w,h)
        self.clean=self.base.copy()
        ys,xs=np.indices((h,w),dtype="f4")
        world=self.aim+(xs[...,None]-w/2)*self.pitch*self.right-(ys[...,None]-h/2)*self.pitch*self.up+self.floor[...,None]*self.front
        self.dx=float(grid["dx"]);self.xy=((world[...,:2]-grid["origin"])/self.dx).astype("f4")
        self.gridbed=grid["bed"]
        self.surface_visible=world[...,2]-self.at(self.gridbed,self.xy)<max(.003,self.pitch)
        self.grad_y,self.grad_x=np.gradient(self.gridbed,self.dx)
        self.half=unit(unit((-.45,-.65,1))+self.front)

    def at(self,field,xy):
        return map_coordinates(field,[xy[...,1],xy[...,0]],order=1,mode="constant",cval=0)

    def frame(self,air,retained,h,pigment,blood,coating=None):
        xy=self.xy;dx=self.dx
        # Ray/film intersection. The receiver is the lower boundary of the same film.
        layer=self.at(h,xy)
        xy=xy+layer[...,None]*self.front[:2]/max(.01,self.front[2])/dx
        layer=self.at(h,xy)*self.surface_visible
        absorbed=self.at(pigment,xy)*self.surface_visible
        gy,gx=np.gradient(h,dx)
        norm=np.stack((-self.at(gx+self.grad_x,xy),-self.at(gy+self.grad_y,xy),np.ones_like(layer)),axis=-1)
        norm/=np.maximum(.01,np.linalg.norm(norm,axis=-1))[...,None]
        nv=np.maximum(.13,norm@self.front)
        path=layer/nv
        base=self.clean*np.exp(-absorbed[...,None]*np.array([470,4200,2800],"f4"))
        coverage=-np.expm1(-layer*18000)
        if blood:
            T=np.exp(-path[...,None]*np.array([580,6200,4400],"f4"))
            material=np.array([.285,.016,.030],"f4")
        else:
            T=np.exp(-path[...,None]*np.array([110,45,38],"f4"))
            material=np.array([.22,.42,.47],"f4")
        reflect=.025+.32*(1-nv)**5
        normal_light=np.maximum(0,norm@self.half)
        gloss=(reflect*(.36+.5*normal_light**4)+.15*normal_light**55)*coverage
        self.base=(base*T+material*(1-T))*(1-.12*coverage[...,None])+gloss[...,None]
        if coating is not None:
            blades=self.blade_id>=0
            thickness=coating[self.blade_id[blades],self.blade_level[blades]]
            through=np.exp(-thickness[:,None]*np.array([850,6500,3900],"f4"))
            self.base[blades]=self.clean[blades]*through+np.array([.36,.022,.036],"f4")*(1-through)
        if len(air):
            # Contact shadows are projected from actual airborne marker heights.
            from render import sample_bed
            q=air.copy();z=self.at(self.gridbed,(q[:,:2]-self.grid_origin)/dx)
            dz=np.maximum(0,q[:,2]-z);q[:,0]+=.44*dz;q[:,1]+=.26*dz;q[:,2]=z
            u,v,_=self.project(q);iu=u.astype(int);iv=v.astype(int)
            good=(iu>=0)&(iu<self.w)&(iv>=0)&(iv<self.h)
            shadow=np.bincount(iv[good]*self.w+iu[good],minlength=self.w*self.h).reshape(self.h,self.w).astype("f4")
            self.base*=1-.19*(1-np.exp(-gaussian_filter(shadow,2.5)*.28))[...,None]
        p=np.concatenate((air,retained)) if len(retained) else air
        return self.render(p,np.zeros(len(p),"u1"),blood)


def run(folder,stills=None):
    meta=json.loads((folder/"result.json").read_text());surface=meta["surface"];fluid=meta["fluid"]
    out=ROOT/"Review"/"Continuous"/folder.name;out.mkdir(parents=True,exist_ok=True)
    grid=np.load(folder/"grid.npz");bed=np.load(folder/"terrain.npy");blades=np.load(folder/"blades.npy")
    contacts=np.load(folder/"contacts.npz");keep=contacts["k"]==3
    held_time=contacts["ms"][keep];held_pos=contacts["p"][keep]
    coating=None
    if surface=="grass":
        count=np.zeros((blades.size,12),"f4");coating=count.copy()
        ix=np.floor((held_pos[:,0]+4)/.05).astype(int);iy=np.floor((held_pos[:,1]+14)/.05).astype(int)
        blade_ids=iy*blades.shape[1]+ix
        level=np.clip(((held_pos[:,2]-sample_bed(bed,*held_pos[:,:2].T))/blades[iy,ix]*12).astype(int),0,11)
        last_held=0
    specs=list(VIEWS)
    if surface=="uneven":
        specs[0]=("Side",(2.8,0,.45),(0,-1,.45),8.)
    views=[FilmView(s,bed,surface,blades,640,332,grid) for s in specs]
    for view in views:view.grid_origin=grid["origin"]
    times=stills or meta.get("frames",list(range(0,int(meta["last_ms"])+1,25)))
    if not stills:
        sink=subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(),"-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s","1280x748","-r","40","-i","-","-an","-c:v","libx264","-crf","15","-pix_fmt","yuv420p",str(out/"normal.mp4")],stdin=subprocess.PIPE)
    title=font(23);caption=font(17)
    for tick,ms in enumerate(times):
        h,pig=fields(folder,ms,grid["bed"].shape)
        air=air_state(folder,ms,meta["handoff_ms"]) if ms<meta["last_deposition_ms"] else np.empty((0,3),"f4")
        retained=held_pos[held_time<=ms]
        if coating is not None:
            # Spread the retained parcel over a 7 mm ribbon below its impact.
            # A normalized finite kernel keeps the full volume on its own blade.
            end=len(retained)
            ids=blade_ids[last_held:end];levels=level[last_held:end]
            for fall,weight in enumerate((.44,.29,.18,.09)):
                np.add.at(count,(ids,np.maximum(0,levels-fall)),weight)
            last_held=end
            coating=count*(VOLUME*12/(.007*np.sqrt(1+.08**2)*blades.ravel()))[:,None]
            retained=retained[:0]
        panel=Image.new("RGB",(1280,748),(24,27,29));draw=ImageDraw.Draw(panel)
        draw.text((14,5),f"Charge Attack   /   {surface.capitalize()}   /   {fluid.capitalize()}",font=title,fill="#f2eee4")
        draw.text((993,10),f"External simulation     {ms/1000:0.3f} s",font=caption,fill="#e0ded7")
        for i,view in enumerate(views):
            x=i%2*640;y=42+(i//2)*353
            tile=view.frame(air,retained,h,pig,fluid=="blood",coating)
            panel.paste(tile,(x,y));draw.text((x+12,y+332),view.name,font=caption,fill="#d9ddda")
        if stills or ms in (150,400,525,550,625,700,850,1000,1500,times[-1]):
            panel.save(out/f"{ms:04}.jpg",quality=95)
        if not stills:
            copies=(times[tick+1]-ms)//25 if tick+1<len(times) else 1
            frame=panel.tobytes()
            for _ in range(copies):sink.stdin.write(frame)
    if not stills:
        sink.stdin.close()
        if sink.wait():raise RuntimeError("Normal playback encoding failed")
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-v","error","-y","-i",str(out/"normal.mp4"),"-vf","setpts=4*PTS","-r","40","-c:v","libx264","-crf","16","-pix_fmt","yuv420p",str(out/"quarter.mp4")],check=True)


if __name__=="__main__":
    from pathlib import Path
    ap=argparse.ArgumentParser();ap.add_argument("folder",type=Path);ap.add_argument("--stills",nargs="+",type=int)
    args=ap.parse_args();run(args.folder,args.stills)
