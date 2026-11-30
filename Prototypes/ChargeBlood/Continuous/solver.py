"""One three-pulse Charge. Continue the archived PBF markers in SI units."""
from pathlib import Path
import argparse,csv,itertools,json,sys
import numpy as np
from scipy.integrate import quad
import warp as wp

root=Path('build/ChargeBloodContinuous')
strike=Path('build/ChargeBloodParticle/Strike')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ParticleStudy'))
from solve import multipliers,project,density_weight

spacing=.0033*.90
dt=.0005
delays=(0,17,34)
profiles={
    # Capacity and wetting values are experimental receiver settings.
    # effective storage depth (m), permeability (m²), rate ceiling (m/s),
    # initial water saturation, friction, pinning, wetting/retention rate (1/s), roughness
    'flat':(0,0,0,0,.18,.13,.0,.2),'slope':(0,0,0,0,.15,.09,.20,.2),
    'uneven':(0,0,0,0,.20,.12,.14,.4),'dry':(.009,2e-9,.003,0,.32,.28,.26,.65),
    'saturated':(.009,2e-9,.003,.96,.32,.28,.26,.65),'grass':(.008,1.5e-9,.002,0,.34,.28,.26,.65)}
lo=(-4.,-14.);cell=.05

@wp.func
def height(x:float,y:float,terrain:wp.array2d[float]):
    ix=wp.clamp((x+4.)/.05,0.,float(terrain.shape[1]-1)-.001)
    iy=wp.clamp((y+14.)/.05,0.,float(terrain.shape[0]-1)-.001)
    j=int(iy);i=int(ix);a=ix-float(i);b=iy-float(j)
    return wp.lerp(wp.lerp(terrain[j,i],terrain[j,i+1],a),wp.lerp(terrain[j+1,i],terrain[j+1,i+1],a),b)

@wp.func
def normal(p:wp.vec3,terrain:wp.array2d[float]):
    dx=height(p[0]+.01,p[1],terrain)-height(p[0]-.01,p[1],terrain)
    dy=height(p[0],p[1]+.01,terrain)-height(p[0],p[1]-.01,terrain)
    return wp.normalize(wp.vec3(-dx,-dy,.02))

@wp.kernel
def drive(grid:wp.uint64,p:wp.array[wp.vec3],v:wp.array[wp.vec3],q:wp.array[wp.vec3],
          kind:wp.array[int],terrain:wp.array2d[float],d:float,step:float,rho:float,
          muInf:float,muZero:float,capillary:float,moment:float,mu:wp.array[float],trial:wp.array[wp.vec3],trial_v:wp.array[wp.vec3]):
    i=wp.tid()
    if kind[i]>=2:
        q[i]=p[i]
        return
    grad=wp.mat33(0.);lap=wp.vec3(0.);pull=wp.vec3(0.)
    for j in wp.hash_grid_query(grid,p[i],2.1*d):
        r=(p[j]-p[i])/d
        k=wp.length(r)/2.1
        if k<1. and kind[j]<2:
            w=density_weight(r);dv=v[j]-v[i]
            grad+=wp.outer(dv,r)*w
            lap+=dv*w
            pull+=r*(wp.max(k-.30,0.)*(1.-k)*(1.-k))
    strain=(grad+wp.transpose(grad))*(.5/(d*moment))
    rate=wp.sqrt(2.*wp.ddot(strain,strain))
    near=p[i][2]-height(p[i][0],p[i][1],terrain)<1.5*d
    if near:
        n=normal(p[i],terrain)
        rate=wp.sqrt(rate*rate+wp.length_sq(v[i]-n*wp.dot(v[i],n))/(d*d))
    visc=muInf+(muZero-muInf)*wp.pow(1.+3.313*3.313*rate*rate,-.3216)
    mu[i]=visc
    # Discrete Laplacian normalized by the one-axis second kernel moment.
    acc=wp.vec3(0.,0.,-9.81)+pull*capillary+lap*(2.*visc/(rho*d*d*moment))
    if not near: acc-=v[i]*1.8
    trial_v[i]=v[i]+step*acc
    trial[i]=p[i]+step*trial_v[i]
    q[i]=trial[i]

@wp.kernel
def boundary(q:wp.array[wp.vec3],kind:wp.array[int],terrain:wp.array2d[float],d:float):
    i=wp.tid()
    if kind[i]<2:
        a=q[i];z=height(a[0],a[1],terrain)+.45*d
        if a[2]<z:
            n=normal(a,terrain)
            a+=n*((z-a[2])*n[2])
            a[2]=wp.max(a[2],height(a[0],a[1],terrain)+.45*d);q[i]=a

@wp.kernel
def advance(p:wp.array[wp.vec3],v:wp.array[wp.vec3],q:wp.array[wp.vec3],kind:wp.array[int],
            touched:wp.array[int],landing:wp.array[wp.vec3],mu:wp.array[float],terrain:wp.array2d[float],
            pores:wp.array2d[int],blades:wp.array2d[float],params:wp.array[float],step:float,d:float,
            rho:float,sigma:float,stamp:int,first:wp.array[int],lifted:wp.array[int],veg:wp.array[int],trial:wp.array[wp.vec3],trial_v:wp.array[wp.vec3]):
    i=wp.tid()
    if kind[i]>=2:return
    a=q[i];vel=trial_v[i]+(a-trial[i])/step;old=v[i];z=height(a[0],a[1],terrain)
    dist=a[2]-z
    if dist<.51*d:
        n=normal(a,terrain);tang=vel-wp.dot(vel,n)*n
        impact=wp.max(0.,-wp.dot(old,n))
        # Wall viscosity plus Coulomb friction and contact-line pinning.
        speed=wp.length(tang)
        tang=tang/(1.+step*3.*mu[i]/(rho*d*d))
        tang*=wp.max(0.,1.-step*(9.81*params[4]+params[5]*sigma/(rho*d*d))/wp.max(speed,.00001))
        vel=tang+wp.max(0.,wp.dot(vel,n))*n
        if touched[i]==0:
            wp.atomic_min(first,0,stamp)
            touched[i]=1
            we=rho*impact*impact*d/sigma
            oh=mu[i]/wp.sqrt(rho*sigma*d)
            rand=wp.rand_init(341,i)
            # Unresolved rough-impact rebound of existing parcels; pressure
            # projection also redirects colliding neighbors without this term.
            if we>18. and wp.randf(rand)<.08+.18*params[7]:
                vel+=n*(impact*wp.min(.32,.16+we*.0004)/(1.+10.*oh))
        kind[i]=1
        ix=wp.clamp(int((a[0]+4.)/.05),0,pores.shape[1]-1)
        iy=wp.clamp(int((a[1]+14.)/.05),0,pores.shape[0]-1)
        state=wp.rand_init(stamp*193,i)
        capacity=int(params[0]*.05*.05/(d*d*d))
        limit=int(float(capacity)*(1.-params[3]))
        if capacity>0 and pores[iy,ix]<limit:
            sat=params[3]+float(pores[iy,ix])/float(capacity)
            flux=wp.min(params[2],params[1]*rho*9.81/mu[i])*(1.-sat)
            if wp.randf(state)<1.-wp.exp(-flux*step/d):
                previous=wp.atomic_add(pores,iy,ix,1)
                if previous<limit:kind[i]=3
                else:wp.atomic_sub(pores,iy,ix,1)
        if kind[i]==1 and speed<.25 and wp.randf(state)<params[6]*step:kind[i]=2
    elif touched[i]>0 and dist>4.*d:
        kind[i]=0
        if vel[2]>.05:lifted[i]=1
    if params[8]>0. and kind[i]<2 and dist>.01 and dist<.28:
        # Individual proxy blades are inclined narrow ribbons anchored in
        # measured-scale vegetation cells; detect crossings of the ribbon.
        ix=int(wp.floor((a[0]+4.)/.05));iy=int(wp.floor((a[1]+14.)/.05))
        if ix>=0 and ix<blades.shape[1] and iy>=0 and iy<blades.shape[0]:
            h=blades[iy,ix]
            bx=-4.+(float(ix)+.5)*.05
            by=-14.+(float(iy)+.5)*.05
            s=a[0]-bx-.08*dist
            prev=p[i][0]-bx-.08*(p[i][2]-z)
            if dist<h and wp.abs(a[1]-by)<.0035 and prev*s<=0.:
                state=wp.rand_init(i,stamp)
                if wp.randf(state)<.60:
                    kind[i]=2;veg[i]=1;touched[i]=1;wp.atomic_min(first,0,stamp)
    if kind[i]>=2:
        landing[i]=a
        # Isolate inactive markers from the unchanged legacy pressure kernels.
        a=wp.vec3(-50.-float(i%400)*.02,-50.-float(i/400)*.02,-50.)
        vel=wp.vec3(0.)
    p[i]=a;v[i]=vel

def terrain_for(name):
    y,x=np.mgrid[:561,:561];x=lo[0]+x*cell;y=lo[1]+y*cell
    z=np.zeros_like(x)
    if name=='slope':z=-.14*np.minimum(x,5.7)
    if name=='uneven':
        from scipy.interpolate import RegularGridInterpolator
        data=np.genfromtxt(root/'terrain.tsv',delimiter='\t',skip_header=1,usecols=(0,1,2))
        xs,ys=np.unique(data[:,0]),np.unique(data[:,1])
        source=np.full((len(ys),len(xs)),np.nan)
        source[np.searchsorted(ys,data[:,1]),np.searchsorted(xs,data[:,0])]=data[:,2]
        if not np.isfinite(source).all():raise ValueError("Survey contains terrain holes")
        z=RegularGridInterpolator((ys,xs),source)((np.clip(y,ys[0],ys[-1]),np.clip(x,xs[0],xs[-1])))
    return z.astype('f4')

def handoff():
    cloud=np.load(strike/'particles/400.npy');old=np.load(strike/'particles/395.npy')
    p=[];v=[]
    for angle,offset in [(0,0),(-23,-.09),(28,.09)]:
        t=np.deg2rad(angle);c,s=np.cos(t),np.sin(t);R=np.array([[c,-s,0],[s,c,0],[0,0,1]])
        p.append(cloud*.90@R.T+[-s*offset,c*offset,1.2])
        v.append((cloud-old)*180@R.T)
    return np.concatenate(p).astype('f4'),np.concatenate(v).astype('f4')

def run(name,fluid,seconds):
    out=root/(name+'-'+fluid);out.mkdir(parents=True,exist_ok=True)
    blood=fluid=='blood';rho,hi,low,sigma=(1055.,.0035,.056,.0575) if blood else (998.,.001,.001,.072)
    params=(*profiles[name],float(name=='grass'))
    coords=np.array(list(itertools.product(range(-2,3),repeat=3)))
    r=np.linalg.norm(coords,axis=1);w=np.maximum(0,1-(r/2.1)**2)**3
    moment=float((w*coords[:,0]**2).sum())
    cleavage=sum(k*quad(lambda x:x*max(x/2.1-.30,0)*(1-x/2.1)**2,q,2.1)[0] for k,q in zip(coords[:,2],r) if k>0 and q<2.1)
    capillary=2*sigma/(rho*spacing**2*cleavage)
    pos,vel=handoff();N=len(pos);one=N//3;parcel=spacing**3*1000
    terrain=terrain_for(name);np.save(out/'terrain.npy',terrain)
    blades=np.random.default_rng(452).uniform(.10,.27,terrain.shape).astype('f4')
    np.save(out/'blades.npy',blades)
    # Check the real cache against the surface before selecting the handoff.
    for age in range(0,401,10):
        sample=np.load(strike/'particles'/f'{age:03}.npy')*.90
        for a,o in [(0,0),(-23,-.09),(28,.09)]:
            c,s=np.cos(np.deg2rad(a)),np.sin(np.deg2rad(a))
            x=c*sample[:,0]-s*(sample[:,1]+o);y=s*sample[:,0]+c*(sample[:,1]+o)
            z=terrain[np.clip(np.rint((y-lo[1])/cell).astype(int),0,terrain.shape[0]-1),np.clip(np.rint((x-lo[0])/cell).astype(int),0,terrain.shape[1]-1)]
            if np.min(sample[:,2]+1.2-z)<.28*(name=='grass')+.0014:raise ValueError(f'Contact before handoff at {age} ms on {name}')
    wp.init();wp.set_device('cuda:0')
    def arr(x,dtype):return wp.array(x,dtype=dtype)
    p=arr(pos,wp.vec3);v=arr(vel,wp.vec3);q=wp.empty_like(p);dest=wp.empty_like(p)
    trial=wp.empty_like(p);trial_v=wp.empty_like(v)
    la=wp.zeros(N);mu=wp.zeros(N);kind=wp.zeros(N,dtype=int);touch=wp.zeros_like(kind)
    lift=wp.zeros_like(kind);veg=wp.zeros_like(kind);land=wp.zeros_like(p)
    initial=arr(np.array([2**30],np.int32),int);bed=arr(terrain,float);plant=arr(blades,float)
    pores=wp.zeros(terrain.shape,dtype=int);cfg=arr(np.array(params,'f4'),float)
    grid=wp.HashGrid(160,128,64)
    report=[];settled=None;quiet=0
    for tick in range(800,int(2000*seconds)+1):
        ms=tick*.5
        active=one*(1+int(ms>=417)+int(ms>=434))
        if tick%50==0 or tick==800:
            xyz=p.numpy();k=kind.numpy();velocity=v.numpy();fixed=k>=2
            xyz[fixed]=land.numpy()[fixed]
            speed=np.linalg.norm(velocity[:active],axis=1)
            counts=np.bincount(k[:active],minlength=4);counts[0]+=N-active
            assert counts.sum()==N and np.isfinite(xyz).all()
            ground=terrain[np.clip(np.rint((xyz[:,1]+5)/cell).astype(int),0,terrain.shape[0]-1),np.clip(np.rint((xyz[:,0]+1.2)/cell).astype(int),0,terrain.shape[1]-1)]
            if np.any((xyz[:active,0]<lo[0])|(xyz[:active,0]>24.)|(np.abs(xyz[:active,1])>14)):raise ValueError("Marker outside sampled terrain")
            quiet=quiet+1 if ms>900 and counts[0]==0 and np.percentile(speed,99)<.025 and np.mean(speed**2)<.0003 else 0
            if quiet>=9 and settled is None:settled=ms-200
            report.append([ms,*list(counts*parcel),veg.numpy().sum()*parcel,np.percentile(speed,99),.5*rho*spacing**3*np.sum(speed**2),lift.numpy().sum(),np.percentile(mu.numpy()[:active],50)])
            np.savez(out/f'{int(ms):04}.npz',p=xyz.astype('f4'),k=k.astype('u1'),n=active)
            if settled is not None and ms>=settled+500:break
        # Inactive pulses must not participate in neighbors before injection.
        # Each active slice references the original device array.
        pa=p[:active];va=v[:active];qa=q[:active];destA=dest[:active]
        grid.build(pa,2.1*spacing)
        wp.launch(drive,active,[grid.id,pa,va,qa,kind,bed,spacing,dt,rho,hi,low,capillary,moment,mu,trial,trial_v])
        wp.launch(boundary,active,[qa,kind,bed,spacing])
        for _ in range(4):
            grid.build(qa,2.1*spacing)
            wp.launch(multipliers,active,[grid.id,qa,la,float(w.sum()),spacing])
            wp.launch(project,active,[grid.id,qa,la,destA,float(w.sum()),spacing])
            wp.launch(boundary,active,[destA,kind,bed,spacing])
            qa,destA=destA,qa
        wp.launch(advance,active,[pa,va,qa,kind,touch,land,mu,bed,pores,plant,cfg,dt,spacing,rho,sigma,tick,initial,lift,veg,trial,trial_v])
    with (out/'ledger.csv').open('w',newline='') as f:
        writer=csv.writer(f);writer.writerow(['ms','air_L','free_L','retained_L','absorbed_L','blade_subset_L','p99_speed_m_s','kinetic_J','ever_relaunched_markers','median_mu_Pa_s']);writer.writerows(report)
    first=float(initial.numpy()[0])*.5
    result=dict(surface=name,fluid=fluid,count=N,litres=parcel*N,density=rho,mu_infty=hi,mu_zero=low,sigma=sigma,cohesion_acceleration=capillary,rest_sum=float(w.sum()),kernel_axis_moment=moment,cleavage_sum=cleavage,dt=dt,receiver=params,first_contact_ms=first,settling_ms=settled,last_ms=ms,final=report[-1])
    (out/'result.json').write_text(json.dumps(result,indent=2,default=float));print(result,flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('surface',choices=profiles);parser.add_argument('fluid',choices=['water','blood']);parser.add_argument('--seconds',type=float,default=3.)
    args=parser.parse_args();run(args.surface,args.fluid,args.seconds)
