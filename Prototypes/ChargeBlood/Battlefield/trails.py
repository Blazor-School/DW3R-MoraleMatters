"""Representative solved marker trajectories in game-local centimeters."""
from pathlib import Path
import numpy as np

base = Path('build/ChargeBloodBattlefield')
with (base/'Tracks.lua').open('w') as out:
    out.write('return {\n')
    for name, run in [('full',Path('build/ChargeBloodParticle/Strike')),('half',base/'Half')]:
        start = np.load(run/'particles/000.npy')
        ids = np.random.default_rng(513).choice(len(start),24,replace=False)
        ages = np.arange(0,401,50)
        samples = np.stack([np.load(run/'particles'/f'{age:03}.npy')[ids] for age in ages])*90
        v = (samples[-1]-np.load(run/'particles/395.npy')[ids]*90)/.005
        points = list(samples)
        for step in range(18):
            v *= np.exp(-1.8*.05)
            v[:,2] -= 981*.05
            points.append(points[-1]+.05*v)
        out.write(name+'={\n')
        for path in np.swapaxes(points,0,1):
            out.write('{'+','.join('{%.2f,%.2f,%.2f}'%tuple(p) for p in path)+'},\n')
        out.write('},\n')
    out.write('}\n')
