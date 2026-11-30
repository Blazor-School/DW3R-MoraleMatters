"""Write staged, changing-topology FLM1 meshes in actor-local centimetres."""
import argparse
import json
import struct
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
from skimage.measure import marching_cubes
from film_review import fields,air_state
from render import ROOT, VOLUME


def film_mesh(folder,grid,ms):
    h,_=fields(folder,ms,grid["bed"].shape)
    bed=grid["bed"];dx=float(grid["dx"])
    surface=bed+h
    # A stock opaque engine material has no thin-film transmission. Report the
    # display threshold and discarded film volume separately from solver mass.
    visible=h>.00010
    y,x=np.nonzero(visible[:-1,:-1]|visible[1:,:-1]|visible[:-1,1:]|visible[1:,1:])
    ix=y*bed.shape[1]+x;nx=bed.shape[1]
    faces=np.concatenate((np.column_stack((ix,ix+nx,ix+1)),np.column_stack((ix+1,ix+nx,ix+nx+1))))
    faces=faces[np.count_nonzero(visible.ravel()[faces],axis=1)>=2]
    used,inv=np.unique(faces,return_inverse=True)
    j,i=np.unravel_index(used,bed.shape)
    v=np.column_stack((grid["origin"][0]+i*dx,grid["origin"][1]+j*dx,surface[j,i]))
    gy,gx=np.gradient(surface,dx);n=np.column_stack((-gx[j,i],-gy[j,i],np.ones(len(j))))
    n/=np.linalg.norm(n,axis=1)[:,None]
    return v,n,inv.reshape(-1,3),float(h[~visible].sum()*dx**2*1000)


def airborne(p):
    if not len(p):return np.empty((0,3)),np.empty((0,3)),np.empty((0,3),"i4"),np.empty((0,4))
    dx=.012
    origin=p.min(0)-3*dx
    local=(p-origin)/dx
    idx=np.floor(local).astype(int);shape=tuple(idx.max(0)+5)
    density=np.zeros(shape,"f4")
    # Conservative cloud-in-cell deposition. The sparse tail receives droplets
    # with a radius derived from the associated parcels' total physical volume.
    for a in (0,1):
        for b in (0,1):
            for c in (0,1):
                corner=idx+[a,b,c];w=np.prod(1-np.abs(local-corner),axis=1)
                np.add.at(density,tuple(corner.T),w*VOLUME/dx**3)
    density=gaussian_filter(density,.63)
    iso=.095
    if density.max()>iso:
        v,faces,n,_=marching_cubes(density,iso,allow_degenerate=False)
        tri=v[faces];wind=np.sum(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])*n[faces[:,0]],axis=1)
        if np.median(wind)>0:faces=faces[:,::-1]
        v=origin+v*dx
    else:v=np.empty((0,3));n=v.copy();faces=np.empty((0,3),"i4")
    residual=p[map_coordinates(density,local.T,order=1)<iso]
    cells=np.floor(residual/.028).astype("i4")
    _,group,count=np.unique(cells,axis=0,return_inverse=True,return_counts=True)
    xyz=np.column_stack([np.bincount(group,weights=axis)/count for axis in residual.T])
    drops=np.column_stack((xyz,np.cbrt(3*VOLUME*count/(4*np.pi))))
    return v,n,faces,drops


def export(folder,ages):
    meta=json.loads((folder/"impact.json").read_text())
    grid=np.load(folder/"grid.npz")
    out=ROOT/"GameMeshes"/folder.name;out.mkdir(parents=True,exist_ok=True)
    summary=[]
    for idx,ms in enumerate(ages,1):
        fv,fn,ff,missing=film_mesh(folder,grid,ms)
        air=air_state(folder,ms,meta["handoff_ms"]) if ms<meta["last_deposition_ms"] else np.empty((0,3))
        av,an,af,drops=airborne(air)
        v=np.concatenate((fv,av));n=np.concatenate((fn,an));f=np.concatenate((ff,af+len(fv)))
        assert np.isfinite(v).all() and (not len(f) or f.max()<len(v))
        with (out/f"{idx:04}.flm").open("wb") as file:
            file.write(struct.pack("<4sIII",b"FLM1",len(v),len(f),len(drops)))
            file.write(np.column_stack((100*v,n)).astype("<f4").tobytes());file.write(f.astype("<u4").tobytes());file.write((100*drops).astype("<f4").tobytes())
        if not len(air):
            h,_=fields(folder,ms,grid["bed"].shape)
            xy=np.rint((fv[:,:2]-grid["origin"])/grid["dx"]).astype(int)
            (100*h[xy[:,1],xy[:,0]]).astype("<f4").tofile(out/f"{idx:04}.depth")
        summary.append(dict(ms=ms,vertices=len(v),faces=len(f),droplet_groups=len(drops),below_display_threshold_L=missing))
    (out/"manifest.json").write_text(json.dumps(summary,indent=2));print(summary)


if __name__=="__main__":
    from pathlib import Path
    ap=argparse.ArgumentParser();ap.add_argument("folder",type=Path);ap.add_argument("ages",nargs="+",type=int)
    args=ap.parse_args();export(args.folder,args.ages)
