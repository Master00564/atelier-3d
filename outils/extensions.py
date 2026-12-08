"""Installs on this machine the extensions of outils/extensions.txt plus the job's own `extensions` that are not there yet.
One Blender call for the whole list; if it fails, one call per extension so a single broken one never blocks the others.
python3 outils/extensions.py jobs/<job>.json <blender>"""
import json
import subprocess
import sys
from pathlib import Path

job, blender = json.load(open(sys.argv[1], encoding='utf-8')), sys.argv[2]
dossier = Path.home() / '.config' / 'blender' / '5.3' / 'extensions' / 'blender_org'
voulues = [l.strip() for l in open('outils/extensions.txt', encoding='utf-8') if l.strip() and not l.startswith('#')]
voulues += [e for e in job.get('extensions', []) if e not in voulues]
manquantes = [e for e in voulues if not (dossier / e).is_dir()]


def installer(ids):
    r = subprocess.run([blender, '--online-mode', '-c', 'extension', 'install', '-s', ','.join(ids)], capture_output=True, text=True)
    return r.returncode == 0, (r.stdout + r.stderr)[-400:]


if manquantes:
    ok, log = installer(manquantes)
    if not ok:
        for e in manquantes:
            if not installer([e])[0]:
                print('extension not installed:', e, flush=True)
installees = sorted(p.name for p in dossier.iterdir()) if dossier.is_dir() else []
print(f'extensions: {len(installees)} installed, {len(manquantes)} were missing', flush=True)
