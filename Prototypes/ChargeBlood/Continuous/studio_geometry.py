"""Prepare optically shaded close-ups using the original 3D surface kernel."""
from pathlib import Path
import sys
import numpy as np
import warp as wp
from skimage.measure import marching_cubes
from scipy.ndimage import zoom
from film_review import air_state,fields
from impact import PHASE
from render import ROOT
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"ParticleStudy"))
from surface import kernels,splat


def air_surface(p):
    dx=.0027;tile=96
    p=p[(p[:,0]<4.9)&(p[:,1]>-2.6)&(p[:,1]<2.5)]
    centers,transforms,radius=kernels(p,.00297)
    occupied=np.unique(np.floor(centers/(dx*tile)).astype(int),axis=0)
    vs=[];fs=[];start=0
    # Keep only faces owned by the tile; a halo supplies cross-boundary kernels.
    for cell in occupied:
        origin=(cell*tile-2)*dx
        mask=np.all((centers+radius[:,None]>origin)&(centers-radius[:,None]<origin+(tile+4)*dx),axis=1)
        num=int(mask.sum())
        if not num:continue
        density=wp.zeros((tile+5,)*3,dtype=float)
        wp.launch(splat,num,[wp.array(centers[mask],dtype=wp.vec3),wp.array(transforms[mask],dtype=wp.mat33),wp.array(radius[mask],dtype=float),wp.vec3(*origin),dx,density])
        data=density.numpy()
        if data.max()<=.57:continue
        vertices,faces,_,_=marching_cubes(data,.57,allow_degenerate=False)
        midpoint=vertices[faces].mean(axis=1)
        faces=faces[np.all((midpoint>=2)&(midpoint<tile+2),axis=1)]
        if not len(faces):continue
        used,indices=np.unique(faces,return_inverse=True)
        vs.append(vertices[used]*dx+origin);fs.append(indices.reshape(-1,3)+start);start+=len(used)
    return np.concatenate(vs),np.concatenate(fs)


def prepare(folder,ms,with_air):
    out=ROOT/"StudioGeometry";out.mkdir(exist_ok=True)
    grid=np.load(folder/"grid.npz");h,_=fields(folder,ms,grid["bed"].shape)
    origin=grid["origin"];dx=float(grid["dx"])
    i0,j0=np.maximum(0,np.floor(([-.5,-3.0]-origin)/dx).astype(int))
    i1,j1=np.minimum(h.shape[::-1],np.ceil(([5,2.6]-origin)/dx).astype(int))
    # Piecewise linear interpolation preserves the zero boundary and subcell
    # wet/dry contour. The mesh is closed above a microscopic contact separation.
    local=h[j0:j1,i0:i1];scale=3
    high=zoom(local,((1+(local.shape[0]-1)*scale)/local.shape[0],(1+(local.shape[1]-1)*scale)/local.shape[1]),order=1)
    level=.000025
    edge=np.stack((np.zeros_like(high),high,np.zeros_like(high)))
    v,f,_,_=marching_cubes(edge,level,allow_degenerate=False)
    from scipy.ndimage import map_coordinates
    wet=map_coordinates(high,v[:,1:].T,order=1)
    top=v[:,0]>=1
    xyz=np.column_stack((origin[0]+dx*(i0+v[:,2]/scale),origin[1]+dx*(j0+v[:,1]/scale),np.where(top,wet,0)+.000012))
    # Explicitly orient the top surface away from the receiver.
    tri=xyz[f];normal=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    if np.median(normal[np.all(top[f],axis=1),2])<0:f=f[:,::-1]
    kw=dict(film=xyz.astype("f4"),film_faces=f.astype("i4"),depth=wet.astype("f4"))
    if with_air:
        p=air_state(folder,ms,400);v,f=air_surface(p)
        kw.update(air=v.astype("f4"),air_faces=f.astype("i4"))
    np.savez(out/f"{folder.name}-{ms}.npz",**kw)


if __name__=="__main__":
    wp.init();wp.set_device("cuda:0")
    for fluid,late in (("blood",2350),("water",2875)):
        for ms in (700,late):prepare(PHASE/f"flat-{fluid}",ms,ms==700)
