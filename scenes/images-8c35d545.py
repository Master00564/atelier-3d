"""Lab, method step 5, round 6 (from round 4, ranked first twice): micro-detail and the crystal's real cause.
The glTF glass is transmission 0.7 with alphaMode BLEND (an opacity map in its base colour): 30 % of it was an opaque
white diffuse, the "milky plastic" every jury named. Now transmission 1, alpha 1. Plus three small strips for glints
on the cut facets, a fine bump of micro-scratches and anisotropy 0.3 on the brass, a warm strip rim from behind and
below, thinner filaments. Round 4: round 3 ranked first (13/20); this round applies the jury's next fixes: a tight glow
near the bulbs only (no veil over the title area), crystal dispersion 0.03 and bounces 16 / 8, brass roughness
varied 0.12-0.35, cool rims at 2x the key, bulbs 35 % dimmer. Round 3 notes follow.
Fixes, in the jury's order of impact (the asset is now the ceiling, so this round models what the file lacks):
1 bulbs: each flame becomes a frosted glass shell (roughness 0.15, IOR 1.5) around a small warm filament and its
  point light; exposure -0.7 so only the filament cores clip;
2 chain: the model's black rope is hidden and replaced by real brass links (oval 14 x 9 mm, 2.5 mm wire, every other
  link turned 90 degrees) up to the frame's top edge;
3 brass: colour variation calmed (mixed half with a measured brass colour), roughness held 0.18-0.28; rims on the
  scrolls kept at 2x the key;
4 crystal: IOR 1.5, roughness 0, more glass and transmission bounces (12 / 6);
5 finish: rendered at 3200 px wide (the WebP sets are downsampled to 1600), 128 samples + guiding; fixture moved a
  little left (centre at 62 %).
"""
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.environ.get('B3D_LIB', os.path.dirname(os.path.abspath(__file__))))
import b3d  # noqa: E402

CIBLE = dict(genre='produit', sujet_largeur=0.50, focus=(0.62, 0.5), lens=85, fond='noir pur')
s = b3d.Scene(frames=1, exposure=-0.7, look='High Contrast')
lustre = b3d.model('Chandelier_03', (0, 0, 0), res='2k')
bpy.context.view_layer.update()
c, size = b3d.bounds([lustre])


def bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


glass = brass = None
for m in bpy.data.materials:
    p = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m.node_tree else None
    if not p:
        continue
    if p.inputs['Transmission Weight'].default_value > 0.5:
        glass = m
        for name in ('Base Color', 'Roughness', 'Alpha', 'Transmission Weight'):
            for l in list(p.inputs[name].links):
                m.node_tree.links.remove(l)
        p.inputs['Transmission Weight'].default_value = 1.0   # the glTF said 0.7: 30 % opaque white = milky
        p.inputs['Alpha'].default_value = 1.0                  # alphaMode BLEND + opacity map: off, glass refracts
        p.inputs['Base Color'].default_value = (0.98, 0.98, 0.98, 1)
        p.inputs['Roughness'].default_value = 0.0
        p.inputs['IOR'].default_value = 1.5
        if 'Dispersion' in p.inputs:
            p.inputs['Dispersion'].default_value = 0.03
    elif brass is None:
        brass = m
nt = brass.node_tree
p = bsdf(brass)
col_link = p.inputs['Base Color'].links[0] if p.inputs['Base Color'].links else None
if col_link:                                             # half the scan's blotches, half a measured brass colour
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.inputs['Factor'].default_value = 0.5
    mix.inputs[7].default_value = (0.95, 0.75, 0.45, 1)
    nt.links.new(col_link.from_socket, mix.inputs[6]); nt.links.new(mix.outputs[2], p.inputs['Base Color'])
rough_link = p.inputs['Roughness'].links[0] if p.inputs['Roughness'].links else None
if rough_link:                                           # the scan's roughness squeezed into 0.18-0.28
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = 0.12, 0.35
    nt.links.new(rough_link.from_socket, mr.inputs['Value']); nt.links.new(mr.outputs['Result'], p.inputs['Roughness'])
nrm_link = p.inputs['Normal'].links[0] if p.inputs['Normal'].links else None   # micro-scratches over the scan's normal map
noise, bump = nt.nodes.new('ShaderNodeTexNoise'), nt.nodes.new('ShaderNodeBump')
noise.inputs['Scale'].default_value, noise.inputs['Detail'].default_value = 900.0, 2.0
bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = 0.04, 0.0002
nt.links.new(noise.outputs['Fac'], bump.inputs['Height'])
if nrm_link:
    nt.links.new(nrm_link.from_socket, bump.inputs['Normal'])
nt.links.new(bump.outputs['Normal'], p.inputs['Normal'])
if 'Anisotropic' in p.inputs:
    p.inputs['Anisotropic'].default_value = 0.3          # turned brass: highlights stretch along the turning

# split into loose parts: flames sit on candle sleeves of the same size; the chain is everything above the canopy
mesh = next(o for o in lustre.children_recursive if o.type == 'MESH')
b3d.to_mesh(mesh)
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.separate(type='LOOSE')
bpy.ops.object.mode_set(mode='OBJECT')
bpy.context.view_layer.update()
boxes = []
for o in [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.data.materials]:
    pts = [o.matrix_world @ Vector(k) for k in o.bound_box]
    boxes.append((o, Vector([min(q[i] for q in pts) for i in range(3)]), Vector([max(q[i] for q in pts) for i in range(3)])))
small = [(o, lo, hi) for o, lo, hi in boxes if o.data.materials[0] != glass and 0.025 < hi.z - lo.z < 0.12
         and max(hi.x - lo.x, hi.y - lo.y) < 0.045 and hi.z - lo.z > 1.3 * max(hi.x - lo.x, hi.y - lo.y)]
flames = [(o, lo, hi) for o, lo, hi in small if any(abs(lo2.z - lo.z) > 0.01 and abs(hi2.z - lo.z) < 0.02
          and abs((lo2.x + hi2.x - lo.x - hi.x) / 2) < 0.015 and abs((lo2.y + hi2.y - lo.y - hi.y) / 2) < 0.015
          for o2, lo2, hi2 in small if o2 is not o)]
thin = [(o, lo, hi) for o, lo, hi in boxes if max(hi.x - lo.x, hi.y - lo.y) < 0.06 and hi.z - lo.z > 0.15
        and (lo.z + hi.z) / 2 > c.z + 0.2]                # long, thin, high up: the rope, not an arm or a candle
for o, _, _ in thin:
    o.hide_render = True                                 # the black rope of the file
chain_from = min((lo.z for _, lo, _ in thin), default=c.z + size.z / 2)
s.note('flames', len(flames)); s.note('rope_parts_hidden', len(thin)); s.note('chain_from_z', round(chain_from, 3))

shell = b3d.color('bulb_glass', (1, 1, 1, 1), rough=0.15)
sp = bsdf(shell); sp.inputs['Transmission Weight'].default_value = 1.0; sp.inputs['IOR'].default_value = 1.5
fil = b3d.preset('ceramic', rgba=(1.0, 0.8, 0.55, 1), name='filament', emission=40.0)
bsdf(fil).inputs['Emission Color'].default_value = (1.0, 0.55, 0.22, 1)
for o, lo, hi in flames:
    o.data.materials.clear(); o.data.materials.append(shell)
    mid = (lo + hi) / 2
    b3d.disc('filament', (mid.x, mid.y, lo.z + 0.45 * (hi.z - lo.z)), 0.0008, 0.012, fil, segments=12)
    b3d.light('POINT', tuple(mid), energy=1.3, size=0.004, kelvin=2700)

# the chain: brass links from the canopy up past the top of the frame
link_r, wire = 0.00325, 0.00125                          # outside 9 mm wide; scaled 1.55 along the chain: 14 mm long
z = chain_from
for k in range(90):
    bpy.ops.mesh.primitive_torus_add(major_radius=link_r, minor_radius=wire, major_segments=24, minor_segments=8,
                                     location=(c.x, c.y, z + 0.0045))
    ln = bpy.context.active_object
    ln.scale = (1.0, 1.55, 1.0)                          # local Y turns into world Z with the 90 deg about X
    ln.rotation_euler = (math.radians(90), 0, math.radians(90 * (k % 2)))
    ln.data.materials.append(brass)
    z += 0.0095                                          # about the inner length: each link hooks into the next
s.note('chain_links', 90)

w = bpy.context.scene.world
next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND').inputs['Color'].default_value = (0, 0, 0, 1)
r = size.length / 2
d = 3 * r
P = lambda strength: strength * d * d
b3d.light('AREA', c + Vector((-0.9, -1.0, 0.5)) * d, energy=P(30), size=1.6 * r, color=(1.0, 0.95, 0.88), target=tuple(c))
for sx in (-1.0, 1.0):
    b3d.light('AREA', c + Vector((sx, 0.9, 0.3)) * d, energy=P(60), size=0.12 * r, size_y=2.5 * r, target=tuple(c), kelvin=6500)
b3d.light('AREA', c + Vector((0.2, 0.1, 1.1)) * d, energy=P(18), size=2.2 * r, size_y=0.15 * r, target=tuple(c))
b3d.light('AREA', c + Vector((0.3, -0.8, -0.9)) * d, energy=P(5), size=1.2 * r, target=tuple(c))
for k, (x, y, zz) in enumerate(((-0.5, -1.0, 0.1), (0.7, -0.9, 0.35), (0.1, -1.0, -0.3))):   # small strips: glints on the facets
    b3d.light('AREA', c + Vector((x, y, zz)) * d, energy=P(12), size=0.05 * r, size_y=0.6 * r, target=tuple(c), kelvin=5500)
b3d.light('AREA', c + Vector((0.0, 1.0, -0.6)) * d, energy=P(25), size=0.1 * r, size_y=1.5 * r, target=tuple(c), kelvin=4000)   # rim from behind, below

view = Vector((0.35, -1, -0.12)).normalized()
loc, aim = b3d.frame([lustre], direction=tuple(view), lens=85, fill=1.45)
low = Vector((0, 0, 0.16 * size.z))
loc, aim = tuple(Vector(loc) - low), tuple(Vector(aim) - low)
cam = b3d.camera(path=[(1, loc)], target=[(1, aim)], lens=85, focus=float((Vector(loc) - c).length), fstop=8.0)
cam.data.shift_x = -(CIBLE['focus'][0] - 0.5)

s.glow(strength=0.12, threshold=3.0, size=0.3)   # a tight glow on the filaments only
s.note('size_m', [round(v, 2) for v in size])
s.render(bounces={'transmission': 16, 'glossy': 8})   # crystal and glass shells
