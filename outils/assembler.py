"""Turns a job's rendered frames into what a site uses, plus planche.jpg (contact sheet to check) and manifest.json.
  images : <out>/<width>/i000.webp ... for each width (a scroll scene)
  video  : <out>/desktop.mp4 + .webm (+ mobile.mp4 + .webm, a 9:16 centre crop), poster.webp (+ poster-mobile.webp)
  boucle : <out>/boucle.mp4 + boucle.webm + poster.webp: a short silent loop
  glb    : <out>/<name>.glb exported by the scene, with planche.jpg of its preview frames
Frames rendered at `fps_rendu` are motion-interpolated to `fps` after scaling (slow moves stay smooth for half the renders).
Bitrate caps (kbit/s) keep the weight of the boutique's hero: 1920 px 1800, 608 x 1080 640.
python3 outils/assembler.py jobs/<job>.json <frames_dir> <out_dir>"""
import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image

job, src, out = json.load(open(sys.argv[1], encoding='utf-8')), Path(sys.argv[2]), Path(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)
frames = sorted(src.glob('f*.webp'))
sortie = job.get('sortie', 'images')
manifeste = {'job': Path(sys.argv[1]).stem, 'envoye': job.get('envoye'), 'sortie': sortie, 'images_rendues': len(frames)}
rapports = [json.load(open(f)) for f in sorted(src.glob('b3d-*.json'))]
if rapports:   # what the machines measured: seconds per frame, notes and extensions written by the scene
    secs = sorted(v for r in rapports for v in r['seconds'].values())
    manifeste['rendu'] = {k: rapports[0].get(k) for k in ('engine', 'device', 'look', 'size', 'samples')}
    manifeste['rendu'].update(machines=len(rapports), s_par_image_median=secs[len(secs) // 2], s_par_image_max=secs[-1],
                              notes={k: v for r in rapports for k, v in r['notes'].items()},
                              extensions={k: v for r in rapports for k, v in r['extensions'].items()})


def psnr(encoded, ref):
    """Average PSNR (dB) of an encode against the lossless reference: above ~40 the loss is invisible."""
    r = subprocess.run(['ffmpeg', '-i', str(encoded), '-i', str(ref), '-lavfi', 'psnr', '-f', 'null', '-'], capture_output=True, text=True)
    m = re.search(r'average:([\d.]+|inf)', r.stderr)
    return float(m.group(1)) if m and m.group(1) != 'inf' else None


def ffmpeg(nom, filtre, crf, maxrate):
    """<nom>.mp4 (H.264, plays everywhere) and <nom>.webm (VP9, served first by GoMore): scaling and interpolation
    run once into a lossless file, both encodes read it. The WebM is capped at 85 % of the MP4's real bitrate, so it is
    always the lighter one (a plain VP9 CRF came out twice the MP4 on 09/12/2026); both PSNR go to the manifest."""
    fps_in, fps = job.get('fps_rendu', 12), job.get('fps', 24)
    interp = f',minterpolate=fps={fps}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1' if fps > fps_in else ''
    tmp, run = out / f'.{nom}.mkv', lambda *a: subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', *a], check=True)
    run('-framerate', str(fps_in), '-pattern_type', 'glob', '-i', str(src / 'f*.webp'), '-vf', filtre + interp + ',format=yuv420p',
        '-c:v', 'libx264', '-qp', '0', '-preset', 'ultrafast', str(tmp))
    mp4, webm, duree = out / f'{nom}.mp4', out / f'{nom}.webm', len(frames) / fps_in
    run('-i', str(tmp), '-an', '-c:v', 'libx264', '-preset', 'slow', '-crf', str(crf), '-maxrate', f'{maxrate}k',
        '-bufsize', f'{2 * maxrate}k', '-movflags', '+faststart', str(mp4))
    cap = max(100, int(0.85 * mp4.stat().st_size * 8 / duree / 1000))
    run('-i', str(tmp), '-an', '-c:v', 'libvpx-vp9', '-crf', '36', '-b:v', f'{cap}k', '-row-mt', '1', '-deadline', 'good',
        '-cpu-used', '4', str(webm))
    manifeste.setdefault('psnr_db', {}).update({mp4.name: psnr(mp4, tmp), webm.name: psnr(webm, tmp)})
    tmp.unlink()
    return round(duree, 1)


def poster(nom, crop=False):
    im = Image.open(frames[0]).convert('RGB')
    if crop:
        w = round(im.height * 9 / 16)
        im = im.crop(((im.width - w) // 2, 0, (im.width - w) // 2 + w, im.height)).resize((608, 1080), Image.LANCZOS)
    im.save(out / nom, 'WEBP', quality=80, method=6)   # WebP 80, Ali 08/12/2026


def planche():
    """Up to 12 frames spread over the job, 480 px wide: one image to check them all."""
    pick = list(dict.fromkeys(frames[round(i * (len(frames) - 1) / 11)] for i in range(12))) if len(frames) > 12 else frames
    ims = [Image.open(f).convert('RGB') for f in pick]
    w, h, cols = 480, round(480 * ims[0].height / ims[0].width), min(4, len(ims))
    sheet = Image.new('RGB', (cols * w, -(-len(ims) // cols) * h), 'white')
    for i, im in enumerate(ims):
        sheet.paste(im.resize((w, h), Image.LANCZOS), ((i % cols) * w, (i // cols) * h))
    sheet.save(out / 'planche.jpg', 'JPEG', quality=84)
    manifeste['planche'] = [f.stem for f in pick]


planche()
for glb in sorted(src.glob('*.glb')):   # models exported by the scene (s.export_glb), whatever the output kind
    (out / glb.name).write_bytes(glb.read_bytes())
    manifeste.setdefault('modeles', {})[glb.name] = round(glb.stat().st_size / 1e6, 2)
if sortie == 'glb':
    pass
elif sortie == 'images':
    jeux = job.get('jeux', [[1600, 80], [960, 80]])
    for largeur, qualite in jeux:
        d = out / str(largeur)
        d.mkdir(exist_ok=True)
        for i, f in enumerate(frames):
            im = Image.open(f).convert('RGB')
            if im.width != largeur:
                im = im.resize((largeur, round(im.height * largeur / im.width)), Image.LANCZOS)
            im.save(d / f'i{i:03d}.webp', 'WEBP', quality=qualite, method=6)
    manifeste.update(jeux=[l for l, _ in jeux], nommage='<largeur>/i000.webp')
elif sortie == 'video':
    manifeste['duree_s'] = ffmpeg('desktop', f'scale={job.get("largeur", 1920)}:-2:flags=lanczos', job.get('crf', 25), job.get('maxrate', 1800))
    poster('poster.webp')
    manifeste.update(video='desktop.mp4', video_webm='desktop.webm', poster='poster.webp')
    if job.get('mobile', True):
        ffmpeg('mobile', 'crop=trunc(ih*9/16/2)*2:ih,scale=608:1080:flags=lanczos', job.get('crf_mobile', 27), job.get('maxrate_mobile', 640))
        poster('poster-mobile.webp', crop=True)
        manifeste.update(video_mobile='mobile.mp4', video_mobile_webm='mobile.webm', poster_mobile='poster-mobile.webp')
else:
    manifeste['duree_s'] = ffmpeg('boucle', f'scale={job.get("largeur", 1080)}:-2:flags=lanczos', job.get('crf', 26), job.get('maxrate', 1200))
    poster('poster.webp')
    manifeste.update(video='boucle.mp4', video_webm='boucle.webm', poster='poster.webp')
manifeste['poids_mo'] = {p.name: round(p.stat().st_size / 1e6, 2) for p in sorted([*out.glob('*.mp4'), *out.glob('*.webm')])} or \
    {d.name: round(sum(f.stat().st_size for f in d.iterdir()) / 1e6, 1) for d in sorted(out.iterdir()) if d.is_dir()}
(out / 'manifest.json').write_text(json.dumps(manifeste, ensure_ascii=False, indent=1), encoding='utf-8')
print(json.dumps(manifeste, ensure_ascii=False))
