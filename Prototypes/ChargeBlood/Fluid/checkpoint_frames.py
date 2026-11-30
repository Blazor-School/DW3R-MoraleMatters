"""Bake the preserved Lua procedural benchmark to the same review frame format."""
import argparse
import struct
from pathlib import Path

from lupa.lua54 import LuaRuntime


def export(root,geometry,output,frames):
    lua=LuaRuntime()
    modules=lua.eval("function(path) return dofile(path) end")
    generator=modules(root.as_posix()).new(modules(geometry.as_posix()),513)
    output.mkdir(parents=True,exist_ok=True)
    for frame in range(1,frames+1):
        mesh,_=generator((frame-1)/200)
        sections=list(mesh.values())
        vertices=sum(len(section.vertices) for section in sections)
        triangles=sum(len(section.triangles)//3 for section in sections)
        with (output/f"{frame:04}.flm").open("wb") as asset:
            asset.write(struct.pack("<4sIII",b"FLM1",vertices,triangles,0))
            for section in sections:
                for index,point in section.vertices.items():
                    normal=section.normals[index]
                    asset.write(struct.pack("<6f",point.X,point.Y,point.Z,normal.X,normal.Y,normal.Z))
            base=0
            for section in sections:
                asset.writelines(struct.pack("<I",base+index) for index in section.triangles.values())
                base+=len(section.vertices)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("procedural",type=Path)
    parser.add_argument("geometry",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--frames",type=int,default=83)
    args=parser.parse_args()
    export(args.procedural,args.geometry,args.output,args.frames)
