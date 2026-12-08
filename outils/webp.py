"""Rendered PNG frames -> the site's WebP sets, named by frame number (assembled later into i000, i001...).
python3 outils/webp.py <png_dir> <out_dir>   ->   <out_dir>/1600/f001.webp ... and <out_dir>/960/..."""
import sys
from pathlib import Path

from PIL import Image

SETS = ((1600, 82), (960, 76))   # width, WebP quality: sharp on a desktop, light on a phone

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
for png in sorted(src.glob('f*.png')):
    im = Image.open(png).convert('RGB')
    for largeur, qualite in SETS:
        out = dst / str(largeur)
        out.mkdir(parents=True, exist_ok=True)
        r = im if im.width == largeur else im.resize((largeur, round(im.height * largeur / im.width)), Image.LANCZOS)
        r.save(out / f'{png.stem}.webp', 'WEBP', quality=qualite, method=6)
