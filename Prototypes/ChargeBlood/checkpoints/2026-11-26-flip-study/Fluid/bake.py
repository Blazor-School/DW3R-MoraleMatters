"""Bake a 3-D Mantaflow FLIP Charge burst and export changing-topology frames."""
import argparse
import json
import math
import random
import struct
import sys
from pathlib import Path

import bpy
from mathutils import Vector

FPS = 200
DROP_MIN_M = 0.0027
DROP_MAX_M = 0.011
OPTIONS = {
    "shear": {
        "tension": 0.14, "viscosity": 3, "gravity": -9.81, "deflector": False,
        "jets": [
            ((-0.05, 0.000, 0.000), (0.26, 0.135, 0.078), (16.5, 0.0, 0.4), 0.14),
            ((-0.01, 0.093, 0.066), (0.25, 0.108, 0.061), (19.5, 3.7, 4.1), 0.62),
            ((-0.08,-0.101, 0.022), (0.22, 0.103, 0.068), (18.4,-4.4, 0.5), -0.54),
            ((-0.09, 0.023,-0.056), (0.23, 0.115, 0.058), (14.8, 1.0,-3.3), -0.61),
            (( 0.02,-0.040, 0.105), (0.18, 0.066, 0.051), (21.8,-0.7, 4.6), 0.46),
        ],
    },
    "lamella": {
        "tension": 0.08, "viscosity": 3, "gravity": -9.81, "deflector": False,
        "mesh_radius": 1.30, "domain_half_x": 3.20,
        "jets": [
            ((-0.10, -0.086, 0.025), (0.23,0.176,0.040), (13.7,-3.0, 2.9),-0.75),
            ((-0.19,  0.044,-0.01),  (0.26,0.160,0.047), (16.7, 5.1,-0.7), 0.55),
            ((-0.02, -0.021, 0.076), (0.18,0.092,0.036), (21.2,-0.8, 3.1), 1.05),
            ((-0.21, -0.079,-0.082), (0.20,0.104,0.031), (10.9,-3.9,-2.3),-1.21),
            ((-0.26,  0.108, 0.017), (0.15,0.081,0.038), ( 8.3, 2.0, 0.4), 0.27),
            (( 0.00,  0.007,-0.015), (0.10,0.066,0.051), (18.6, 2.6, 1.1), 0.00),
        ],
    },
    "deflect": {
        "tension": 0.42, "viscosity": 4, "gravity": -9.81, "deflector": True,
        "jets": [
            ((-0.22, -0.086,-0.028),(0.235,0.110,0.091),(19.9, 0.6,1.9), 0.10),
            ((-0.29,  0.074, 0.062),(0.230,0.093,0.068),(21.6, 1.9,1.2), 0.45),
            ((-0.18,  0.134,-0.044),(0.195,0.087,0.062),(16.7, 3.8,-1.9),-0.55),
        ],
    },
}

def activate(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

def ellipsoid(name, center, radii, roll, seed):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, location=center)
    obj = bpy.context.object
    obj.name = name
    rng = random.Random(seed)
    phase = rng.random() * math.tau
    sine, cosine = math.sin(roll), math.cos(roll)
    for vertex in obj.data.vertices:
        x,y,z = vertex.co
        perturb = 1 + 0.083*math.sin(y*6 + phase)*math.cos(x*5 + z*4) + 0.053*math.sin(z*8 + x*2)
        x,y,z = x*radii[0]*perturb,y*radii[1]*perturb,z*radii[2]*perturb
        vertex.co = (x, y*cosine-z*sine, y*sine+z*cosine)
    return obj

def setup(folder, variant, resolution, end_frame):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    stage = OPTIONS[variant]
    scene.render.fps = FPS
    scene.frame_start, scene.frame_end = 1, end_frame
    scene.gravity = (0,0,stage["gravity"])
    for index, (center,radii,velocity,roll) in enumerate(stage["jets"], 1):
        jet = ellipsoid(f"Initial liquid volume {index}", center, radii, roll, index*513)
        flow = jet.modifiers.new("FLIP initial condition", "FLUID")
        flow.fluid_type = "FLOW"
        config = flow.flow_settings
        config.flow_type = "LIQUID"
        config.flow_behavior = "GEOMETRY"
        config.surface_distance = 0.0
        config.use_initial_velocity = True
        config.velocity_coord = velocity
        jet.hide_render = True
        jet.display_type = 'WIRE'

    if stage["deflector"]:
        blade = ellipsoid("Oblique impact deflector", (0.25,0.006,0.034), (0.077,0.133,0.151), 0.23, 128)
        blade.rotation_euler = (0,-0.52,0.28)
        collider = blade.modifiers.new("Liquid impact", "FLUID")
        collider.fluid_type = 'EFFECTOR'
        blade.hide_render = True
        blade.display_type = 'WIRE'

    half_x = stage.get("domain_half_x", 2.43)
    bpy.ops.mesh.primitive_cube_add(size=2, location=(half_x-0.60,0,-0.29))
    domain = bpy.context.object
    domain.name = "Charge FLIP domain"
    domain.scale = (half_x,*( (1.55,1.53) if variant == "lamella" else (1.25,1.33) ))
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    modifier = domain.modifiers.new("Mantaflow liquid", 'FLUID')
    modifier.fluid_type = 'DOMAIN'
    settings = modifier.domain_settings
    settings.domain_type = 'LIQUID'
    settings.resolution_max = resolution
    settings.simulation_method = 'FLIP'
    settings.flip_ratio = 0.97
    settings.timesteps_min = 2
    settings.timesteps_max = 14
    settings.cfl_condition = 1.6
    settings.use_collision_border_front = False
    settings.use_collision_border_back = False
    settings.use_collision_border_left = False
    settings.use_collision_border_right = False
    settings.use_collision_border_top = False
    settings.use_collision_border_bottom = False
    settings.use_diffusion = True
    settings.viscosity_base = stage["viscosity"]
    settings.viscosity_exponent = 6
    settings.surface_tension = stage["tension"]
    settings.particle_randomness = 0.29
    settings.use_mesh = True
    settings.mesh_scale = 2
    settings.mesh_particle_radius = stage.get("mesh_radius", 1.60)
    settings.mesh_smoothen_pos = 1
    settings.mesh_smoothen_neg = 1
    settings.use_spray_particles = True
    settings.sndparticle_life_min = 0.075
    settings.sndparticle_life_max = 0.3
    settings.cache_type = 'ALL'
    settings.cache_frame_start = 1
    settings.cache_frame_end = end_frame
    settings.cache_directory = str(folder / "cache")
    settings.cache_resumable = False
    scene.frame_set(1)
    activate(domain)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / "Charge FLIP.blend"))
    print(f"BAKE START variant={variant} resolution={resolution} fps={FPS} frames={end_frame}", flush=True)
    result = bpy.ops.fluid.bake_all()
    print(f"BAKE END {result}", flush=True)
    if 'FINISHED' not in result:
        raise RuntimeError(f"Liquid bake did not finish: {result}")
    return domain

def get_frame(domain, frame):
    bpy.context.scene.frame_set(frame)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = domain.evaluated_get(depsgraph)
    data = evaluated.to_mesh()
    data.calc_loop_triangles()
    matrix = evaluated.matrix_world
    normal_matrix = matrix.to_3x3().inverted().transposed()
    points = []
    for vertex in data.vertices:
        p = (matrix @ vertex.co)*100.0
        n = (normal_matrix @ vertex.normal).normalized()
        if n.length < 0.5:
            n = Vector((0,0,1))
        points.append((*p,*n))
    triangles = [tuple(face.vertices) for face in data.loop_triangles]
    evaluated.to_mesh_clear()

    config = domain.modifiers[0].domain_settings
    if config.use_spray_particles:
        # Fluid secondary particles are generated by Mantaflow. Blender exposes
        # their world positions through the evaluated spray particle system.
        streams = [system for system in evaluated.particle_systems if "SPRAY" in system.settings.type]
    else:
        streams = []
    droplets = []
    for system in streams:
        for index, particle in enumerate(system.particles):
            p = particle.location
            if all(math.isfinite(t) and abs(t) < 6.0 for t in p):
                radius = DROP_MIN_M + (DROP_MAX_M-DROP_MIN_M) * ((index*48271%65521)/65520)**2
                droplets.append((p.x*100,p.y*100,p.z*100,radius*100))
    # Empty liquid caches evaluate to the original eight-vertex bounding box.
    if len(points)==8 and len(triangles)==12:
        points, triangles = [], []
    return points,triangles,droplets

def export(folder, domain, end_frame, variant, resolution):
    output = folder / "frames"
    output.mkdir(exist_ok=True)
    summary = []
    for f in range(1,end_frame+1):
        points,indices,droplets = get_frame(domain,f)
        with (output / f"{f:04}.flm").open("wb") as file:
            file.write(struct.pack("<4sIII",b"FLM1",len(points),len(indices),len(droplets)))
            file.writelines(struct.pack("<6f",*p) for p in points)
            file.writelines(struct.pack("<3I",a,c,b) for a,b,c in indices)
            file.writelines(struct.pack("<4f",*p) for p in droplets)
        bounds = [round(min(p[i] for p in points),2) for i in range(3)]+[round(max(p[i] for p in points),2) for i in range(3)] if points else []
        stats = dict(frame=f,ms=(f-1)*1000/FPS,vertices=len(points),triangles=len(indices),spray=len(droplets),bounds_cm=bounds)
        summary.append(stats)
        print("EXPORT "+json.dumps(stats),flush=True)
    if not any(row["triangles"] for row in summary):
        raise RuntimeError("Mantaflow exported no liquid surfaces")
    payload = dict(backend="Blender Mantaflow FLIP",blender=bpy.app.version_string,variant=variant,resolution=resolution,
                   fps=FPS,parameters=OPTIONS[variant],frames=summary)
    (folder/"manifest.json").write_text(json.dumps(payload,indent=2),encoding="utf-8")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("directory",type=Path)
    parser.add_argument("--variant",choices=OPTIONS,default="shear")
    parser.add_argument("--resolution",type=int,default=144)
    parser.add_argument("--frames",type=int,default=91)
    parser.add_argument("--export-only",action="store_true")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    folder=args.directory.resolve()
    folder.mkdir(parents=True,exist_ok=True)
    if args.export_only:
        bpy.ops.wm.open_mainfile(filepath=str(folder/"Charge FLIP.blend"))
        domain=bpy.data.objects["Charge FLIP domain"]
    else:
        domain=setup(folder,args.variant,args.resolution,args.frames)
    export(folder,domain,args.frames,args.variant,args.resolution)

if __name__=="__main__":
    main()
