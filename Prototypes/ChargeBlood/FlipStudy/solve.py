"""Controlled Mantaflow bake and same-state mesh reconstruction for the Charge study."""
import argparse
import hashlib
import json
import math
import struct
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Fluid"))
from bake import FPS, activate, ellipsoid, get_frame

DOMAIN = ((-0.65,-1.40,-1.42),(3.90,1.40,1.02))
WIDE = ((-0.85,-1.70,-1.62),(5.55,1.70,1.22))
MESH_PRESETS = {
    "base": (1.30,2,1),
    "radius": (0.95,2,1),
    "upscale": (1.30,3,1),
    "unsmoothed": (1.30,2,0),
    "thin": (1.10,2,0),
}
# The same three irregular lamellae are used in the velocity and spacing controls.
SOURCES = [
    ((-.045,-.135,.020),(.30,.147,.032),(8.3,-1.62,1.15),-.32),
    ((-.118, .065,.048),(.34,.176,.038),(8.6, .57,1.75), .26),
    ((-.130, .204,.031),(.28,.143,.026),(7.9, 1.99,.72), .64),
]


def source_meshes(args):
    emitted=[]
    for i,(center,radii,velocity,roll) in enumerate(SOURCES):
        x,y,z=center
        if args.separated:
            y+=.17*(i-1)
        jet=ellipsoid(f"Liquid lamella {i+1}",(x,y,z),radii,roll,513+137*i)
        # Rim and centerline variation are part of the initial liquid volume.
        # Every subsequent vertex comes from the solved free surface.
        for vertex in jet.data.vertices:
            pos=vertex.co
            local_x=pos.x/radii[0]
            local_y=pos.y/radii[1]
            pos.z+=.019*math.sin(local_x*3.1+local_y*.72+i*.7)
            pos.z+=.011*math.sin(7*local_y-2.3*local_x+i*.9)
            pos.y*=1+.10*math.sin(6*local_x+i*.6)
        modifier=jet.modifiers.new("Initial liquid volume","FLUID")
        modifier.fluid_type="FLOW"
        flow=modifier.flow_settings
        flow.flow_type="LIQUID"
        flow.flow_behavior="GEOMETRY"
        flow.surface_distance=0
        flow.use_initial_velocity=True
        mean=(8.27,.313,1.207)
        vx,vy,vz=(mean[j]+args.gradient*(value-mean[j]) for j,value in enumerate(velocity))
        flow.velocity_coord=(vx+args.stretch*(1-i),vy,vz)
        jet.hide_render=True
        jet.display_type="WIRE"
        emitted.append({"center":(x,y,z),"radii":radii,"velocity":tuple(flow.velocity_coord)})
    if args.deflector:
        for index,(position,radii,angle) in enumerate((
                ((.36,-.13,.046),(.057,.049,.068),-.47),
                ((.44,.038,.09),(.052,.041,.058),.29),
                ((.51,.211,.055),(.051,.045,.065),-.33))):
            collider=ellipsoid(f"Oblique deflector {index+1}",position,radii,.25,420+index)
            collider.rotation_euler=(0,-.34,angle)
            collider.modifiers.new("Liquid deflector","FLUID").fluid_type="EFFECTOR"
            collider.hide_render=True
            collider.display_type="WIRE"
    return emitted


def setup(folder,args):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.fps=FPS
    scene.frame_start,scene.frame_end=1,args.frames
    scene.gravity=(0,0,-9.81)
    emitted=source_meshes(args)
    bounds=WIDE if args.wide else DOMAIN
    minimum,maximum=map(Vector,bounds)
    lengths=maximum-minimum
    bpy.ops.mesh.primitive_cube_add(size=2,location=(minimum+maximum)*.5)
    domain=bpy.context.object
    domain.name="Charge FLIP domain"
    domain.scale=lengths*.5
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    modifier=domain.modifiers.new("Charge Mantaflow","FLUID")
    modifier.fluid_type="DOMAIN"
    settings=modifier.domain_settings
    settings.domain_type="LIQUID"
    settings.resolution_max=args.resolution
    settings.simulation_method="FLIP"
    settings.flip_ratio=.97
    settings.timesteps_min=2
    settings.timesteps_max=24
    settings.cfl_condition=1.6
    for bound in ("front","back","left","right","bottom","top"):
        setattr(settings,"use_collision_border_"+bound,False)
    settings.use_diffusion=True
    settings.use_viscosity=False
    settings.viscosity_base=args.viscosity
    settings.viscosity_exponent=args.exponent
    settings.surface_tension=args.tension
    if not settings.use_flip_particles:
        settings.use_flip_particles=True
    settings.use_spray_particles=True
    settings.sndparticle_life_min=.075
    settings.sndparticle_life_max=.30
    settings.particle_randomness=.29
    settings.particle_radius=args.particle_radius
    settings.use_mesh=True
    settings.mesh_scale=2
    settings.mesh_particle_radius=1.3
    settings.cache_type="MODULAR"
    settings.cache_frame_start=1
    settings.cache_frame_end=args.frames
    settings.cache_directory=str(folder/"cache")
    settings.cache_resumable=True
    settings.export_manta_script=True
    scene.frame_set(1)
    activate(domain)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/"Charge FLIP.blend"))
    submitted_viscosity=settings.viscosity_base*10**(-settings.viscosity_exponent)
    payload=dict(blender=bpy.app.version_string, fps=FPS, frames=args.frames,
                 lengths=list(lengths), bounds=bounds, resolution=args.resolution,
                 cell_m=max(lengths)/args.resolution,
                 authored_center_thickness_m=[2*record["radii"][2] for record in emitted],
                 viscosity=submitted_viscosity, viscosity_solver=float(f"{submitted_viscosity:.6f}"),
                 tension=settings.surface_tension, gradient=args.gradient, stretch=args.stretch,
                 particle_radius=settings.particle_radius, sources=emitted,
                 deflector=args.deflector, separated=args.separated)
    (folder/"manifest.json").write_text(json.dumps(payload,indent=2),encoding="utf-8")
    print("BAKE START "+json.dumps(payload),flush=True)
    return domain


def raw_particles(domain,frame):
    bpy.context.scene.frame_set(frame)
    evaluated=domain.evaluated_get(bpy.context.evaluated_depsgraph_get())
    systems=[system for system in evaluated.particle_systems if system.settings.type in ("FLUID","FLIP")]
    if len(systems)!=1:
        raise RuntimeError(f"Expected FLIP marker system, got {[system.settings.type for system in evaluated.particle_systems]}")
    particles=systems[0].particles
    position=np.empty((len(particles),3),dtype=np.float32)
    particles.foreach_get("location",position.ravel())
    return position


def export_raw(folder,domain,args):
    out=folder/"raw"
    out.mkdir(exist_ok=True)
    for frame in range(1,args.frames+1):
        particles=raw_particles(domain,frame)
        if not len(particles) or not np.isfinite(particles).all():
            raise RuntimeError(f"Bad primary particle frame {frame}: {len(particles)}")
        np.save(out/f"{frame:04}.npy",particles)
        if frame==1 or frame==args.frames or frame%8==0:
            print(f"PRIMARY {frame} {len(particles)} {particles.min(0)} {particles.max(0)}",flush=True)


def require_operator(operator):
    result=operator()
    if "FINISHED" not in result:
        raise RuntimeError(f"{operator} returned {result}")


def render_mesh_cache(folder,domain,args):
    settings=domain.modifiers[0].domain_settings
    radius,upscale,smoothing=MESH_PRESETS[args.mesh]
    settings.mesh_particle_radius=radius
    settings.mesh_scale=upscale
    settings.mesh_smoothen_pos=smoothing
    settings.mesh_smoothen_neg=smoothing
    activate(domain)
    bpy.context.scene.frame_set(1)
    require_operator(bpy.ops.fluid.bake_mesh)
    out=folder/args.mesh
    out.mkdir(exist_ok=True)
    manifest=[]
    for frame in range(1,args.frames+1):
        points,faces,spray=get_frame(domain,frame)
        positions=np.asarray(points,dtype="<f4").reshape(-1,6)
        triangles=np.asarray(faces,dtype="<u4").reshape(-1,3)[:,[0,2,1]]
        droplets=np.asarray(spray,dtype="<f4").reshape(-1,4)
        with (out/f"{frame:04}.flm").open("wb") as output:
            output.write(struct.pack("<4sIII",b"FLM1",len(positions),len(triangles),len(droplets)))
            output.write(positions.tobytes())
            output.write(triangles.tobytes())
            output.write(droplets.tobytes())
        manifest.append((frame,len(positions),len(triangles),len(droplets)))
    if not any(item[2] for item in manifest):
        raise RuntimeError("No surface exported")
    (out/"mesh.json").write_text(json.dumps(dict(radius=radius,upscale=upscale,smoothing=smoothing,frames=manifest)),encoding="utf-8")
    print("MESH EXPORTED",args.mesh,manifest[0],manifest[-1],flush=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("directory",type=Path)
    parser.add_argument("--resolution",type=int,default=256)
    parser.add_argument("--frames",type=int,default=73)
    parser.add_argument("--gradient",type=float,default=1.0)
    parser.add_argument("--stretch",type=float,default=0.0)
    parser.add_argument("--particle-radius",type=float,default=1.0)
    parser.add_argument("--tension",type=float,default=.08)
    parser.add_argument("--viscosity",type=float,default=3)
    parser.add_argument("--exponent",type=int,default=6)
    parser.add_argument("--separated",action="store_true")
    parser.add_argument("--wide",action="store_true")
    parser.add_argument("--deflector",action="store_true")
    parser.add_argument("--mesh",choices=MESH_PRESETS)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    started=time.perf_counter()
    folder=args.directory.resolve()
    folder.mkdir(parents=True,exist_ok=True)
    blend=folder/"Solved.blend"
    if args.mesh:
        bpy.ops.wm.open_mainfile(filepath=str(blend))
        domain=bpy.data.objects["Charge FLIP domain"]
        cached_inputs=sorted((folder/"cache"/"data").glob("*"))
        if len(cached_inputs)!=args.frames:
            raise RuntimeError("Fluid cache is incomplete")

        def digest():
            result=hashlib.sha256()
            for path in cached_inputs:
                with path.open("rb") as item:
                    result.update(hashlib.file_digest(item,"sha256").digest())
            return result.hexdigest()

        before=digest()
        render_mesh_cache(folder,domain,args)
        after=digest()
        if before!=after:
            raise RuntimeError("Mesh operation changed the primary simulation cache")
        (folder/args.mesh/"input-sha256.txt").write_text(after+"\n",encoding="ascii")
    else:
        if blend.exists():
            raise FileExistsError(blend)
        domain=setup(folder,args)
        require_operator(bpy.ops.fluid.bake_data)
        require_operator(bpy.ops.fluid.bake_particles)
        bpy.ops.wm.save_as_mainfile(filepath=str(blend))
        export_raw(folder,domain,args)
    print(f"COMPLETE {time.perf_counter()-started:.1f}s",flush=True)


if __name__=="__main__":
    main()
