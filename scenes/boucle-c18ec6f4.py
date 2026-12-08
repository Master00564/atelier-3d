"""Example loop (template): a key figure of the company in 3D, brass on a studio backdrop, the camera swaying slowly.
Seamless: the camera ends where it starts, with zero speed at both ends (Bezier ease), and frame 97 = frame 1 is never
rendered. 96 frames, render it at 24 fps (no interpolation): a 4 s loop for a section of the site.

    python rendre.py exemple_boucle.py <dest> --sortie boucle --fps-rendu 24
"""
import os
import sys

sys.path.insert(0, os.environ.get('B3D_LIB', os.path.dirname(os.path.abspath(__file__))))
import b3d  # noqa: E402

N = 96
s = b3d.Scene(frames=N, exposure=0.0)
FONT = b3d.download('https://raw.githubusercontent.com/google/fonts/main/ofl/archivoblack/ArchivoBlack-Regular.ttf')   # OFL

b3d.sweep(b3d.color('backdrop', (0.55, 0.50, 0.46, 1), rough=0.85))
brass = b3d.color('brass', (0.86, 0.63, 0.36, 1), rough=0.22, metallic=1.0)
figure = b3d.text3d('20', size=1.6, depth=0.32, bevel=0.035, mat=brass, font=FONT)
figure.rotation_euler.x = 1.5708                      # stand it up, facing the camera (-y)
b3d.ground(figure)

strength, _ = b3d.hdri('studio_small_09', strength=0.6)
b3d.light('AREA', (-2.6, -2.4, 3.2), energy=420, size=2.5, target=(0, 0, 0.6))            # soft key
b3d.light('AREA', (2.4, 1.6, 1.8), energy=260, size=1.2, color=(1.0, 0.78, 0.55), target=(0, 0, 0.6))   # warm rim

aim = (0, 0, 0.62)
b3d.camera(path=[(1, (-1.2, -4.6, 1.15)), (N // 2 + 1, (1.2, -4.6, 0.95)), (N + 1, (-1.2, -4.6, 1.15))],
           target=[(1, aim), (N + 1, aim)], lens=60, focus=4.7, fstop=2.8)
s.render()
