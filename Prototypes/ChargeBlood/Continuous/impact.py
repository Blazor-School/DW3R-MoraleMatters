"""Solve the volumetric phase and record time/position/momentum of each handoff."""
import argparse
import itertools
import json
from pathlib import Path
import numpy as np
from scipy.integrate import quad
import warp as wp
from solver import drive, height, normal, multipliers, project, profiles, spacing, terrain_for
from render import ROOT, STRIKE, sample_bed


PHASE = ROOT/"SurfaceFilm"
PULSES = ((0,0,0),(17,-23,-.09),(34,28,.09))
FLUIDS = {"water":(998.,.001,.001,.072),"blood":(1055.,.0035,.056,.0575)}


def rotate(local,degrees):
    c,s=np.cos(np.deg2rad(degrees)),np.sin(np.deg2rad(degrees))
    x,y,z=local.T
    return np.column_stack((c*x-s*y,s*x+c*y,z)).astype("f4")


def initial(age,degrees,offset):
    cloud=np.load(STRIKE/f"{age:03}.npy")
    if age:
        speed=(cloud-np.load(STRIKE/f"{age-5:03}.npy"))/.005
    else:
        speed=np.load(STRIKE.parent/"release-velocity.npy")
    return rotate(.9*cloud+[0,offset,1.20],degrees),rotate(.9*speed,degrees)


@wp.kernel
def collide(pos:wp.array[wp.vec3], vel:wp.array[wp.vec3], projected:wp.array[wp.vec3],
            trial:wp.array[wp.vec3], trial_v:wp.array[wp.vec3], kind:wp.array[int],
            stamp:wp.array[int], ids:wp.array[int], rebounds:wp.array[int], bed:wp.array2d[float],
            blades:wp.array2d[float], viscosity:wp.array[float], rho:float, sigma:float,
            rough:float, grass:int, tick:int, contact_pos:wp.array[wp.vec3], contact_vel:wp.array[wp.vec3], first_hit:wp.array[int]):
    i=wp.tid()
    if kind[i]>=2:return
    old=pos[i];p=projected[i]
    velocity=trial_v[i]+(p-trial[i])/.0005
    z=height(p[0],p[1],bed)
    if grass==1 and p[2]-z>.004 and p[2]-z<.29:
        ix=wp.clamp(int((p[0]+4.)/.05),0,blades.shape[1]-1)
        iy=wp.clamp(int((p[1]+14.)/.05),0,blades.shape[0]-1)
        bx=-4.+(float(ix)+.5)*.05
        by=-14.+(float(iy)+.5)*.05
        offset=p[0]-bx-.08*(p[2]-z)
        previous=old[0]-bx-.08*(old[2]-z)
        if p[2]-z<blades[iy,ix] and wp.abs(p[1]-by)<.0035 and offset*previous<=0.:
            rand=wp.rand_init(ids[i],tick)
            if wp.randf(rand)<.60:
                kind[i]=3;stamp[i]=tick;contact_pos[i]=p;contact_vel[i]=wp.vec3(0.)
                wp.atomic_min(first_hit,0,tick)
                pos[i]=wp.vec3(-50.-float(i%400)*.02,-50.-float(i/400)*.02,-50.);vel[i]=wp.vec3(0.)
                return
    if p[2]<=z+.001335:
        wp.atomic_min(first_hit,0,tick)
        # Substep segment intersection with a bilinear receiver, including steep banks.
        lo=float(0.);hi=float(1.)
        for j in range(7):
            mid=(lo+hi)*.5
            probe=wp.lerp(old,p,mid)
            if probe[2]>height(probe[0],probe[1],bed)+.001335:lo=mid
            else:hi=mid
        p=wp.lerp(old,p,hi)
        p[2]=height(p[0],p[1],bed)+.001335
        n=normal(p,bed)
        impact=wp.max(0.,-wp.dot(velocity,n))
        tangent=velocity-wp.dot(velocity,n)*n
        we=rho*impact*impact*.00297/sigma
        oh=viscosity[i]/wp.sqrt(rho*sigma*.00297)
        rand=wp.rand_init(341,ids[i])
        if rebounds[i]==0 and we>18. and wp.randf(rand)<.08+.18*rough:
            velocity=.80*tangent+n*(impact*wp.min(.32,.16+we*.0004)/(1.+10.*oh))
            rebounds[i]=1
        else:
            kind[i]=2;stamp[i]=tick;contact_pos[i]=p;contact_vel[i]=tangent
            p=wp.vec3(-50.-float(i%400)*.02,-50.-float(i/400)*.02,-50.);velocity=wp.vec3(0.)
    pos[i]=p;vel[i]=velocity


def run(surface,fluid,age,folder=None):
    out=folder or PHASE/f"{surface}-{fluid}";out.mkdir(parents=True,exist_ok=True)
    bed=terrain_for(surface)
    blades=np.random.default_rng(452).uniform(.10,.27,bed.shape).astype("f4")
    np.save(out/"terrain.npy",bed);np.save(out/"blades.npy",blades)
    for t in range(0,age+1,5):
        for _,angle,offset in PULSES:
            pts,_=initial(t,angle,offset)
            if np.min(pts[:,2]-sample_bed(bed,*pts[:,:2].T)) < (.28 if surface=="grass" else .001335):
                raise ValueError(f"Archived path intersects {surface} at {t} ms; move handoff earlier")
    rho,high,low,sigma=FLUIDS[fluid]
    coords=np.array(list(itertools.product(range(-2,3),repeat=3)))
    r=np.linalg.norm(coords,axis=1);weights=np.maximum(0,1-(r/2.1)**2)**3
    moment=float((weights*coords[:,0]**2).sum())
    cleavage=sum(k*quad(lambda x:x*max(x/2.1-.30,0)*(1-x/2.1)**2,q,2.1)[0] for k,q in zip(coords[:,2],r) if k>0 and q<2.1)
    capillary=2*sigma/(rho*spacing**2*cleavage)
    wp.init();wp.set_device("cuda:0")
    def upload(a,typ):return wp.array(a,dtype=typ)
    bed_gpu=upload(bed,float);blade_gpu=upload(blades,float)
    pos=np.empty((0,3),"f4");vel=pos.copy();ids=np.empty(0,"i4");bounced=ids.copy()
    first_hit=upload(np.array([2**30],dtype='i4'),int)
    events=[];first=None;peak_secondary=0;first_secondary=None
    times=sorted(set(range(age,3001,25))|{age+delay for delay,_,_ in PULSES})
    one=len(np.load(STRIKE/"000.npy"));grid=wp.HashGrid(160,128,64)
    for t,end in zip(times,times[1:]):
        for j,(delay,angle,offset) in enumerate(PULSES):
            if t==age+delay:
                p0,v0=initial(age,angle,offset)
                pos=np.concatenate((pos,p0));vel=np.concatenate((vel,v0))
                ids=np.r_[ids,np.arange(one*j,one*(j+1),dtype="i4")]
                bounced=np.r_[bounced,np.zeros(one,"i4")]
        if t%25==0:
            np.savez(out/f"air-{t:04}.npz",p=pos,id=ids)
        if not len(pos):
            if t>=age+34:break
            continue
        n=len(pos);p=upload(pos,wp.vec3);v=upload(vel,wp.vec3);q=wp.empty_like(p);dest=wp.empty_like(p)
        trial=wp.empty_like(p);trial_v=wp.empty_like(p);kind=wp.zeros(n,dtype=int);la=wp.zeros(n);mu=wp.zeros(n)
        stamp=wp.zeros_like(kind);who=upload(ids,int);lift=upload(bounced,int)
        hit_p=wp.empty_like(p);hit_v=wp.empty_like(p)
        for tick in range(2*t,2*end):
            grid.build(p,2.1*spacing)
            wp.launch(drive,n,[grid.id,p,v,q,kind,bed_gpu,spacing,.0005,rho,high,low,capillary,moment,mu,trial,trial_v])
            for _ in range(4):
                grid.build(q,2.1*spacing)
                wp.launch(multipliers,n,[grid.id,q,la,float(weights.sum()),spacing])
                wp.launch(project,n,[grid.id,q,la,dest,float(weights.sum()),spacing]);q,dest=dest,q
            wp.launch(collide,n,[p,v,q,trial,trial_v,kind,stamp,who,lift,bed_gpu,blade_gpu,mu,rho,sigma,profiles[surface][7],int(surface=="grass"),tick+1,hit_p,hit_v,first_hit])
        pos=p.numpy();vel=v.numpy();k=kind.numpy();bounced=lift.numpy();landed=k>=2
        if np.any(bounced) and first_secondary is None:first_secondary=end
        if np.any((bounced>0)&(~landed)):
            lifted=(bounced>0)&(~landed)
            peak_secondary=max(peak_secondary,float(np.max(pos[lifted,2]-sample_bed(bed,*pos[lifted,:2].T))))
        if np.any(landed):
            event_time=stamp.numpy()[landed]*.5
            first=min(float(event_time.min()),first if first is not None else np.inf)
            events.append((event_time,ids[landed],hit_p.numpy()[landed],hit_v.numpy()[landed],k[landed],bounced[landed]))
        pos,vel,ids,bounced=(a[~landed] for a in (pos,vel,ids,bounced))
    if len(pos):raise RuntimeError(f"{len(pos)} parcels still airborne at end of recording")
    ts,ids,points,v,k,bounced=(np.concatenate(a) for a in zip(*events))
    assert np.array_equal(np.sort(ids),np.arange(3*one))
    order=np.argsort(ts);np.savez(out/"contacts.npz",ms=ts[order],id=ids[order],p=points[order],v=v[order],k=k[order],bounced=bounced[order])
    info=dict(surface=surface,fluid=fluid,handoff_ms=age,first_contact_ms=float(first_hit.numpy()[0])*.5,first_deposition_ms=first,first_rebound_by_ms=first_secondary,
              last_deposition_ms=float(ts.max()),rebounds=int(bounced.sum()),peak_secondary_m=peak_secondary,
              count=len(ts),rho=rho,mu_inf=high,mu_zero=low,sigma=sigma,capillary_acceleration=capillary,cleavage=cleavage)
    (out/"impact.json").write_text(json.dumps(info,indent=2));print(info,flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("surface",choices=profiles);ap.add_argument("fluid",choices=FLUIDS)
    ap.add_argument("--age",type=int,default=400);ap.add_argument("--out",type=Path)
    args=ap.parse_args();run(args.surface,args.fluid,args.age,args.out)
