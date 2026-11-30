"""Cycles material controls on identical solved geometry, camera and lights."""
import argparse
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('run', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    shared = Path(__file__).resolve().parents[1] / 'Fluid' / 'render.py'
    spec = importlib.util.spec_from_file_location('fluid_studio', shared)
    studio = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(studio)
    load = studio.read_frame
    studio.read_frame = lambda path: load(path.with_name({'0030.flm':'0082.flm'}.get(path.name, path.name)))
    make_material = studio.surface_material

    def liquid(transmit):
        material = make_material(transmit)
        nodes = material.node_tree.nodes
        shader = nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = (.125, .0038, .0072, 1)
        shader.inputs["Roughness"].default_value = .33
        shader.inputs["IOR"].default_value = 1.35
        shader.inputs["Specular IOR Level"].default_value = .31
        shader.inputs["Transmission Weight"].default_value = .57 if transmit else 0
        if transmit:
            absorber = next(node for node in nodes if node.type == 'VOLUME_ABSORPTION')
            absorber.inputs["Color"].default_value = (.67, .018, .024, 1)
            absorber.inputs["Density"].default_value = 72
        return material

    options = SimpleNamespace(frames=args.run/'frames', output=args.output, ages=[70,105,147], materials=['opaque'],
                              side=False, scale=.90, wide=False)
    studio.render(options)
    for ms in options.ages:
        (args.output / f'{ms:03}-opaque.png').replace(args.output / f'{ms:03}-stock.png')
    studio.surface_material = liquid
    options.materials = ['opaque', 'transmission']
    studio.render(options)


if __name__ == '__main__':
    main()
