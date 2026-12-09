"""Lab: an Empire basket chandelier modelled entirely in script (no downloaded model), after a real photograph
(Pexels 11483439: octagon beads strung on curves, a pierced bronze band, lit from inside, on black).
Why: the Poly Haven chandelier capped at 14/20 for want of micro-detail. Here the detail is real geometry: about
3 700 cut beads with 48 flat facets each, 61 oval jewels in a pierced band, prisms, filament bulbs.
Measured on the photo (1 px = 0.6 mm for a 80 cm ring): bead = 3 % of the ring, 96 strands, 61 jewels, band 45 mm high,
camera 3.5 degrees below the ring, 85 mm; controle.py on the photo: pure black 57 %, contrast 0.28, highlights 0.78.
"""
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.environ.get('B3D_LIB', os.path.dirname(os.path.abspath(__file__))))
import b3d  # noqa: E402

CIBLE = dict(genre='produit', sujet=0.70, focus=(0.60, 0.5), lens=85, fond='noir pur', photo='pexels 11483439')
s = b3d.Scene(frames=1, exposure=0.0, look='High Contrast')
rnd = random.Random(7)
col = bpy.context.scene.collection
R = 0.40                                                  # the main ring, metres


# ---------------------------------------------------------------- shapes: everything is a profile, a curve or a copy
def mesh(name, verts, faces, mat, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.polygons.foreach_set('use_smooth', [smooth] * len(me.polygons))
    me.materials.append(mat)
    me.update()
    return me


def put(me, matrix=Matrix(), name=None):
    o = bpy.data.objects.new(name or me.name, me)
    o.matrix_world = matrix
    col.objects.link(o)
    return o


def lathe(name, profile, mat, sides=192, smooth=True, closed=False):
    """A turned part: profile [(radius, z), ...] from the bottom up, spun about z; closed joins its two ends (a band)."""
    n = len(profile)
    v = [(r * math.cos(2 * math.pi * k / sides), r * math.sin(2 * math.pi * k / sides), z) for k in range(sides) for r, z in profile]
    f = [(k * n + i, (k + 1) % sides * n + i, (k + 1) % sides * n + (i + 1) % n, k * n + (i + 1) % n)
         for k in range(sides) for i in range(n if closed else n - 1)]
    return mesh(name, v, f, mat, smooth)


def ring_profile(r, z, radius, sides=12):
    return [(r + radius * math.cos(a), z + radius * math.sin(a)) for a in (2 * math.pi * i / sides for i in range(sides))]


def octagon(name, mat):
    """Cut 'button' bead, radius 1, its faces towards +-y, a corner up: girdle, a ring of kites, a low point each side."""
    v, f = [], []
    for side in (1, -1):
        base = len(v)
        v += [(math.sin(a), side * 0.07, math.cos(a)) for a in (math.pi / 4 * k for k in range(8))]
        v += [(0.58 * math.sin(a), side * 0.27, 0.58 * math.cos(a)) for a in (math.pi / 4 * (k + 0.5) for k in range(8))]
        v.append((0, side * 0.36, 0))
        for k in range(8):
            j = (k + 1) % 8
            tris = [(base + k, base + j, base + 8 + k), (base + j, base + 8 + j, base + 8 + k), (base + 8 + k, base + 8 + j, base + 16)]
            f += [t if side == 1 else t[::-1] for t in tris]
    f += [(k, k + 17, (k + 1) % 8 + 17, (k + 1) % 8) for k in range(8)]
    return mesh(name, v, f, mat)


def wire(name, lines, radius, mat):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = '3D', radius, 2
    for pts in lines:
        sp = cu.splines.new('POLY')
        sp.points.add(len(pts) - 1)
        for q, p in zip(sp.points, pts):
            q.co = (*p, 1)
    cu.materials.append(mat)
    o = bpy.data.objects.new(name, cu)
    col.objects.link(o)
    return o


# ---------------------------------------------------------------- materials
def bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


crystal = b3d.color('crystal', (1, 1, 1, 1), rough=0.0)
p = bsdf(crystal)
p.inputs['Transmission Weight'].default_value, p.inputs['IOR'].default_value = 1.0, 1.6      # lead crystal
s.note('principled_inputs', [i.name for i in p.inputs if any(w in i.name.lower() for w in ('disp', 'abbe', 'trans'))])
for i in p.inputs:
    if i.name == 'Dispersion':
        i.default_value = 0.4
brass = b3d.color('brass', (0.83, 0.58, 0.27, 1), rough=0.2, metallic=1.0)
bronze = b3d.color('bronze', (0.30, 0.19, 0.095, 1), rough=0.32, metallic=1.0)
b3d.wear([brass, bronze], breakup=0.3, scale=60.0)
bulb_glass = b3d.color('bulb_glass', (1, 1, 1, 1), rough=0.0)
bsdf(bulb_glass).inputs['Transmission Weight'].default_value, bsdf(bulb_glass).inputs['IOR'].default_value = 1.0, 1.45
filament = b3d.preset('ceramic', rgba=(1, 0.8, 0.55, 1), name='filament', emission=90.0)
bsdf(filament).inputs['Emission Color'].default_value = (1.0, 0.60, 0.27, 1)

# ---------------------------------------------------------------- the beads: strands along three curves of revolution
bead = octagon('bead', crystal)
glassy, wires = [], []


def strands(count, curve, size0, size1, gap=0.0032, yaw=24.0, phase=0.0):
    """count strands; curve(t) -> (radius, z) for t in 0..1; beads placed by their own size along the curve, flat side
    outwards, each turned a little about its wire as on the photo (one in eight hangs almost edge-on)."""
    fine = [curve(i / 400) for i in range(401)]
    length = [0.0]
    for a, b in zip(fine, fine[1:]):
        length.append(length[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    spots, at = [], 0.0
    while True:
        size = size0 + (size1 - size0) * at / length[-1]
        mid = at + size / 2
        if at + size > length[-1]:
            break
        k = min(range(401), key=lambda i: abs(length[i] - mid))
        a, b = fine[max(k - 1, 0)], fine[min(k + 1, 400)]
        spots.append((fine[k], (b[0] - a[0], b[1] - a[1]), size / 2))
        at += size + gap
    for n in range(count):
        ang = 2 * math.pi * (n + phase) / count
        out, line = Vector((math.cos(ang), math.sin(ang), 0)), []
        for (r, z), (dr, dz), rad in spots:
            along = (out * dr + Vector((0, 0, dz))).normalized()
            turn = rnd.gauss(0, yaw) if rnd.random() > 0.12 else rnd.uniform(50, 90)
            across = Vector((-out.y, out.x, 0))
            face = (Matrix.Rotation(math.radians(turn), 3, along) @ across.cross(along)).normalized()
            side = along.cross(face)
            where = out * r + Vector((0, 0, z))
            m = Matrix((side, face, along)).transposed().to_4x4()
            m.translation = where
            glassy.append(put(bead, m @ Matrix.Scale(rad * rnd.uniform(0.97, 1.03), 4)))
            line.append(where)
        line.insert(0, out * fine[0][0] + Vector((0, 0, fine[0][1])))
        line.append(out * fine[-1][0] + Vector((0, 0, fine[-1][1])))
        wires.append(line)
    return len(spots) * count


beads = strands(66, lambda t: (0.10 + 0.245 * math.exp(-(0.62 - 0.595 * t - 0.025) / 0.28), 0.62 - 0.595 * t), 0.0125, 0.0175)
beads += strands(96, lambda t: (0.232 + 0.163 * math.cos(1.42 * t), -0.026 - 0.145 * math.sin(1.42 * t)), 0.0235, 0.0165)
beads += strands(64, lambda t: (0.078 + 0.154 * math.cos(1.45 * t), -0.150 - 0.105 * math.sin(1.45 * t)), 0.0215, 0.0130)
wire('pins', wires, 0.00045, brass)
s.note('beads', beads)

# ---------------------------------------------------------------- the band: rims, bead mouldings, jewels in oval settings
H = 0.0225                                                # half its height
for z in (-H, H):
    put(lathe('rim', ring_profile(R, z, 0.0032), bronze, closed=True))
    put(lathe('rim_inner', ring_profile(R - 0.004, z * 0.86, 0.0016), bronze, closed=True))
JEWELS = 61
setting = lathe('setting', ring_profile(0.0128, 0, 0.0014, 10), bronze, sides=40, closed=True)
eyelet = lathe('eyelet', ring_profile(0.0042, 0, 0.0010, 8), bronze, sides=24, closed=True)
pearl = lathe('pearl', [(0.0017 * math.cos(a), 0.0017 * math.sin(a)) for a in (math.pi * (i / 8 - 0.5) for i in range(9))], bronze, sides=12)
for k in range(JEWELS):
    a = 2 * math.pi * (k + 0.5) / JEWELS
    frame = Matrix.Rotation(a + math.pi / 2, 4, 'Z')       # local -y looks outwards
    at = Matrix.Translation((R * math.cos(a), R * math.sin(a), 0))
    upright = Matrix.Rotation(math.pi / 2, 4, 'X')
    put(setting, at @ frame @ Matrix.Diagonal((1, 1, 1.28, 1)) @ upright)
    glassy.append(put(bead, at @ frame @ Matrix.Diagonal((0.0118, 0.0135, 0.0151, 1))))
    half = a + math.pi / JEWELS
    here = Matrix.Translation((R * math.cos(half), R * math.sin(half), 0)) @ Matrix.Rotation(half + math.pi / 2, 4, 'Z')
    for z in (-0.0115, 0.0, 0.0115):                       # the pierced scrolls between two jewels, read as small rings
        put(eyelet, here @ Matrix.Translation((0, 0, z)) @ upright)
for z in (-H - 0.0042, H + 0.0042):
    for k in range(300):
        a = 2 * math.pi * k / 300
        put(pearl, Matrix.Translation(((R + 0.0008) * math.cos(a), (R + 0.0008) * math.sin(a), z)))

# inside: the brass rod, the support hoop with its spokes, two thin hoops that hold the lower strands
rod = [(0.0, -0.275), (0.012, -0.272), (0.016, -0.262), (0.009, -0.25), (0.0105, -0.10), (0.018, -0.09), (0.022, -0.075), (0.018, -0.06),
       (0.0105, -0.05), (0.0105, 0.10), (0.015, 0.108), (0.0165, 0.116), (0.015, 0.124), (0.0105, 0.132), (0.0105, 0.70)]
put(lathe('rod', rod, brass, sides=96))
put(lathe('hoop', [(0.300, -0.085), (0.303, -0.083), (0.303, -0.055), (0.300, -0.053), (0.298, -0.055), (0.298, -0.083)], brass, closed=True))
put(lathe('hoop2', ring_profile(0.232, -0.152, 0.0022), brass, closed=True))
put(lathe('hoop3', [(0.076, -0.262), (0.080, -0.262), (0.080, -0.254), (0.076, -0.254)], brass, closed=True))
spokes = [[(0.012 * math.cos(a), 0.012 * math.sin(a), -0.07), (r * math.cos(a), r * math.sin(a), z)]
          for r, z in ((0.300, -0.07), (R - 0.002, -0.018)) for a in (2 * math.pi * k / 8 for k in range(8))]
wire('spokes', spokes, 0.0028, brass)

# the prisms under the basket: a small bead, then a long six-sided drop
drop = [(0.06, 1.0), (0.62, 0.86), (1.0, 0.55), (0.86, -0.55), (0.05, -1.0)]
prism = lathe('prism', drop[::-1], crystal, sides=6, smooth=False)
for count, r, z, half_len in ((22, 0.078, -0.268, 0.0235), (11, 0.043, -0.312, 0.0225)):
    for k in range(count):
        a = 2 * math.pi * (k + 0.3) / count
        x, y = r * math.cos(a), r * math.sin(a)
        face = Matrix.Rotation(a + math.pi / 2 + math.radians(rnd.gauss(0, 25)), 4, 'Z')
        glassy.append(put(bead, Matrix.Translation((x, y, z)) @ face @ Matrix.Scale(0.0062, 4)))
        lean = Matrix.Rotation(math.radians(rnd.gauss(0, 1.6)), 4, 'X')
        glassy.append(put(prism, Matrix.Translation((x, y, z - 0.008 - half_len)) @ lean @ face @ Matrix.Diagonal((0.0056, 0.0056, half_len, 1))))
put(lathe('hoop4', ring_profile(0.043, -0.305, 0.0016), brass, closed=True))

# ---------------------------------------------------------------- the bulbs: clear glass, four filament sticks, a warm lamp
flame = [(0.0062, -0.024), (0.0120, -0.016), (0.0165, -0.004), (0.0170, 0.005), (0.0145, 0.018), (0.0085, 0.032), (0.0030, 0.042), (0.0006, 0.048)]
shell = lathe('bulb', flame + [(max(r - 0.0007, 0.0002), z - 0.0004) for r, z in flame[::-1]], bulb_glass, sides=48)
cup = lathe('cup', [(0.0, -0.050), (0.009, -0.050), (0.0098, -0.046), (0.0098, -0.026), (0.0125, -0.0245), (0.0125, -0.022), (0.0, -0.022)], brass, sides=48)
stick = lathe('stick', [(0.0, -0.013), (0.0009, -0.012), (0.0009, 0.016), (0.0, 0.017)], filament, sides=10)
down = Matrix.Rotation(math.pi, 4, 'X')
bulbs = [(Matrix.Translation((0.245 * math.cos(a), 0.245 * math.sin(a), -0.012)), 5.0) for a in (2 * math.pi * (k + 0.35) / 10 for k in range(10))]
bulbs += [(Matrix.Translation((0.095 * math.cos(a), 0.095 * math.sin(a), -0.175)) @ down, 3.5) for a in (2 * math.pi * (k + 0.2) / 5 for k in range(5))]
bulbs += [(Matrix.Translation((0.060 * math.cos(a), 0.060 * math.sin(a), 0.165)) @ down, 4.0) for a in (math.radians(v) for v in (-125, -62, 30, 150))]
for m, watts in bulbs:
    glassy.append(put(shell, m))
    put(cup, m)
    for k in range(4):
        a = math.pi / 2 * k + 0.4
        put(stick, m @ Matrix.Translation((0.0048 * math.cos(a), 0.0048 * math.sin(a), 0)) @ Matrix.Rotation(0.10, 4, Vector((-math.sin(a), math.cos(a), 0))))
    b3d.light('POINT', tuple(m.translation), energy=watts, size=0.010, kelvin=2700)
for o in glassy:
    o.visible_shadow = False                              # no caustics in Cycles here: glass would cut the lamps off

# ---------------------------------------------------------------- what the facets see: a warm glow inside, hidden from the lens
glow = bpy.data.materials.new('inner_glow')
n, l = glow.node_tree.nodes, glow.node_tree.links
n.clear()
out, em, ramp, noise, co = (n.new(t) for t in ('ShaderNodeOutputMaterial', 'ShaderNodeEmission', 'ShaderNodeValToRGB', 'ShaderNodeTexNoise', 'ShaderNodeTexCoord'))
noise.inputs['Scale'].default_value, noise.inputs['Detail'].default_value = 14.0, 3.0
ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.40, 0.68
ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (0.05, 0.026, 0.010, 1), (1.0, 0.66, 0.36, 1)
em.inputs['Strength'].default_value = 2.6
l.new(co.outputs['Object'], noise.inputs['Vector']); l.new(noise.outputs['Fac'], ramp.inputs['Fac'])
l.new(ramp.outputs['Color'], em.inputs['Color']); l.new(em.outputs['Emission'], out.inputs['Surface'])
lining = [(0.055, -0.235), (0.14, -0.205), (0.20, -0.145), (0.30, -0.125), (0.355, -0.055), (0.355, -0.02), (0.30, 0.05), (0.20, 0.17), (0.12, 0.33), (0.08, 0.58)]
inner = put(lathe('inner_glow', lining, glow, sides=64))
inner.visible_camera = inner.visible_diffuse = inner.visible_glossy = inner.visible_shadow = False   # only through the crystal

# ---------------------------------------------------------------- outside: two faint strips so the bronze reads on the black
for x in (-1.0, 1.0):
    b3d.light('AREA', (x * 1.5, -1.1, 0.35), energy=7.0, size=0.12, size_y=1.4, target=(0, 0, -0.02), kelvin=4300)
next(x for x in bpy.context.scene.world.node_tree.nodes if x.type == 'BACKGROUND').inputs['Color'].default_value = (0, 0, 0, 1)

# ---------------------------------------------------------------- camera: as the photograph, moved right for a title
width = 2 * R / CIBLE['sujet']
dist, tilt = width * CIBLE['lens'] / 36, math.radians(3.5)
aim = Vector((0, 0, -0.070))
loc = aim + Vector((0, -math.cos(tilt), -math.sin(tilt))) * dist
cam = b3d.camera(path=[(1, tuple(loc))], target=[(1, tuple(aim))], lens=CIBLE['lens'], focus=dist - R * 0.92, fstop=5.6)
cam.data.shift_x = -(CIBLE['focus'][0] - 0.5)
s.glow(strength=0.12, threshold=4.0, size=0.3)
s.render(bounces={'transmission': 24, 'glossy': 8})
