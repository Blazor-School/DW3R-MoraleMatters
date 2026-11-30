"""Extract the solver level set as a diagnostic without Blender's particle mesher."""
import argparse
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np
import openvdb


def interface(cache,raw,center,padding):
    grid=openvdb.read(str(cache),"phi")
    cell=float(grid.metadata["file_voxel_size"])
    dims=np.array(grid.metadata["file_base_resolution"])
    q=(raw-center)/cell+dims*.5
    lower=np.maximum(0,np.floor(q.min(0)).astype(int)-padding)
    upper=np.minimum(dims,np.ceil(q.max(0)).astype(int)+padding+1)
    phi=np.empty(tuple(upper-lower),dtype=np.float32)
    grid.copyToArray(phi,ijk=tuple(lower))
    boundary=np.concatenate([np.take(phi,[0,-1],axis=axis).ravel() for axis in range(3)])
    if boundary.min()<=0:
        raise RuntimeError("Cached liquid crosses the extraction window")
    volume_ml=np.count_nonzero(phi<0)*cell**3*1e6
    box=openvdb.FloatGrid(3.)
    box.gridClass=openvdb.GridClass.LEVEL_SET
    box.copyFromArray(np.minimum(phi,3.))
    vertices,triangles,quads=box.convertToPolygons(isovalue=0,adaptivity=0)
    vertices=(vertices+lower-dims*.5)*cell+center
    triangles=np.concatenate((triangles,quads[:,[0,1,2]],quads[:,[0,2,3]]))
    a,b,c=np.moveaxis(vertices[triangles],1,0)
    normals=np.cross(b-a,c-a)
    if np.einsum("ni,ni->",a,np.cross(b,c))<0:
        triangles=triangles[:,[0,2,1]]
        normals=-normals
    vertex_normals=np.zeros_like(vertices)
    for corner in range(3):
        np.add.at(vertex_normals,triangles[:,corner],normals)
    length=np.linalg.norm(vertex_normals,axis=1)
    usable=length>1e-12
    vertex_normals[usable]/=length[usable,None]
    vertex_normals[~usable]=(0,0,1)
    return (np.column_stack((vertices*100,vertex_normals)).astype("<f4"),
            triangles[:,[0,2,1]].astype("<u4"),
            dict(grid=dims.tolist(),cell_m=cell,volume_ml_cell_centers=float(volume_ml),
                 extraction_boundary_min_phi=float(boundary.min()),
                 vertices=len(vertices),triangles=len(triangles)))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("state",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--raw",type=Path)
    parser.add_argument("--ages",nargs="+",type=int,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    manifest=json.loads((args.state/"manifest.json").read_text(encoding="utf-8"))
    center=np.mean(manifest["bounds"],axis=0)
    args.output.mkdir(parents=True,exist_ok=True)
    results=[]
    for age in args.ages:
        frame=math.floor(age*manifest["fps"]/1000+.5)+1
        cache=args.state/"cache/data"/f"fluid_data_{frame:04}.vdb"
        raw=np.load((args.raw or args.state/"raw")/f"{frame:04}.npy")
        points,faces,result=interface(cache,raw,center,16)
        with (args.output/f"{frame:04}.flm").open("wb") as stream:
            stream.write(struct.pack("<4sIII",b"FLM1",len(points),len(faces),0))
            stream.write(points.tobytes())
            stream.write(faces.tobytes())
        results.append(dict(age=age,**result))
        print(results[-1],flush=True)
    (args.output/"interface.json").write_text(json.dumps(results,indent=2),encoding="utf-8")


if __name__=="__main__":
    main()
