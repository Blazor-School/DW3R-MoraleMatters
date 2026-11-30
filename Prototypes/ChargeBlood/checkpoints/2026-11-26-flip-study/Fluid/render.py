"""Render baked FLIP surfaces with two materials under the same lighting."""
import argparse
import math
import struct
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def point_at(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat("-Z", "Y").to_euler()


def surface_material(transmission):
    material = bpy.data.materials.new("Absorbing liquid" if transmission else "Opaque finish")
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.083, 0.0045, 0.006, 1)
    bsdf.inputs["Roughness"].default_value = 0.52
    if transmission:
        bsdf.inputs["Base Color"].default_value = (0.17, 0.026, 0.036, 1)
        bsdf.inputs["IOR"].default_value = 1.36
        bsdf.inputs["Roughness"].default_value = 0.34
        bsdf.inputs["Transmission Weight"].default_value = 0.63
        absorber = material.node_tree.nodes.new("ShaderNodeVolumeAbsorption")
        absorber.inputs["Color"].default_value = (0.72, 0.025, 0.042, 1)
        absorber.inputs["Density"].default_value = 19.0
        material.node_tree.links.new(absorber.outputs["Volume"], material.node_tree.nodes.get("Material Output").inputs["Volume"])
    return material


def read_frame(path):
    binary = path.read_bytes()
    magic, vertices, triangles, drops = struct.unpack_from("<4sIII", binary)
    if magic != b"FLM1" or len(binary) != 16 + vertices*24 + triangles*12 + drops*16:
        raise ValueError(f"Invalid frame {path}")
    points = [(x*.01,y*.01,z*.01) for x,y,z,*_ in struct.iter_unpack("<6f",binary[16:16+vertices*24])]
    at = 16 + vertices*24
    faces = [(a,c,b) for a,b,c in struct.iter_unpack("<III", binary[at:at+triangles*12])]
    at += triangles*12
    offsets = [(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)]
    drop_faces = [(0,2,4),(2,1,4),(1,3,4),(3,0,4),(2,0,5),(1,2,5),(3,1,5),(0,3,5)]
    for x,y,z,r in struct.iter_unpack("<4f",binary[at:]):
        start = len(points)
        points.extend(((x+a*r)*.01,(y+b*r)*.01,(z+c*r)*.01) for a,b,c in offsets)
        faces.extend((start+a,start+b,start+c) for a,b,c in drop_faces)
    return points,faces


def render(args):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    cycles = bpy.context.preferences.addons.get("cycles")
    if cycles:
        try:
            settings = cycles.preferences
            settings.compute_device_type = "OPTIX"
            for device in settings.devices:
                device.use = device.type == "OPTIX"
            if not any(device.use for device in settings.devices):
                settings.refresh_devices()
                for device in settings.devices:
                    device.use = device.type == "OPTIX"
            if any(device.use for device in settings.devices):
                scene.cycles.device = "GPU"
        except (RuntimeError, TypeError):
            pass
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("Studio fill")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes.get("Background").inputs["Color"].default_value = (0.29,0.34,0.40,1)
    world.node_tree.nodes.get("Background").inputs["Strength"].default_value = .45

    for name, position, power, size in (
            ("Soft key",(1.05,-2.0,3.0),460,2.8),
            ("Glancing rim",(2.5,1.25,1.9),630,1.7),
            ("Low bounce",(-.5,-1.4,.4),65,2.2)):
        data = bpy.data.lights.new(name, "AREA")
        data.energy,data.shape,data.size = power,"DISK",size
        light = bpy.data.objects.new(name,data)
        scene.collection.objects.link(light)
        light.location = position
        point_at(light,(1.5,0,.1))

    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.83))
    floor = bpy.context.object
    floor.name = "Neutral studio surface"
    floor_material = bpy.data.materials.new("Muted slate")
    floor_material.diffuse_color = (.12,.15,.16,1)
    floor.data.materials.append(floor_material)

    camera = bpy.data.objects.new("Matched controls camera",bpy.data.cameras.new("Matched controls camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 5.0 if args.wide else 3.5
    focus = (1.72,0,.12) if args.wide else (1.40,0,.16)
    camera.location = (3.25,-4.35,1.13) if args.side else (focus[0],-4.6,1.0)
    point_at(camera,focus)
    materials = {name:surface_material(name=="transmission") for name in args.materials}
    args.output.mkdir(parents=True,exist_ok=True)
    for age in args.ages:
        frame = math.floor(age/5+.5)+1
        points,faces = read_frame(args.frames/f"{frame:04}.flm")
        mesh = bpy.data.meshes.new("Solver liquid")
        mesh.from_pydata([(x*args.scale,y*args.scale,z*args.scale) for x,y,z in points],[],faces)
        mesh.update()
        mesh.polygons.foreach_set("use_smooth",[True]*len(mesh.polygons))
        obj = bpy.data.objects.new("Solver liquid",mesh)
        scene.collection.objects.link(obj)
        for name,material in materials.items():
            mesh.materials.clear()
            mesh.materials.append(material)
            scene.render.filepath = str((args.output/f"{age:03}-{name}.png").resolve())
            bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(obj,do_unlink=True)
        bpy.data.meshes.remove(mesh)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("frames",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--ages",type=int,nargs="+",default=[70,105,147])
    parser.add_argument("--materials",choices=("opaque","transmission"),nargs="+",default=["opaque","transmission"])
    parser.add_argument("--scale",type=float,default=1.0)
    parser.add_argument("--wide",action="store_true")
    parser.add_argument("--side",action="store_true")
    render(parser.parse_args(sys.argv[sys.argv.index("--")+1:]))
