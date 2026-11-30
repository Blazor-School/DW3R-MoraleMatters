"""Exercise the constitutive kernel and independently audit the recorded transfers."""
import json
import numpy as np
import warp as wp
from impact import PHASE, FLUIDS
from render import ROOT,VOLUME
from solver import drive,spacing,profiles


def rheology():
    wp.init();wp.set_device("cuda:0")
    coords=np.indices((9,9,9)).reshape(3,-1).T-4
    center=np.flatnonzero(np.all(coords==0,axis=1))[0]
    r2=np.sum(coords**2,axis=1);w=np.maximum(0,1-r2/2.1**2)**3
    moment=float((w*coords[:,0]**2).sum())
    p=wp.array(coords*spacing+[0,0,1],dtype=wp.vec3);n=len(coords)
    grid=wp.HashGrid(16,16,16);grid.build(p,2.1*spacing)
    kind=wp.zeros(n,dtype=int);mu=wp.zeros(n);bed=wp.zeros((3,3),dtype=float)
    q=wp.empty_like(p);trial=wp.empty_like(p);vel=wp.empty_like(p)
    out={}
    for fluid,(rho,hi,low,sigma) in FLUIDS.items():
        values={}
        for shear in (0.,1.,10.,100.,1000.):
            v=np.zeros((n,3),"f4");v[:,0]=coords[:,1]*spacing*shear
            wp.launch(drive,n,[grid.id,p,wp.array(v,dtype=wp.vec3),q,kind,bed,spacing,.0005,rho,hi,low,0.,moment,mu,trial,vel])
            measured=float(mu.numpy()[center]);expected=hi+(low-hi)*(1+(3.313*shear)**2)**(-.3216)
            assert abs(expected-measured)<1e-7
            gravity=float(vel.numpy()[center,2]/.0005)
            assert abs(gravity+9.81)<1e-4
            values[shear]=measured
        out[fluid]={"mu_Pa_s_by_shear_per_s":values,"gravity_m_s2":gravity}
    return out


def study(folder):
    info=json.loads((folder/"result.json").read_text())
    with np.load(folder/"contacts.npz") as ev:
        ids=ev["id"];p=ev["p"];k=ev["k"]
    assert len(ids)==203163 and np.array_equal(np.sort(ids),np.arange(len(ids)))
    assert np.isfinite(p).all()
    grid=np.load(folder/"grid.npz");dx=float(grid["dx"]);origin=grid["origin"];bed=grid["bed"]
    with np.load(folder/f'film-{info["last_ms"]:04}.npz') as frame:
        ix=frame["idx"];h=frame["h"];held=frame["held"];soaked=frame["absorbed"]
    y,x=np.unravel_index(ix,bed.shape);x=origin[0]+x*dx;y=origin[1]+y*dx
    total=h+held+soaked;physical=h+held
    floor=k==2
    volume_l=total.astype("f8").sum()*dx**2*1000
    expected=np.count_nonzero(floor)*VOLUME*1000
    assert abs(volume_l-expected)<2e-6
    capacity,_,_,s0,*_=profiles[info["surface"]]
    if info.get("mapped_receiver"):
        capacity,s0=.009,.25
        survey=np.genfromtxt(ROOT/"terrain.tsv",delimiter="\t",skip_header=1,usecols=(0,1,4))
        receiver=np.zeros((101,113),"u1")
        receiver[np.rint((survey[:,1]+5)*10).astype(int),np.rint((survey[:,0]+1.2)*10).astype(int)]=survey[:,2]
        on_rock=receiver[np.clip(np.rint((y+5)*10).astype(int),0,100),np.clip(np.rint((x+1.2)*10).astype(int),0,112)]==4
        assert np.all(soaked[on_rock]==0)
    assert np.max(soaked)<=capacity*(1-s0)+2e-8
    cix=np.rint((p[floor,:2]-origin)/dx).astype(int)
    contact_cells=cix[:,1]*bed.shape[1]+cix[:,0]
    pulse_sets=[np.unique(contact_cells[ids[floor]//67721==j]) for j in range(3)]
    index,count=np.unique(np.concatenate(pulse_sets),return_counts=True)
    outside=(x<-1.2)|(x>10)|(y<-5)|(y>5)
    ledger=np.genfromtxt(folder/"ledger.csv",delimiter=",",names=True)
    t=np.abs(ledger["ms"]-3000).argmin()
    return dict(first_contact_ms=info["first_contact_ms"],settled_ms=info["settled_ms"],last_ms=info["last_ms"],
                rebounds=info["rebounds"],final_L=info["final"][1:6],surface_ke_peak_J=float(ledger["surface_kinetic_J"].max()),
                mass_kg=VOLUME*len(ids)*info["rho"],max_ledger_error_L=info["volume_max_error_L"],
                exported_film_error_L=volume_l-expected,shared_contact_cells=int((count>=2).sum()),triple_contact_cells=int((count==3).sum()),
                film_over_0_1mm_m2=float((physical>.0001).sum()*dx**2),deepest_film_mm=float(physical.max()*1000),
                mean_x_after_minus_contact_m=float(np.average(x,weights=total)-p[floor,0].mean()),
                outside_survey_L=float(total[outside].astype("f8").sum()*dx**2*1000) if info["surface"]=="uneven" else None,
                last_mobile_over_2cm_s_L=info["final"][6])


if __name__=="__main__":
    data={"calibration":rheology(),"treatments":{d.name:study(d) for d in sorted(PHASE.iterdir()) if (d/"result.json").exists()}}
    dest=ROOT/"Review/Continuous/diagnostics.json"
    dest.write_text(json.dumps(data,indent=2));print(dest)
