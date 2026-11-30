"""Render matched surface and raw primary-marker views from baked simulation states."""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"Fluid"))
from render import point_at, surface_material
sys.path.insert(0,str(Path(__file__).resolve().parent))
from measure import load_flm


def studio(view,extent,focus,samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.engine="CYCLES"
    scene.cycles.samples=samples
    scene.cycles.use_denoising=True
    scene.render.resolution_x=1360
    scene.render.resolution_y=768
    scene.render.resolution_percentage=100
    scene.view_settings.view_transform="AgX"
    plugin=bpy.context.preferences.addons.get("cycles")
    if plugin:
        try:
            plugin.preferences.compute_device_type="OPTIX"
            plugin.preferences.refresh_devices()
            for device in plugin.preferences.devices:
                device.use=device.type=="OPTIX"
            if any(device.use for device in plugin.preferences.devices):
                scene.cycles.device="GPU"
        except (RuntimeError,TypeError):
            pass
    scene.world=bpy.data.worlds.new("Slate studio")
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value=(.18,.23,.29,1)
    bg.inputs["Strength"].default_value=.50
    for name,loc,energy,size in (
            ("Softbox",(.2,-2.5,3.1),290,3.0),
            ("Rim",(2.3,2.0,1.6),360,1.8),
            ("Fill",(-1.6,-2.5,.1),60,2.0)):
        light=bpy.data.lights.new(name,"AREA")
        light.energy,light.size=energy,size
        obj=bpy.data.objects.new(name,light)
        scene.collection.objects.link(obj)
        obj.location=loc
        point_at(obj,(focus,0,.05))
    camera=bpy.data.objects.new("Fixed review camera",bpy.data.cameras.new("Fixed review camera"))
    scene.collection.objects.link(camera)
    scene.camera=camera
    camera.data.type="ORTHO"
    camera.data.ortho_scale=extent
    camera.location=(focus+1.95, -3.4, 2.3) if view=="secondary" else (focus+.02,-4.2,1.5)
    point_at(camera,(focus,0,-.02))
    return scene


def markers_object(scene,points,radius):
    mesh=bpy.data.meshes.new("Primary FLIP marker positions")
    mesh.from_pydata(points.tolist(),[],[])
    obj=bpy.data.objects.new("Primary FLIP markers",mesh)
    scene.collection.objects.link(obj)
    nodes=bpy.data.node_groups.new("Primary markers display geometry","GeometryNodeTree")
    nodes.interface.new_socket(name="Geometry",in_out="INPUT",socket_type="NodeSocketGeometry")
    nodes.interface.new_socket(name="Geometry",in_out="OUTPUT",socket_type="NodeSocketGeometry")
    n=nodes.nodes
    link=nodes.links.new
    entry=n.new("NodeGroupInput")
    exit=n.new("NodeGroupOutput")
    sphere=n.new("GeometryNodeMeshIcoSphere")
    sphere.inputs["Radius"].default_value=radius
    sphere.inputs["Subdivisions"].default_value=1
    finish=n.new("GeometryNodeSetMaterial")
    mat=bpy.data.materials.new("Primary markers diagnostic")
    mat.diffuse_color=(.54,.19,.10,1)
    finish.inputs["Material"].default_value=mat
    copies=n.new("GeometryNodeInstanceOnPoints")
    link(entry.outputs["Geometry"],copies.inputs["Points"])
    link(sphere.outputs["Mesh"],finish.inputs["Geometry"])
    link(finish.outputs["Geometry"],copies.inputs["Instance"])
    link(copies.outputs["Instances"],exit.inputs["Geometry"])
    obj.modifiers.new("Draw marker glyphs","NODES").node_group=nodes
    return obj,nodes,mat


def render(args):
    scene=studio(args.view,args.extent,args.focus,args.samples)
    material=surface_material(False)
    scales={"PreviousFLIP":args.previous_scale}
    scales.update({label:float(value) for label,value in (item.split("=",1) for item in args.scale)})
    args.output.mkdir(parents=True,exist_ok=True)
    for age in args.ages:
        frame=math.floor(age/5+.5)+1
        for label,source in (item.split("=",1) for item in args.sources):
            folder=Path(source)
            scale=scales.get(label,1.0)
            png=args.output/f"{age:03}-{label}.png"
            if png.is_file():
                continue
            bindings=None
            if label.startswith("Raw"):
                manifest=json.loads((folder.parent/"manifest.json").read_text(encoding="utf-8"))
                point=np.load(folder/f"{frame:04}.npy")
                obj,*bindings=markers_object(scene,point,manifest["cell_m"]*.185)
            else:
                points,faces,_=load_flm(folder/f"{frame:04}.flm")
                mesh=bpy.data.meshes.new("Liquid surface")
                mesh.from_pydata((points*scale).tolist(),[],faces.tolist())
                mesh.polygons.foreach_set("use_smooth",np.ones(len(faces),dtype=bool))
                mesh.materials.append(material)
                obj=bpy.data.objects.new("Liquid surface",mesh)
                scene.collection.objects.link(obj)
            data=obj.data
            scene.render.filepath=str(png.resolve())
            bpy.ops.render.render(write_still=True)
            bpy.data.objects.remove(obj,do_unlink=True)
            bpy.data.meshes.remove(data)
            if bindings:
                group,finish=bindings
                bpy.data.node_groups.remove(group)
                bpy.data.materials.remove(finish)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("sources",nargs="+")
    parser.add_argument("--ages",type=int,nargs="+",default=[40,70,105,145,195,260,350])
    parser.add_argument("--view",choices=("front","secondary"),default="front")
    parser.add_argument("--extent",type=float,default=3.95)
    parser.add_argument("--focus",type=float,default=1.52)
    parser.add_argument("--samples",type=int,default=48)
    parser.add_argument("--previous-scale",type=float,default=.72)
    parser.add_argument("--scale",action="append",default=[],metavar="LABEL=FACTOR")
    render(parser.parse_args(sys.argv[sys.argv.index("--")+1:]))
