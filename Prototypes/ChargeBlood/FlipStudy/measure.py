"""Measure matched surfaces and their raw primary marker support."""
import argparse
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

AGES=(0,40,70,105,145,195,260,350)


def load_flm(path):
    data=path.read_bytes()
    magic,n,m,d=struct.unpack_from("<4sIII",data)
    if magic!=b"FLM1" or len(data)!=16+n*24+m*12+d*16:
        raise ValueError(f"Invalid FLM1 frame {path}")
    p=np.frombuffer(data,dtype="<f4",count=n*6,offset=16).reshape(-1,6)[:,:3]*.01
    f=np.frombuffer(data,dtype="<u4",count=m*3,offset=16+n*24).reshape(-1,3)[:,[0,2,1]]
    drops=np.frombuffer(data,dtype="<f4",count=d*4,offset=16+n*24+m*12).reshape(-1,4)
    if not np.isfinite(p).all() or (m and f.max()>=n) or not np.isfinite(drops).all():
        raise ValueError(f"Nonfinite value or bad mesh index in {path}")
    return p,f,len(drops)


def components(n,edges):
    parents=np.arange(n,dtype=np.int64)
    start,end=edges[:,0],edges[:,1]
    while len(start):
        a,b=parents[start],parents[end]
        lo,hi=np.minimum(a,b),np.maximum(a,b)
        different=lo!=hi
        if not different.any():
            break
        np.minimum.at(parents,hi[different],lo[different])
        while not np.array_equal(parents,parents[parents]):
            parents=parents[parents]
        start,end=start[different],end[different]
    _,labels=np.unique(parents,return_inverse=True)
    return labels


def distributions(values):
    return [round(float(x),3) for x in np.percentile(values,[10,25,50,75,90])] if len(values) else []


def inspect_mesh(points,faces,spray):
    if not len(faces):
        return dict(components=0,closed=0,spray=spray)
    edges=np.concatenate((faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]))
    unique,edge_counts=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
    labels=components(len(points),unique)
    part=labels[faces[:,0]]
    count=int(labels.max())+1
    # Double precision and a nearby reference point limit cancellation.
    one,two,three=np.moveaxis(points[faces].astype(float),1,0)
    one0,two0,three0=one-one.mean(0),two-one.mean(0),three-one.mean(0)
    signed=np.einsum("ij,ij->i",one0,np.cross(two0,three0))/6
    volumes=np.abs(np.bincount(part,weights=signed,minlength=count))
    closed=np.ones(count,dtype=bool)
    closed[labels[unique[edge_counts!=2,0]]]=False
    good=volumes[closed & (volumes>0)]
    volume=float(good.sum())
    diameters=(6*good/math.pi)**(1/3)*100
    bins=np.histogram(diameters,[0,1,3,12,25,np.inf])[0].tolist()

    # Estimate area-weighted thickness from inward face-normal rays that exit
    # a distinctly opposing face of that same closed connected component.
    normals=np.cross(two-one,three-one)
    area=np.linalg.norm(normals,axis=1)
    accepted=np.flatnonzero(closed[part] & (area>1e-12))
    thickness=[]
    if len(accepted):
        rng=np.random.default_rng(513)
        pick=rng.choice(accepted,2048,p=area[accepted]/area[accepted].sum())
        tree=BVHTree.FromPolygons(points.tolist(),faces.tolist(),all_triangles=True)
        eps=.00002
        for i in pick:
            n=Vector(normals[i]/area[i])
            origin=Vector((one[i]+two[i]+three[i])/3)
            _,other,face,distance=tree.ray_cast(origin-eps*n,-n,1.5)
            if face is not None and part[i]==part[face] and n.dot(other)<-.4:
                thickness.append((distance+eps)*1000)
    return dict(components=count,closed=int(closed.sum()),open_edges=int(np.count_nonzero(edge_counts==1)),
                nonmanifold_edges=int(np.count_nonzero(edge_counts>2)),
                closed_volume_ml=round(volume*1e6,2),
                largest_fraction=round(float(good.max())/volume,5) if volume else None,
                fragment_diameter_cm_bins=bins,fragment_diameter_cm_p10_p25_p50_p75_p90=distributions(diameters),
                thickness_mm_p10_p25_p50_p75_p90=distributions(thickness),thickness_valid_rays=len(thickness),
                minimum_m=points.min(0).tolist(),maximum_m=points.max(0).tolist(),spray=spray)


def inspect_raw(markers,lower,upper,cell):
    coordinates=np.floor((markers-lower)/cell).astype(np.int64)
    shape=(np.ceil((upper-lower)/cell).astype(np.int64)+5)
    translated=coordinates+2
    if (translated<0).any() or (translated>=shape).any():
        raise ValueError("Primary markers unexpectedly outside the simulation grid")
    occupied,weights=np.unique(np.ravel_multi_index(translated.T,shape),return_counts=True)
    coordinates=np.column_stack(np.unravel_index(occupied,shape))
    links=[]
    ids=np.arange(len(occupied))
    for dx,dy,dz in ((1,0,0),(0,1,0),(0,0,1)):
        offset=np.array([dx,dy,dz])
        can_link=(coordinates+offset<shape).all(axis=1)
        source=ids[can_link]
        next_id=np.ravel_multi_index((coordinates[source]+offset).T,shape)
        other=np.searchsorted(occupied,next_id).clip(max=len(occupied)-1)
        valid=occupied[other]==next_id
        links.append(np.column_stack((source[valid],other[valid])))
    labels=components(len(occupied),np.concatenate(links))
    frequencies=np.bincount(labels,weights=weights)
    margin=np.minimum(markers-lower,upper-markers)
    return dict(marker_count=len(markers),occupied_cells=len(occupied),face_connected_groups=len(frequencies),
                largest_marker_fraction=round(float(frequencies.max()/len(markers)),5),
                groups_with_8_or_more_markers=int(np.count_nonzero(frequencies>=8)),
                min_boundary_margin_mm=round(float(margin.min()*1000),3),
                fraction_within_two_cells_of_boundary=round(float((margin.min(axis=1)<2*cell).mean()),6),
                minimum_m=markers.min(0).tolist(),maximum_m=markers.max(0).tolist())


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("surface",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--state",type=Path)
    parser.add_argument("--state-only",action="store_true")
    parser.add_argument("--scale",type=float,default=1.0)
    parser.add_argument("--ages",type=int,nargs="+",default=AGES)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    record={"surface":str(args.surface),"scale":args.scale,"samples":[]}
    if args.state:
        state=json.loads((args.state/"manifest.json").read_text(encoding="utf-8"))
        lower,upper=np.array(state["bounds"])
        nearest=math.inf
        peak_close=0
        count_range=[]
        for raw_path in sorted((args.state/"raw").glob("*.npy")):
            primary=np.load(raw_path)
            margin=np.minimum(primary-lower,upper-primary).min(axis=1)
            nearest=min(nearest,float(margin.min()))
            peak_close=max(peak_close,float((margin<2*state["cell_m"]).mean()))
            count_range.append(len(primary))
        record["state_boundary"]=dict(frames=len(count_range),minimum_margin_mm=round(nearest*1000,3),
                                      peak_fraction_within_two_cells=peak_close,
                                      primary_count_range=[min(count_range),max(count_range)])
    for age in args.ages:
        frame=math.floor(age/5+.5)+1
        row={"ms":age}
        if not args.state_only:
            points,faces,spray=load_flm(args.surface/f"{frame:04}.flm")
            row["mesh"]=inspect_mesh(points*args.scale,faces,spray)
        if args.state:
            raw=np.load(args.state/"raw"/f"{frame:04}.npy")
            row["raw"]=inspect_raw(raw,lower,upper,state["cell_m"])
        record["samples"].append(row)
        print(json.dumps(row),flush=True)
    args.output.parent.mkdir(exist_ok=True,parents=True)
    args.output.write_text(json.dumps(record,indent=2),encoding="utf-8")


if __name__=="__main__":
    main()
