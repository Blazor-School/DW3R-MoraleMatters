"""Validate exported FLIP frames and summarize connected liquid components."""
import json
import math
import struct
import sys
from pathlib import Path

KEY_TIMES={40,70,105,145,195,260,400}


def check(directory):
    manifest=json.loads((directory/"manifest.json").read_text(encoding="utf-8"))
    assert manifest["backend"]=="Blender Mantaflow FLIP"
    assert manifest["fps"]==200
    counts=set()
    for record in manifest["frames"]:
        frame=record["frame"]
        data=(directory/"frames"/f"{frame:04}.flm").read_bytes()
        magic, vertices, triangles, drops=struct.unpack_from("<4sIII",data)
        assert magic==b"FLM1" and len(data)==16+vertices*24+triangles*12+drops*16, frame
        assert (vertices,triangles,drops)==tuple(record[k] for k in ("vertices","triangles","spray")), frame
        counts.add((vertices,triangles))
        parent=list(range(vertices))
        points=[]
        vertex_end=16+vertices*24
        triangle_end=vertex_end+triangles*12
        for x,y,z,i,j,k in struct.iter_unpack("<6f",data[16:vertex_end]):
            assert all(math.isfinite(v) for v in (x,y,z,i,j,k)) and abs(i*i+j*j+k*k-1)<.02, frame
            points.append((x,y,z))

        def root(index):
            while parent[index]!=index:
                parent[index]=parent[parent[index]]
                index=parent[index]
            return index

        for a,b,c in struct.iter_unpack("<III",data[vertex_end:triangle_end]):
            assert max(a,b,c)<vertices and len({a,b,c})==3, frame
            parent[root(b)]=root(a)
            parent[root(c)]=root(a)

        for x,y,z,r in struct.iter_unpack("<4f",data[triangle_end:]):
            assert all(math.isfinite(v) for v in (x,y,z,r)) and r>0, frame

        if record["ms"] in KEY_TIMES:
            groups={}
            for index,point in enumerate(points):
                groups.setdefault(root(index),[]).append(point)
            extents=sorted((max(max(values)-min(values) for values in zip(*group)) for group in groups.values()),reverse=True)
            intermediate=sum(2.5 <= extent < 20 for extent in extents)
            print(f"{record['ms']:3.0f} ms: {len(groups)} connected surfaces, {intermediate} with 2.5–20 cm extent, "
                  f"{extents[0] if extents else 0:.1f} cm max, {drops} secondary particles")
    assert len(counts)>1 and any(row["spray"] for row in manifest["frames"])
    print(f"Validated {len(manifest['frames'])} frames from {manifest['variant']}.")


if __name__=="__main__":
    for folder in sys.argv[1:]:
        check(Path(folder))
