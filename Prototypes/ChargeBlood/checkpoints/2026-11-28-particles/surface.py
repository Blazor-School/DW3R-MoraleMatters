"""Reconstruct an anisotropic liquid isosurface from each solved marker cloud."""
import argparse
import json
import struct
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from skimage.measure import marching_cubes
import warp as wp


def frame_id(ms):
    return {147: 82, 193: 83}.get(ms, ms//5 + 1)


def kernels(points, spacing):
    distance, ids = cKDTree(points).query(points, k=42, workers=4)
    offsets = points[ids] - points[:, None, :]
    weights = np.maximum(0, 1 - (distance / (3.6 * spacing))**2)**3
    weights /= weights.sum(1)[:, None]
    shift = (offsets * weights[:, :, None]).sum(1)
    centered = offsets - shift[:, None, :]
    covariance = (centered.transpose(0, 2, 1) * weights[:, None, :]) @ centered
    variance, basis = np.linalg.eigh(covariance)
    radius = np.sqrt(np.maximum(variance, (.35*spacing)**2))
    # Conserve kernel volume during anisotropic stretching. Isolated markers
    # have a spherical kernel. No marker is culled from the reconstruction.
    radius /= np.cbrt(radius.prod(1))[:, None]
    support = spacing * (1.82 + .48 * np.minimum((distance < 3*spacing).sum(1) / 16, 1))
    radius *= support[:, None]
    transform = (basis * (1 / radius[:, None, :])) @ basis.transpose(0, 2, 1)
    return points + .35*shift, transform, radius.max(1)


@wp.kernel
def splat(centers: wp.array[wp.vec3], transforms: wp.array[wp.mat33], radii: wp.array[float],
          origin: wp.vec3, cell: float, field: wp.array3d[float]):
    i = wp.tid()
    center = (centers[i] - origin) / cell
    span = radii[i] / cell
    for x in range(wp.max(0, int(wp.floor(center[0]-span))), wp.min(field.shape[0], int(wp.ceil(center[0]+span))+1)):
        for y in range(wp.max(0, int(wp.floor(center[1]-span))), wp.min(field.shape[1], int(wp.ceil(center[1]+span))+1)):
            for z in range(wp.max(0, int(wp.floor(center[2]-span))), wp.min(field.shape[2], int(wp.ceil(center[2]+span))+1)):
                offset = transforms[i] * ((wp.vec3(float(x), float(y), float(z)) - center) * cell)
                weight = 1.0 - wp.dot(offset, offset)
                if weight > 0.0:
                    wp.atomic_add(field, x, y, z, weight * weight * weight)


def extract(points, spacing, cell):
    center, transform, radius = kernels(points, spacing)
    lower = np.floor((center - radius[:, None]).min(0) / cell).astype(int) - 2
    upper = np.ceil((center + radius[:, None]).max(0) / cell).astype(int) + 2
    shape = tuple(map(int, upper - lower + 1))
    density = wp.zeros(shape, dtype=wp.float32)
    wp.launch(splat, len(points), [wp.array(center, dtype=wp.vec3), wp.array(transform, dtype=wp.mat33),
                                  wp.array(radius, dtype=float), wp.vec3(*(lower*cell)), cell, density])
    vertices, faces, normals, _ = marching_cubes(density.numpy(), level=.57, allow_degenerate=False)
    vertices = (vertices + lower) * cell
    # FLM1 uses clockwise exterior winding. skimage returns outward normals.
    tri = vertices[faces]
    orientation = np.einsum('ij,ij->i', np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0]), normals[faces[:, 0]])
    if np.median(orientation) > 0:
        faces = faces[:, [0, 2, 1]]
    return vertices, faces, normals


def groups(n, edges):
    return connected_components(coo_matrix((np.ones(len(edges), dtype='u1'), edges.T), shape=(n, n)), directed=False)[1]


def measure(points, spacing, vertices, faces):
    pairs = cKDTree(points).query_pairs(2.1 * spacing, output_type="ndarray")
    support = np.bincount(groups(len(points), pairs))
    ids = groups(len(vertices), np.vstack((faces[:, :2], faces[:, 1:])))
    # Signed tetrahedral volumes with a shared local origin for precision.
    a, b, c = (vertices - vertices.mean(0))[faces].transpose(1, 0, 2)
    volume = np.abs(np.bincount(ids[faces[:, 0]], weights=np.einsum('ij,ij->i', a, np.cross(b, c))/6))
    diameter_cm = 100*np.cbrt(6*volume/np.pi)
    return dict(marker_groups=len(support), largest_marker_share=support.max()/len(points),
                surface_components=len(volume), largest_volume_share=volume.max()/volume.sum(),
                enclosed_litres=1000*volume.sum(), under_1cm=int((diameter_cm<1).sum()),
                cm_1_to_3=int(((diameter_cm>=1)&(diameter_cm<3)).sum()),
                cm_3_to_12=int(((diameter_cm>=3)&(diameter_cm<12)).sum()),
                above_12cm=int((diameter_cm>=12).sum()))


def main(args):
    run = json.loads((args.run / 'solve.json').read_text())
    out = args.run / 'frames'
    out.mkdir(exist_ok=True)
    wp.init()
    wp.set_device('cuda:0')
    for ms in args.ages or run['ages_ms']:
        points = np.load(args.run / 'particles' / f'{ms:03}.npy')
        vertices, faces, normals = extract(points, run['spacing'], args.cell)
        assert np.isfinite(vertices).all() and np.allclose(np.linalg.norm(normals, axis=1), 1, atol=.013)
        assert faces.min() >= 0 and faces.max() < len(vertices)
        stats = measure(points, run['spacing'], vertices, faces)
        stats.update(ms=ms, vertices=len(vertices), triangles=len(faces), cell=args.cell)
        (out / f'{ms:03}.json').write_text(json.dumps(stats, indent=2))
        with (out / f'{frame_id(ms):04}.flm').open('wb') as file:
            file.write(struct.pack('<4sIII', b'FLM1', len(vertices), len(faces), 0))
            file.write(np.column_stack((vertices*100, normals)).astype('<f4').tobytes())
            file.write(faces.astype('<u4').tobytes())
        print(ms, len(vertices), stats['surface_components'], stats['largest_volume_share'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('run', type=Path)
    parser.add_argument('--ages', nargs='+', type=int)
    parser.add_argument('--cell', type=float, default=.003)
    main(parser.parse_args())
