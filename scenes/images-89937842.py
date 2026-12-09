"""Lab, method step 5, round 2: the chandelier revised from the blind jury's fixes (round 1: 12/20, old way 9/20).
Fixes applied, in the jury's order of impact:
1 bulbs lit: the flame bulbs (found as the small loose parts of the main material) get a warm emitter (2700 K look)
  and a small point light each, so arms and crystal dishes glow from inside;
2 the bowl and finial no longer sink into black: rims at 2x the key, a low fill under the body;
3 crystal reads as crystal: IOR 1.52, roughness 0, dispersion 0.02, clear;
4 framing: wider in frame (about half the width), centre on the right third;
5 finish: rendered with --qualite max (128 samples + path guiding) for this single still.
"""
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.environ.get('B3D_LIB', os.path.dirname(os.path.abspath(__file__))))
import b3d  # noqa: E402

CIBLE = dict(genre='produit', sujet_largeur=0.50, focus=(0.64, 0.5), lens=85, fond='noir pur')
s = b3d.Scene(frames=1, exposure=0.0, look='High Contrast')
lustre = b3d.model('Chandelier_03', (0, 0, 0), res='2k')
bpy.context.view_layer.update()

glass = None
for m in bpy.data.materials:
    p = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m.node_tree else None
    if p and p.inputs['Transmission Weight'].default_value > 0.5:
        glass = m
        for l in list(p.inputs['Base Color'].links):
            m.node_tree.links.remove(l)
        for l in list(p.inputs['Roughness'].links):
            m.node_tree.links.remove(l)
        p.inputs['Base Color'].default_value = (0.97, 0.97, 0.97, 1)
        p.inputs['Roughness'].default_value = 0.0
        p.inputs['IOR'].default_value = 1.52
        if 'Dispersion' in p.inputs:
            p.inputs['Dispersion'].default_value = 0.02

# the bulbs: split the mesh into its loose parts and keep the small upright ones of the main (non-glass) material
mesh = next(o for o in lustre.children_recursive if o.type == 'MESH')
b3d.to_mesh(mesh)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.separate(type='LOOSE')
bpy.ops.object.mode_set(mode='OBJECT')
bpy.context.view_layer.update()
pieces = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.data.materials and o.data.materials[0] != glass]
dims = []
for o in pieces:
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    dims.append((o, lo, hi))
c, size = b3d.bounds([lustre])
bulbs = [(o, lo, hi) for o, lo, hi in dims
         if 0.025 < hi.z - lo.z < 0.12 and max(hi.x - lo.x, hi.y - lo.y) < 0.045 and (hi.z - lo.z) > 1.3 * max(hi.x - lo.x, hi.y - lo.y)]
sleeves_and_flames = len(bulbs)                                                # flame bulbs sit on candle sleeves of the same size:
bulbs = [(o, lo, hi) for o, lo, hi in bulbs                                   # a flame is the one with another candidate just below it
         if any(abs(lo2.z - lo.z) > 0.01 and abs(hi2.z - lo.z) < 0.02 and abs((lo2.x + hi2.x - lo.x - hi.x) / 2) < 0.015
                and abs((lo2.y + hi2.y - lo.y - hi.y) / 2) < 0.015 for o2, lo2, hi2 in bulbs if o2 is not o)]
s.note('pieces', len(pieces))
s.note('candidates', sleeves_and_flames)
s.note('bulbs_found', len(bulbs))
s.note('bulb_sizes_cm', sorted({(round(100 * (hi.x - lo.x)), round(100 * (hi.z - lo.z))) for _, lo, hi in bulbs})[:12])
glow = b3d.preset('ceramic', rgba=(1.0, 0.93, 0.82, 1), name='bulb_lit', emission=6.0)
emit = next(n for n in glow.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
emit.inputs['Emission Color'].default_value = (1.0, 0.62, 0.30, 1)           # 2700 K is about this warm orange
for o, lo, hi in bulbs:
    o.data.materials.clear()
    o.data.materials.append(glow)
    centre = (lo + hi) / 2
    b3d.light('POINT', tuple(centre), energy=2.5, size=0.01, kelvin=2700)

w = bpy.context.scene.world
next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND').inputs['Color'].default_value = (0, 0, 0, 1)
r = size.length / 2
d = 3 * r
P = lambda strength: strength * d * d
b3d.light('AREA', c + Vector((-0.9, -1.0, 0.5)) * d, energy=P(30), size=1.6 * r, color=(1.0, 0.95, 0.88), target=tuple(c))
for sx in (-1.0, 1.0):                                                        # rims at 2x the key, a little lower
    b3d.light('AREA', c + Vector((sx, 0.9, 0.0)) * d, energy=P(60), size=0.12 * r, size_y=2.5 * r, target=tuple(c))
b3d.light('AREA', c + Vector((0.2, 0.1, 1.1)) * d, energy=P(18), size=2.2 * r, size_y=0.15 * r, target=tuple(c))
b3d.light('AREA', c + Vector((0.3, -0.8, -0.9)) * d, energy=P(5), size=1.2 * r, target=tuple(c))   # lifts the bowl

view = Vector((0.35, -1, -0.12)).normalized()
loc, aim = b3d.frame([lustre], direction=tuple(view), lens=85, fill=1.45)
low = Vector((0, 0, 0.16 * size.z))
loc, aim = tuple(Vector(loc) - low), tuple(Vector(aim) - low)
cam = b3d.camera(path=[(1, loc)], target=[(1, aim)], lens=85, focus=float((Vector(loc) - c).length), fstop=8.0)
cam.data.shift_x = -(CIBLE['focus'][0] - 0.5)
s.glow(strength=0.25, threshold=2.0)
s.note('size_m', [round(v, 2) for v in size])
s.render()
