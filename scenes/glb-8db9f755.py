"""Example GLB (template): a model for a page that shows it live and lets the visitor turn it (three.js, <model-viewer>).
A brass figure keeps its PBR material (the page's environment lights it, reflections move with the view); the wooden
plinth gets Blender's light baked in (soft shadow of the figure, bounces), exported shadeless. One preview frame.

    python rendre.py exemple_glb.py <dest> --sortie glb --images 1
"""
import os
import sys

sys.path.insert(0, os.environ.get('B3D_LIB', os.path.dirname(os.path.abspath(__file__))))
import b3d  # noqa: E402

s = b3d.Scene(frames=1, exposure=0.0)
FONT = b3d.download('https://raw.githubusercontent.com/google/fonts/main/ofl/archivoblack/ArchivoBlack-Regular.ttf')   # OFL

plinth = b3d.box('plinth', (0, 0, 0.06), (2.4, 1.0, 0.12), b3d.pbr('acg:Wood049', scale=1.5)[0])   # ambientCG, CC0
plinth.modifiers.new('bevel', 'BEVEL').width = 0.01
figure = b3d.text3d('20', size=1.0, depth=0.18, bevel=0.02, font=FONT,
                    mat=b3d.color('brass', (0.86, 0.63, 0.36, 1), rough=0.22, metallic=1.0))
figure.rotation_euler.x = 1.5708
b3d.ground(figure, 0.12)

b3d.hdri('studio_small_09', strength=0.8)
b3d.light('AREA', (-2.0, -2.2, 2.6), energy=300, size=2.0, target=(0, 0, 0.4))
b3d.bake(plinth, size=1024, kind='COMBINED', samples=96)
s.export_glb('chiffre', objects=[figure, plinth])

b3d.sweep(b3d.color('backdrop', (0.55, 0.50, 0.46, 1), rough=0.85), y=1.5)   # preview only, not exported
b3d.camera(path=[(1, (-1.6, -3.6, 1.3))], target=[(1, (0, 0, 0.45))], lens=50)
s.render()
