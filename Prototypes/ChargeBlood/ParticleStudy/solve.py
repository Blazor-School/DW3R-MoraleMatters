"""Offline three-dimensional position-based liquid. SI positions and velocities."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import map_coordinates
import warp as wp


@wp.func
def density_weight(offset: wp.vec3):
    q = wp.max(0.0, 1.0 - wp.dot(offset, offset) / (2.1 * 2.1))
    return q * q * q


@wp.func
def gradient(offset: wp.vec3):
    # Derivative of the same poly6 kernel used for density, in spacing units.
    q = wp.max(0.0, 1.0 - wp.dot(offset, offset) / (2.1 * 2.1))
    return (-6.0 / (2.1 * 2.1)) * q * q * offset


@wp.kernel
def predict(grid: wp.uint64, pos: wp.array[wp.vec3], vel: wp.array[wp.vec3], predicted: wp.array[wp.vec3],
            rest: float, spacing: float, dt: float, gravity: float, cohesion: float, viscosity: float):
    i = wp.tid()
    impulse = wp.vec3(0.0)
    attraction = wp.vec3(0.0)
    for j in wp.hash_grid_query(grid, pos[i], 2.1 * spacing):
        r = (pos[j] - pos[i]) / spacing
        q = wp.length(r) / 2.1
        if q < 1.0:
            impulse += (vel[j] - vel[i]) * (density_weight(r) / rest)
            # Short-range, symmetric cohesion draws a free surface inwards.
            attraction += r * wp.max(0.0, q - 0.30) * (1.0 - q) * (1.0 - q)
    accel = wp.vec3(0.0, 0.0, gravity) - 1.8 * vel[i] + cohesion * attraction
    predicted[i] = pos[i] + dt * (vel[i] + dt * accel + viscosity * impulse)


@wp.kernel
def multipliers(grid: wp.uint64, pos: wp.array[wp.vec3], lagrange: wp.array[float], rest: float, spacing: float):
    i = wp.tid()
    density = float(0.0)
    squares = float(0.0)
    total = wp.vec3(0.0)
    for j in wp.hash_grid_query(grid, pos[i], 2.1 * spacing):
        offset = (pos[i] - pos[j]) / spacing
        density += density_weight(offset)
        g = gradient(offset) / rest
        total += g
        squares += wp.dot(g, g)
    # The free surface can expand. Cohesion is evaluated separately above.
    lagrange[i] = -wp.max(density / rest - 1.0, 0.0) / (squares + wp.dot(total, total) + 0.015)


@wp.kernel
def project(grid: wp.uint64, pos: wp.array[wp.vec3], lagrange: wp.array[float], corrected: wp.array[wp.vec3],
            rest: float, spacing: float):
    i = wp.tid()
    delta = wp.vec3(0.0)
    for j in wp.hash_grid_query(grid, pos[i], 2.1 * spacing):
        g = gradient((pos[i] - pos[j]) / spacing) / rest
        delta += (lagrange[i] + lagrange[j]) * g
    corrected[i] = pos[i] + spacing * delta


@wp.kernel
def update(pos: wp.array[wp.vec3], vel: wp.array[wp.vec3], corrected: wp.array[wp.vec3], dt: float):
    i = wp.tid()
    vel[i] = (corrected[i] - pos[i]) / dt
    pos[i] = corrected[i]


def emitter(spacing, strain, thickness, strike):
    rng = np.random.default_rng(513)
    axes = [np.arange(-r, r + spacing, spacing) for r in (0.19, 0.085, thickness)]
    lattice = np.array(np.meshgrid(*axes, indexing="ij")).reshape(3, -1).T
    lattice += rng.uniform(-0.13, 0.13, lattice.shape) * spacing
    x, y, z = lattice.T
    mask = (x / 0.19)**2 + (y / 0.085)**2 + (z / thickness)**2 < 1
    x, y, z = lattice[mask].T
    u, w = x / 0.19, y / 0.085
    roll = 0.95 + 0.65 * u + 0.4 * w
    bend = z + 0.020 * (w*w - 0.3) + 0.012 * np.sin(3*u + 2*w)
    positions = np.column_stack((x + 0.19, y*np.cos(roll) - bend*np.sin(roll), y*np.sin(roll) + bend*np.cos(roll)))
    # Pointwise release velocity in a connected volume. No forces reference these
    # material coordinates once the solve starts. The field is spatially smooth.
    def eddies(length):
        coordinates = np.array([x, y, z]) / length + 12
        return map_coordinates(rng.normal(size=(25, 25, 25)), coordinates, order=3, mode="reflect")

    along = 10.7 + 4.9*u + 1.0*w + strain*(1.25*eddies(.058) + .32*eddies(.026))
    fan = 2.8*w + strain*(1.1*eddies(.052) + .25*eddies(.029))
    twist = .72*np.sin(2.2*u - 2*w) + strain*(1.0*eddies(.064) + .20*eddies(.029))
    if strike:
        rng = np.random.default_rng(171)
        along = 10.1 + 5.8*u + 2.0*np.sin(3.4*w + 1.3*u) + strain*(1.15*eddies(.059) + .42*eddies(.03))
        fan = 2.05*w + strain*(.80*eddies(.051) + .20*eddies(.025))
        twist = .82*np.sin(2.7*u - 2*w) + strain*(.83*eddies(.060) + .24*eddies(.031)) - 32*z
    velocity = np.column_stack((along, fan*np.cos(roll) - twist*np.sin(roll), .95 + fan*np.sin(roll) + twist*np.cos(roll)))
    return positions.astype("f4"), velocity.astype("f4")


def run(args):
    raw = args.output / "particles"
    raw.mkdir(parents=True, exist_ok=False)
    initial, velocity = emitter(args.spacing, args.strain, args.thickness, args.strike)
    np.save(args.output / "release-velocity.npy", velocity)
    offsets = np.indices((5, 5, 5)).reshape(3, -1).T - 2
    rest = float((np.maximum(0, 1 - (offsets**2).sum(1)/2.1**2)**3).sum())
    dt = .001 / args.substeps
    wp.init()
    wp.set_device("cuda:0")
    pos, vel = [wp.array(a, dtype=wp.vec3) for a in (initial, velocity)]
    predicted, corrected = wp.empty_like(pos), wp.empty_like(pos)
    lagrange = wp.empty(len(initial), dtype=float)
    grid = wp.HashGrid(128, 64, 64)
    # Equilibrate a jittered sample of a curved volume before assigning the
    # release impulse. Otherwise resolving initial overlaps injects energy.
    for _ in range(40):
        grid.build(pos, 2.1 * args.spacing)
        wp.launch(multipliers, len(initial), [grid.id, pos, lagrange, rest, args.spacing])
        wp.launch(project, len(initial), [grid.id, pos, lagrange, corrected, rest, args.spacing])
        pos, corrected = corrected, pos
    requested = sorted(set(range(0, 401, 5)) | {147, 193})
    meta = dict(backend="Position-based fluids / NVIDIA Warp", units="m, s", count=len(initial), rest_kernel_sum=rest,
                steps_per_ms=args.substeps, iterations=4, strain=args.strain, spacing=args.spacing, thickness=args.thickness,
                cohesion=args.cohesion, viscosity=args.viscosity, gravity=args.gravity, drag=1.8, strike=args.strike, ages_ms=requested)
    (args.output / "solve.json").write_text(json.dumps(meta, indent=2))
    for ms in range(401):
        if ms in requested:
            frame = pos.numpy()
            if not np.isfinite(frame).all():
                raise ValueError(f"Non-finite state at {ms} ms")
            np.save(raw / f"{ms:03}.npy", frame)
        if ms == 400:
            break
        for _ in range(args.substeps):
            grid.build(pos, 2.1 * args.spacing)
            wp.launch(predict, len(initial), [grid.id, pos, vel, predicted, rest, args.spacing, dt,
                                              args.gravity, args.cohesion, args.viscosity])
            for _ in range(4):
                grid.build(predicted, 2.1 * args.spacing)
                wp.launch(multipliers, len(initial), [grid.id, predicted, lagrange, rest, args.spacing])
                wp.launch(project, len(initial), [grid.id, predicted, lagrange, corrected, rest, args.spacing])
                predicted, corrected = corrected, predicted
            wp.launch(update, len(initial), [pos, vel, predicted, dt])
    print(f"Saved {len(requested)} states of {len(initial)} particles", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--spacing", type=float, default=.0045)
    parser.add_argument("--thickness", type=float, default=.028)
    parser.add_argument("--strain", type=float, default=1.0)
    parser.add_argument("--cohesion", type=float, default=95)
    parser.add_argument("--viscosity", type=float, default=.019)
    parser.add_argument("--gravity", type=float, default=-9.81)
    parser.add_argument("--substeps", type=int, default=2)
    parser.add_argument("--strike", action="store_true")
    run(parser.parse_args())
