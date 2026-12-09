"""Lab A/B, side B: the same chandelier through the method of 09/12/2026 (references/methode.md).
0 target  product on a true black void (Lalinga Oro frames: 52-55 % pure black, contrast 0.24-0.30); the subject on
          the right third, the arms large in frame and the cord cropped at the top, left side kept for the page's
          title; seen a little from below, as a hung light is.
1 camera  85 mm (product), low three-quarter, verticals kept vertical (shift, not tilt).
2 light   no backdrop and a black world: everything the brass and crystal reflect is black except the light shapes;
          one large soft key front-left (a broad gradient on the brass), two thin rims behind (edges cut out of the
          void), a top strip; nothing lights a wall because there is none.
3 matter  the model's crystal tinted 17 % grey in its glTF: set clear (a lead crystal is colourless).
4 look    AgX High Contrast, glow only above 2 (crystal sparkles, not the brass), no warm grade (a product keeps its
          colour).
"""
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.environ.get('B3D_LIB', os.path.dirname(os.path.abspath(__file__))))
import b3d  # noqa: E402

CIBLE = dict(genre='produit', sujet_hauteur=1.2, focus=(0.64, 0.5), lens=85, fond='noir pur')
s = b3d.Scene(frames=1, exposure=0.0, look='High Contrast')
lustre = b3d.model('Chandelier_03', (0, 0, 0), res='2k')
for m in bpy.data.materials:
    p = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m.node_tree else None
    if p and p.inputs['Transmission Weight'].default_value > 0.5:
        for l in list(p.inputs['Base Color'].links):
            m.node_tree.links.remove(l)
        p.inputs['Base Color'].default_value = (0.95, 0.95, 0.95, 1)
        s.note('crystal_material', m.name)

w = bpy.context.scene.world                      # black world: reflections of black around the light shapes
next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND').inputs['Color'].default_value = (0, 0, 0, 1)
c, size = b3d.bounds([lustre])
r = size.length / 2
d = 3 * r
P = lambda strength: strength * d * d             # same light on the subject at any scale (b3d.rig's rule)
key = b3d.light('AREA', c + Vector((-0.9, -1.0, 0.5)) * d, energy=P(30), size=1.6 * r, color=(1.0, 0.95, 0.88), target=tuple(c))
rims = [b3d.light('AREA', c + Vector((sx, 0.9, 0.15)) * d, energy=P(45), size=0.12 * r, size_y=2.5 * r, target=tuple(c)) for sx in (-1.0, 1.0)]
top = b3d.light('AREA', c + Vector((0.2, 0.1, 1.1)) * d, energy=P(18), size=2.2 * r, size_y=0.15 * r, target=tuple(c))

view = Vector((0.35, -1, -0.12)).normalized()
loc, aim = b3d.frame([lustre], direction=tuple(view), lens=85, fill=CIBLE['sujet_hauteur'])   # > 1: the box is wider than
low = Vector((0, 0, 0.14 * size.z))     # the silhouette; aim at the arms, the cord leaves the top of the frame (Lalinga crops too)
loc, aim = tuple(Vector(loc) - low), tuple(Vector(aim) - low)
cam = b3d.camera(path=[(1, loc)], target=[(1, aim)], lens=85, focus=float((Vector(loc) - c).length), fstop=8.0)
cam.data.shift_x = -(CIBLE['focus'][0] - 0.5)    # frame slides left: the subject sits on the right third
s.glow(strength=0.2, threshold=2.0)
s.note('size_m', [round(v, 2) for v in size])
s.render()
