"""Renders one lot of a job's frames and keeps them as lossless WebP in images/ (smaller than PNG, nothing lost).
Blender's per-sample progress lines are dropped from the log; a Python error in the scene fails the job.
python3 outils/rendre_lot.py jobs/<job>.json <1,21,41,...> <blender>"""
import json
import os
import subprocess
import sys
from pathlib import Path

from PIL import Image

job, lot, blender = json.load(open(sys.argv[1], encoding='utf-8')), sys.argv[2], sys.argv[3]
env = dict(os.environ, B3D_LIB=str(Path('lib').resolve()), B3D_ASSETS=str(Path('assets').resolve()),
           B3D_SAMPLES=str(job.get('echantillons', 128)), B3D_ENGINE=job.get('moteur', 'cycles'),
           B3D_GUIDING='1' if job.get('guidage', True) else '0')
cmd = [blender, '-b', '--factory-startup', '--python-exit-code', '1', '-P', job['scene'], '--', 'png', lot,
       str(job.get('largeur', 1920)), str(job.get('format', 16 / 9))]
with subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1) as p:
    for line in p.stdout:
        if not (line.startswith('Fra:') or '| Sample ' in line):
            print(line, end='', flush=True)
missing = [f for f in lot.split(',') if not Path(f'png/f{int(f):03d}.png').exists()]
if p.returncode or missing:
    sys.exit(f'Blender exit {p.returncode}, frames missing: {missing}')
Path('images').mkdir(exist_ok=True)
for png in Path('png').glob('f*.png'):
    Image.open(png).convert('RGB').save(Path('images') / f'{png.stem}.webp', 'WEBP', lossless=True, method=2)   # no loss before the final encode
for rapport in [*Path('png').glob('b3d-*.json'), *Path('png').glob('*.glb')]:   # timings and notes (merged by assembler.py), GLB models
    (Path('images') / rapport.name).write_bytes(rapport.read_bytes())
