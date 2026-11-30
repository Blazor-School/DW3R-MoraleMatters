"""Read completed Mantaflow snapshots without changing a running bake or its cache."""
import argparse
import gzip
import json
import math
import struct
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import manta
import numpy as np
import openvdb

HEADER=struct.Struct("<4s6i256sQ")
MARKER=np.dtype([("xyz","<f4",3),("flag","<i4")])


def points(cache,temp,center):
    meta=next(grid.metadata for grid in openvdb.readAllGridMetadata(str(cache)) if grid.name=="particles")
    dims=meta["file_base_resolution"]
    cell=meta["file_voxel_size"]
    solver=manta.Solver(name="Snapshot",gridSize=manta.vec3(*dims),dim=3)
    markers=solver.create(manta.BasicParticleSystem,name="particles")
    if not manta.load(name=str(cache),objects=[markers],worldSize=cell*max(dims)):
        raise RuntimeError(f"Cannot load particles from {cache}")
    if not markers.save(str(temp)):
        raise RuntimeError("Cannot serialize particle markers")
    with gzip.open(temp,"rb") as stream:
        magic,count,x,y,z,kind,stride,_,_=HEADER.unpack(stream.read(HEADER.size))
        values=stream.read()
    if magic!=b"PB02" or (x,y,z)!=dims or kind!=0 or stride!=MARKER.itemsize or len(values)!=stride*count:
        raise ValueError("Unexpected Mantaflow PB02 snapshot format")
    xyz=np.frombuffer(values,dtype=MARKER)["xyz"]
    result=((xyz-np.array(dims)*.5)*cell+center).astype(np.float32)
    if not np.isfinite(result).all():
        raise ValueError("Nonfinite marker position")
    return result,dict(grid=list(dims),cell_m=cell)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("state",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--ages",nargs="+",type=int,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    manifest=json.loads((args.state/"manifest.json").read_text(encoding="utf-8"))
    center=np.mean(manifest["bounds"],axis=0)
    raw=args.output/"raw"
    raw.mkdir(parents=True,exist_ok=True)
    records=[]
    with TemporaryDirectory() as scratch:
        for age in args.ages:
            frame=math.floor(age*manifest["fps"]/1000+.5)+1
            cache=args.state/"cache/data"/f"fluid_data_{frame:04}.vdb"
            if not cache.is_file():
                raise FileNotFoundError(cache)
            cloud,details=points(cache,Path(scratch)/"markers.uni",center)
            if (args.state/"raw"/f"{frame:04}.npy").is_file():
                np.testing.assert_allclose(cloud,np.load(args.state/"raw"/f"{frame:04}.npy"),rtol=0,atol=2e-6)
            np.save(raw/f"{frame:04}.npy",cloud)
            records.append(dict(age=age,markers=len(cloud),minimum=cloud.min(0).tolist(),maximum=cloud.max(0).tolist(),**details))
    manifest.update({"sampled_from":str(args.state),"snapshots":records})
    (args.output/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")


if __name__=="__main__":
    main()
