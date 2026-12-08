"""Installs on this machine the extensions of outils/extensions.txt plus the job's own `extensions` that are not there yet,
in Blender's local repository `user_default` (module bl_ext.user_default.<id>).
Archives for linux-x64 are downloaded 8 at a time from extensions.blender.org and checked against their sha256; each is
then installed by Blender (`-c extension install-file`, which also sets up bundled Python wheels) with stdin closed and a
time limit: `-c extension install -s` with the whole list hung for 8 min without output on 08/12/2026. An archive Blender
does not install in time is unzipped in place instead. Prints one line per extension that is still missing.
python3 outils/extensions.py jobs/<job>.json <blender>"""
import hashlib
import json
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

job, blender = json.load(open(sys.argv[1], encoding='utf-8')), sys.argv[2]
repo = Path.home() / '.config' / 'blender' / '5.3' / 'extensions' / 'user_default'
voulues = [l.strip() for l in open('outils/extensions.txt', encoding='utf-8') if l.strip() and not l.startswith('#')]
voulues += [e for e in job.get('extensions', []) if e not in voulues]
manquantes = [e for e in voulues if not (repo / e).is_dir()]


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'atelier-3d'}), timeout=300)


def telecharger(e):
    data = get(catalogue[e]['archive_url']).read()
    if 'sha256:' + hashlib.sha256(data).hexdigest() != catalogue[e]['archive_hash']:
        raise ValueError('sha256 mismatch')
    f = tmp / f'{e}.zip'
    f.write_bytes(data)
    return f


if manquantes:
    catalogue = {x['id']: x for x in json.load(get('https://extensions.blender.org/api/v1/extensions/?platform=linux-x64'))['data']}
    tmp = Path(tempfile.mkdtemp())
    inconnues = [e for e in manquantes if e not in catalogue]
    with ThreadPoolExecutor(8) as pool:
        fichiers = dict(zip([e for e in manquantes if e in catalogue], pool.map(telecharger, [e for e in manquantes if e in catalogue])))
    for e, f in fichiers.items():
        try:
            subprocess.run([blender, '-c', 'extension', 'install-file', '-r', 'user_default', str(f)], stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=180, check=True)
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
            with zipfile.ZipFile(f) as z:
                z.extractall(repo / e)
    for e in inconnues + [e for e in manquantes if not (repo / e).is_dir()]:
        print('extension not installed:', e, flush=True)
print(f'extensions: {sum((repo / e).is_dir() for e in voulues)}/{len(voulues)} installed, {len(manquantes)} were missing', flush=True)
