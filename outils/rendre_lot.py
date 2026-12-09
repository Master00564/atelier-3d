"""Renders one lot of a job's frames and keeps them as lossless WebP in images/ (smaller than PNG, nothing lost).
Blender's per-sample progress lines are dropped from the log; a Python error in the scene fails the job.
python3 outils/rendre_lot.py jobs/<job>.json <1,21,41,...> <blender>"""
import collections
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

from PIL import Image

job, lot, blender = json.load(open(sys.argv[1], encoding='utf-8')), sys.argv[2], sys.argv[3]
env = dict(os.environ, B3D_LIB=str(Path('lib').resolve()), B3D_ASSETS=str(Path('assets').resolve()),
           B3D_SAMPLES=str(job.get('echantillons', 24)), B3D_ENGINE=job.get('moteur', 'cycles'),
           B3D_GUIDING='1' if job.get('guidage') else '0')
cmd = [blender, '-b', '--factory-startup', '--python-exit-code', '1', '-P', job['scene'], '--', 'png', lot,
       str(job.get('largeur', 1920)), str(job.get('format', 16 / 9))]
last, stop, seen, tail = [''], [], collections.Counter(), collections.deque(maxlen=12)


def memoire(p):
    """Every 30 s: free RAM and Blender's last progress line. Under 500 MB free, stop Blender with a readable
    message: otherwise the runner itself dies ("shutdown signal") and the log says nothing."""
    while p.poll() is None:
        info = dict(l.split(':', 1) for l in open('/proc/meminfo'))
        libre = int(info['MemAvailable'].split()[0]) // 1024
        print(f'memoire: {libre} Mo libres | {last[0].strip()[:160]}', flush=True)
        if libre < 500:
            stop.append(f'memory: Blender stopped at {libre} MB free (scene too heavy for 16 GB: fewer instances, '
                        f'lighter models, smaller textures)')
            p.kill()
        time.sleep(30)


cmd = ['stdbuf', '-oL', '-eL', *cmd]   # line-buffered: the log keeps what Blender said even if it dies
with subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1) as p:
    threading.Thread(target=memoire, args=(p,), daemon=True).start()
    for line in p.stdout:
        if line.startswith('Fra:') or '| Sample ' in line:
            last[0] = line
            continue
        kind = re.sub(r'\d+', '#', line.strip())
        seen[kind] += 1
        if seen[kind] <= 3:                    # a line repeated by the thousand is shown 3 times, then counted
            print(line, end='', flush=True)
            tail.append(line.strip()[:200])
missing = [f for f in lot.split(',') if not Path(f'png/f{int(f):03d}.png').exists()]
if stop or p.returncode or missing:
    cause = stop[0] if stop else f'Blender exit {p.returncode}, frames missing: {missing}'
    flood = [f'{n} x {k[:120]}' for k, n in seen.most_common(3) if n > 3]
    message = ' | '.join([cause, *flood, 'last: ' + ' / '.join(list(tail)[-6:])])
    print('::error::' + ' '.join(message.replace('%', '%25').split()), flush=True)   # one line: an annotation
    sys.exit(cause)
Path('images').mkdir(exist_ok=True)
for png in Path('png').glob('f*.png'):
    Image.open(png).convert('RGB').save(Path('images') / f'{png.stem}.webp', 'WEBP', lossless=True, method=2)   # no loss before the final encode
for rapport in [*Path('png').glob('b3d-*.json'), *Path('png').glob('*.glb')]:   # timings and notes (merged by assembler.py), GLB models
    (Path('images') / rapport.name).write_bytes(rapport.read_bytes())
