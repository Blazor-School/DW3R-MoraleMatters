"""Blender Cycles. Render the same impact crop under fixed studio illumination."""
import bpy
import numpy as np
from mathutils import Vector
from pathlib import Path


ROOT=Path("build/ChargeBloodContinuous").resolve()
OUT=ROOT/"Review/Continuous/Studio";OUT.mkdir(exist_ok=True)


def material(name,color,roughness):
    m=bpy.data.materials.new(name);m.use_nodes=True
    node=m.node_tree.nodes.get("Principled BSDF")
    node.inputs["Base Color"].default_value=(*color,1)
    node.inputs["Roughness"].default_value=roughness
    return m,node


def look(obj,target):
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()


def area(name,at,aim,power,size,color):
    lamp=bpy.data.lights.new(name,"AREA");lamp.energy=power;lamp.shape="DISK";lamp.size=size;lamp.color=color
    if name=='Window':lamp.shape='RECTANGLE';lamp.size=size;lamp.size_y=.42
    obj=bpy.data.objects.new(name,lamp);bpy.context.collection.objects.link(obj);obj.location=at;look(obj,aim)


def geometry(label,v,f,m):
    me=bpy.data.meshes.new(label);me.vertices.add(len(v));me.vertices.foreach_set("co",np.ascontiguousarray(v,"f4").ravel())
    me.loops.add(f.size);me.loops.foreach_set("vertex_index",np.ascontiguousarray(f,"i4").ravel())
    me.polygons.add(len(f));me.polygons.foreach_set("loop_start",np.arange(0,f.size,3,dtype="i4"));me.update(calc_edges=True)
    me.polygons.foreach_set("use_smooth",np.ones(len(f),bool))
    obj=bpy.data.objects.new(label,me);bpy.context.collection.objects.link(obj);me.materials.append(m)
    return me


bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene;scene.render.engine="CYCLES";scene.cycles.samples=48;scene.cycles.use_denoising=True
prefs=bpy.context.preferences.addons["cycles"].preferences
try:
    prefs.compute_device_type="OPTIX";prefs.get_devices()
    for device in prefs.devices:device.use=device.type=="OPTIX"
    if any(d.use for d in prefs.devices):scene.cycles.device="GPU"
except TypeError:pass
scene.render.resolution_x=1440;scene.render.resolution_y=880;scene.render.resolution_percentage=100
scene.world=bpy.data.worlds.new("Studio");scene.world.use_nodes=True
scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.54,.60,.69,1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value=.36
scene.view_settings.view_transform="AgX"
bpy.ops.mesh.primitive_plane_add(size=200)
bed=bpy.context.object;m,bs=material("Fine-grained stone",(.28,.26,.22),.80);bed.data.materials.append(m)
nodes=m.node_tree.nodes;link=m.node_tree.links.new
coord=nodes.new("ShaderNodeNewGeometry");noise=nodes.new("ShaderNodeTexNoise");noise.inputs["Scale"].default_value=9
noise.inputs["Detail"].default_value=5;link(coord.outputs["Position"],noise.inputs["Vector"])
ramp=nodes.new("ShaderNodeValToRGB");ramp.color_ramp.elements[0].color=(.065,.062,.049,1);ramp.color_ramp.elements[1].color=(.285,.255,.216,1)
link(noise.outputs["Fac"],ramp.inputs[0]);link(ramp.outputs[0],bs.inputs["Base Color"])
fine=nodes.new("ShaderNodeTexNoise");fine.inputs["Scale"].default_value=480;link(coord.outputs["Position"],fine.inputs["Vector"])
bump=nodes.new("ShaderNodeBump");bump.inputs["Strength"].default_value=.21;bump.inputs["Distance"].default_value=.0008
link(fine.outputs["Fac"],bump.inputs["Height"]);link(bump.outputs["Normal"],bs.inputs["Normal"])
aim=(1.83,-.28,.11)
bpy.ops.object.camera_add(location=(.95,-2.8,1.26))
camera=bpy.context.object;look(camera,aim);camera.data.lens=46;scene.camera=camera
area("Window",(1.5,3.2,2.4),aim,76,3.1,(.89,.94,1))
area("Soft key",(-1.5,-1.9,4.6),aim,255,2.5,(1,.86,.72))
area("Rim",(5,1.0,1.3),aim,87,1.1,(1,.97,.92))
for file in sorted((ROOT/"StudioGeometry").glob("*.npz")):
    data=np.load(file);blood="blood" in file.stem
    liquid,bs=material("Blood" if blood else "Water",(.115,.0028,.0055) if blood else (.84,.94,.97),.225 if blood else .115)
    bs.inputs["Transmission Weight"].default_value=.41 if blood else .93
    bs.inputs["IOR"].default_value=1.35 if blood else 1.333
    bs.inputs["Specular IOR Level"].default_value=.29 if blood else .5
    nodes=liquid.node_tree.nodes;link=liquid.node_tree.links.new
    absorber=nodes.new("ShaderNodeVolumeAbsorption");absorber.inputs["Color"].default_value=(.68,.015,.026,1) if blood else (.70,.89,.94,1)
    absorber.inputs["Density"].default_value=155 if blood else 6
    link(absorber.outputs[0],nodes["Material Output"].inputs["Volume"])
    film=geometry("Film",data["film"],data["film_faces"],liquid)
    if blood:
        film_material=liquid.copy()
        film.materials[0]=film_material
        dye=film.color_attributes.new(name="PathColor",type="FLOAT_COLOR",domain="POINT")
        thickness=data["depth"]
        t=np.exp(-thickness[:,None]*np.array([820,4100,3100]))
        tint=np.array([.092,.0018,.004])+(np.array([.37,.055,.045])-np.array([.092,.0018,.004]))*t
        dye.data.foreach_set("color",np.column_stack((tint,np.ones(len(tint)))).astype("f4").ravel())
        attr=film_material.node_tree.nodes.new("ShaderNodeVertexColor");attr.layer_name="PathColor"
        film_material.node_tree.links.new(attr.outputs["Color"],film_material.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    if "air" in data:geometry("Air",data["air"],data["air_faces"],liquid)
    scene.render.filepath=str(OUT/(file.stem+".png"));bpy.ops.render.render(write_still=True)
    for obj in list(bpy.data.objects):
        if obj.name in ("Film","Air"):
            mesh=obj.data;bpy.data.objects.remove(obj,do_unlink=True);bpy.data.meshes.remove(mesh)
