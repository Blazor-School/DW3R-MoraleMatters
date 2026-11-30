"""Depth-integrated surface flow with donor-cell mass and momentum transport."""
import argparse
import csv
import json
import numpy as np
from scipy.ndimage import laplace, gaussian_filter
from render import sample_bed, VOLUME
from impact import PHASE, profiles


DX=.016


class Film:
    def __init__(self,folder,events,meta):
        self.meta=meta;self.dx=DX
        self.params=profiles[meta["surface"]]
        p=events["p"]
        # Dry guard cells surround the physical receiver. Escaping liquid is an error.
        self.origin=np.floor((np.minimum(p.min(0)[:2],[0,0])-1.5)/DX)*DX
        maximum=np.maximum(p.max(0)[:2],[7,0])+[3,1.5]
        nx,ny=np.ceil((maximum-self.origin)/DX).astype(int)
        self.shape=(ny,nx);self.nx=nx
        y,x=np.indices(self.shape,dtype="f4")
        self.bed=sample_bed(np.load(folder/"terrain.npy"),x*DX+self.origin[0],y*DX+self.origin[1])
        self.h,self.mx,self.my,self.held,self.absorbed=np.zeros((5,nx*ny),"f8")
        self.z=self.bed.ravel()
        self.x=self.origin[0]+DX*np.arange(nx)
        self.y=self.origin[1]+DX*np.arange(ny)
        self.substrate=None
        if meta.get("mapped_receiver"):
            from render import ROOT
            survey=np.genfromtxt(ROOT/"terrain.tsv",delimiter="\t",skip_header=1,usecols=(0,1,4))
            material=np.zeros((101,113),dtype="u1")
            material[np.rint((survey[:,1]+5)*10).astype(int),np.rint((survey[:,0]+1.2)*10).astype(int)]=survey[:,2]
            i=np.clip(np.rint((self.x+1.2)*10).astype(int),0,112);j=np.clip(np.rint((self.y+5)*10).astype(int),0,100)
            self.substrate=material[np.ix_(j,i)].ravel()

    def receive(self,p,v):
        if not len(p):return
        xy=(p[:,:2]-self.origin)/DX
        i,j=np.floor(xy).astype("i4").T
        u,w=(xy-np.floor(xy)).T
        for offset,weight in ((0,(1-u)*(1-w)),(1,u*(1-w)),(self.nx,(1-u)*w),(self.nx+1,u*w)):
            ix=j*self.nx+i+offset
            parcel=weight*VOLUME/DX**2
            for field,val in ((self.h,parcel),(self.mx,parcel*v[:,0]),(self.my,parcel*v[:,1])):
                np.add.at(field,ix,val)

    def step(self,available):
        ix=np.flatnonzero(self.h>1e-12)
        if not len(ix):return available
        h=self.h[ix];u=self.mx[ix]/h;v=self.my[ix]/h
        speed=np.hypot(u,v)
        dt=min(available,.012,.40*DX/max(.01,float(np.max(np.abs(u)+np.abs(v)))))
        h0,perm,rate,s0,friction,pin,adhesion,rough=self.params
        rho=self.meta["rho"];sigma=self.meta["sigma"]
        mu=self.meta["mu_inf"]+(self.meta["mu_zero"]-self.meta["mu_inf"])*(1+(3.313*3*speed/np.maximum(h,1e-7))**2)**(-.3216)
        # Capillary pressure = -sigma * Laplacian(h). Use a cell-scale
        # kernel at the unresolved contact line. All fluxes transport actual mass.
        wet=self.h+self.held
        nx=self.nx
        def head(i):
            curvature=(wet[i+1]+wet[i-1]+wet[i+nx]+wet[i-nx]-4*wet[i])/DX**2
            return self.z[i]+wet[i]-sigma/(rho*9.81)*curvature
        center=head(ix)
        def neighbor(adjacent):
            value=head(adjacent)
            if self.substrate is not None:
                # A dry wall above the local free surface exerts no water column
                # on the wet cell. This is important at the surveyed cliff toe.
                value=np.where((wet[adjacent]<1e-6)&(self.z[adjacent]>center),center,value)
            return value
        sx=(neighbor(ix+1)-neighbor(ix-1))/(2*DX)
        sy=(neighbor(ix+nx)-neighbor(ix-nx))/(2*DX)
        norm=1+sx*sx+sy*sy
        u-=dt*9.81*sx/norm;v-=dt*9.81*sy/norm
        # Semi-implicit bottom stress for a no-slip shallow viscous layer.
        drag=1+dt*3*mu/(rho*np.maximum(h,1e-8)**2)
        speed=np.hypot(u,v)
        # Receding contact line is more strongly pinned in very thin films.
        retardation=friction*.12+pin*sigma/(rho*DX*np.maximum(h,.00005))
        loss=np.maximum(0,1-dt*retardation/np.maximum(speed,1e-10))/drag
        u*=loss;v*=loss
        if self.substrate is not None:
            porous=self.substrate[ix]!=4
            h0=.009;perm=np.where(porous,2e-9,0);rate=.003;s0=.25
            adhesion=np.where(porous,.26,.14)
            # Stop the normal component when the donor lacks the mechanical
            # head to climb a discontinuous dry boundary.
            for vel,shift in ((u,1),(v,nx)):
                target=ix+np.where(vel>=0,shift,-shift)
                blocked=(self.z[target]-self.z[ix])>h+vel**2/(2*9.81)
                vel[blocked]=0
        if h0:
            vacancy=np.maximum(0,1-s0-self.absorbed[ix]/h0)
            flux=np.minimum(rate,perm*rho*9.81/mu)*vacancy
            take=np.minimum(h, np.minimum(h0*vacancy,flux*dt))
            self.absorbed[ix]+=take;h=h-take
        retained=np.minimum(h, np.maximum(0,.00018-self.held[ix]))*(-np.expm1(-adhesion*dt))
        self.held[ix]+=retained;h=h-retained
        self.h[ix]=h;self.mx[ix]=h*u;self.my[ix]=h*v
        # Unsplit upwind exchange. Each donor and receiver use the same flux.
        for shift,component in ((1,u),(nx,v)):
            target=ix+np.where(component>=0,shift,-shift)
            amount=h*np.abs(component)*dt/DX
            for field,val in ((self.h,amount),(self.mx,amount*u),(self.my,amount*v)):
                field[ix]-=val
                np.add.at(field,target,val)
        if self.h.min() < -1e-12:raise ArithmeticError("Negative film depth")
        return dt

    def save(self,path):
        mask=np.flatnonzero((self.h+self.held+self.absorbed)>0)
        np.savez(path,idx=mask.astype("i4"),h=self.h[mask].astype("f4"),
                 held=self.held[mask].astype("f4"),absorbed=self.absorbed[mask].astype("f4"))


def run(folder,mapped=False):
    info=json.loads((folder/"impact.json").read_text());data=np.load(folder/"contacts.npz")
    if mapped:info["mapped_receiver"]=True
    p,v,k,ts=(data[key] for key in ("p","v","k","ms"));total=len(k)*VOLUME
    film=Film(folder,data,info)
    np.savez(folder/"grid.npz",origin=film.origin,dx=DX,bed=film.bed)
    soil=info["surface"] in ("dry","saturated","grass")
    pos=0;blade_count=0;quiet=0;settled=None;history=[]
    age=info["handoff_ms"]
    duration=120000 if info['surface'] in ('slope','uneven') else 8000
    saved=[]
    for ms in range(0,duration+1,25):
        emitted=sum(np.count_nonzero(data["id"]//67721==j) for j,delay in enumerate((0,17,34)) if ms>=delay) if ms<50 else len(k)
        start=0 if ms==0 else (ms-25)/1000
        while start<ms/1000-1e-10:
            due=min(ms/1000,start+.0025 if start*1000<info["last_deposition_ms"] else ms/1000)
            end=int(np.searchsorted(ts,due*1000+1e-7,side="right"))
            land=k[pos:end]==2
            film.receive(p[pos:end][land],v[pos:end][land])
            blade_count+=int((~land).sum());pos=end
            while start<due-1e-10:start+=film.step(due-start)
        cell_vol=DX*DX
        sums=[(emitted-pos)*VOLUME,film.h.sum()*cell_vol,film.held.sum()*cell_vol+blade_count*VOLUME,film.absorbed.sum()*cell_vol]
        error=sum(sums)-emitted*VOLUME
        if abs(error)>1e-8*total:raise ArithmeticError(f"Volume drift at {ms} ms: {error}")
        live=film.h>1e-9;h=film.h[live]
        speed=np.hypot(film.mx[live],film.my[live])/h
        ke=float(.5*info["rho"]*cell_vol*np.dot(h,speed**2)) if len(h) else 0.
        moving=float(h[speed>.02].sum()*cell_vol)
        if pos==len(k) and moving<.002*total and ke<.0005:quiet+=1
        else:quiet=0
        if quiet>=9 and settled is None:settled=ms-200
        history.append([ms,*[s*1000 for s in sums],blade_count*VOLUME*1000,moving*1000,ke,error*1000])
        if ms<=3000 or (ms<=10000 and ms%100==0) or ms%500==0:
            film.save(folder/f"film-{ms:04}.npz");saved.append(ms)
        if settled and ms>=max(settled+500,3000 if soil else 0):break
    if saved[-1]!=ms:
        film.save(folder/f"film-{ms:04}.npz");saved.append(ms)
    with (folder/"ledger.csv").open("w",newline="") as f:
        writer=csv.writer(f);writer.writerow(("ms","air_L","free_L","retained_L","absorbed_L","blade_subset_L","moving_over_2cm_s_L","surface_kinetic_J","error_L"));writer.writerows(history)
    info.update(frames=saved,settled_ms=settled,last_ms=ms,litres=total*1000,volume_max_error_L=max(abs(r[-1]) for r in history),final=history[-1])
    (folder/"result.json").write_text(json.dumps(info,indent=2));print(info,flush=True)


if __name__=="__main__":
    from pathlib import Path
    ap=argparse.ArgumentParser();ap.add_argument("folder",type=Path)
    ap.add_argument("--mapped",action="store_true")
    args=ap.parse_args();run(args.folder,args.mapped)
