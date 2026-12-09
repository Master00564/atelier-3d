"""Villa v5, hero frame first (still, dusk): stone-framed pavilion with a loggia and unequal bays, stepped-down guest
wing, infinity pool on the edge, broken curved walls, planting in drifts, packed boulder shore, jetty and launch."""
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.environ.get('B3D_LIB', os.path.dirname(os.path.abspath(__file__))))
import b3d  # noqa: E402

N = 2
s = b3d.Scene(frames=N, exposure=0.15, look='Medium High Contrast')
rnd = random.Random(11)
smooth = lambda t: (lambda u: u * u * (3 - 2 * u))(min(max(t, 0.0), 1.0))
nz = lambda x, y, z=0.0: noise.noise(Vector((x, y, z)))


# ================================================================ ground
def shore_y(x):
    return 2.6 * nz(x / 15, 0.5, 3) + 1.0 * nz(x / 4.5, 2.5, 7) + 1.1 * max(0.0, -38 - x) ** 1.3 + 0.35 * max(0.0, x - 62)


# garden walls: (y, sway, length, phase, rise, segments along x); between segments the ground slopes instead
WALLS = [(5.0, 1.3, 10.0, 0.5, 1.8, [(-31, -15), (-10.5, 5), (9, 22.5), (30.5, 45)]),
         (8.9, 1.0, 8.0, 2.2, 1.8, [(-27, -18), (-13, 8), (12.5, 22), (31, 41)])]
wall_y = lambda w, x: w[0] + w[1] * math.sin(x / w[2] + w[3])


def held(w, x):
    """1 along a wall segment, 0 in the gaps."""
    return max(min(smooth((x - a) / 1.2 + 1), smooth((b - x) / 1.2 + 1)) for a, b in w[5])


DECK, HOUSE_Z, GUEST_Z = 5.4, 6.2, 5.0
BUILT = [(-22, 18, 12, 39, DECK - 0.6), (-8.5, 12.5, 11.2, 18.4, 3.4), (-18.5, -12.5, 12.4, 18.2, 4.2),
         (19, 35, 15.3, 32, GUEST_Z - 0.6), (16, 20, 24, 39, DECK - 0.4)]          # nothing natural above these heights
FAR = [(12, 4.8), (30, 7.0), (46, 9.0), (70, 12), (120, 16), (200, 20), (320, 23), (900, 27)]


def land(x, y):
    t = y - shore_y(x)
    if t < 0:
        return max(-0.35 + 0.42 * t, -14.0)
    v = y if -38 < x < 62 else min(y, 1.3 * t)          # on the receding coasts, heights follow the shore, not the site
    h = 1.2 * smooth(t / 4)
    for w in WALLS:
        d, k = v - wall_y(w, x), held(w, x)
        h += w[4] * (k * smooth(d / 0.5 + 0.5) + (1 - k) * smooth(d / 6 + 0.5))
    if v > 12:
        i = next((i for i in range(1, len(FAR)) if FAR[i][0] >= v), len(FAR) - 1)
        (a, p), (b, q) = FAR[i - 1], FAR[i]
        h += p + (q - p) * min((v - a) / (b - a), 1) - 4.8
    h += (0.12 + 0.03 * max(0, t - 12)) * noise.fractal(Vector((x / 22, y / 22, 1.7)), 1.0, 2.0, 4) * smooth(t / 5)
    for x0, x1, y0, y1, z in BUILT:
        if x0 < x < x1 and y0 < y < y1:
            h = min(h, z)
    return h


# ================================================================ materials
lime = b3d.pbr('beige_wall_002', scale=0.5, rough=(0.55, 0.85), tint=(0.35, 1.3))[0]
trav = b3d.pbr('plastered_wall_02', scale=0.5, rough=(0.5, 0.8), tint=(0.5, 0.95))[0]
paving = b3d.pbr('patio_tiles', scale=0.55, tint=(0.22, 0.95), rough=(0.4, 0.7))[0]
drystone = b3d.pbr('sandstone_blocks_05', scale=0.5, rough=(0.65, 0.95), tint=(0.45, 0.95))[0]
soil = b3d.pbr('dry_ground_rocks', scale=0.35, rough=(0.8, 1.0), tint=(0.7, 0.5))[0]
bank = b3d.pbr('coast_sand_rocks_02', scale=0.3, rough=(0.7, 1.0), tint=(0.5, 0.8))[0]
hillside = b3d.pbr('aerial_rocks_04', scale=0.03, rough=(0.8, 1.0), tint=(0.8, 0.8))[0]
sand = b3d.pbr('coast_sand_01', scale=0.25, tint=(0.6, 1.2))[0]
far_rock = b3d.pbr('aerial_rocks_02', scale=0.004, tint=(0.6, 0.45))[0]
teak = b3d.pbr('teak_veneer', scale=0.8, rough=(0.5, 0.75), tint=(0.7, 0.7))[0]
deckwood = b3d.pbr('teak_veneer', scale=0.8, per_object=True, rough=(0.6, 0.8))[0]
oak = b3d.pbr('oak_veneer_01', scale=0.8, rough=(0.3, 0.5))[0]
plaster = b3d.color('plaster', (0.74, 0.69, 0.61, 1), rough=0.85)
frames = b3d.preset('black_metal', rgba=(0.03, 0.028, 0.025, 1), name='frames')
glass = b3d.preset('window', name='glass')
fabric, cushion = b3d.color('fabric', (0.50, 0.45, 0.37, 1), rough=0.95), b3d.color('cushion', (0.68, 0.64, 0.56, 1), rough=0.95)
rug, art = b3d.color('rug', (0.34, 0.27, 0.21, 1), rough=1.0), b3d.color('art', (0.14, 0.20, 0.22, 1), rough=0.8)
sheer = b3d.color('sheer', (0.92, 0.88, 0.80, 1), rough=0.8)
q = next(x for x in sheer.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
q.inputs['Transmission Weight'].default_value, q.inputs['Thin Wall'].default_value = 0.5, True
tile = b3d.preset('ceramic', rgba=(0.20, 0.46, 0.46, 1), name='pool_tile')
pool_water = b3d.water((0.35, 0.88, 0.88), density=0.35, name='pool_water')
sea = b3d.preset('glass', name='sea')
deep = b3d.preset('gloss_plastic', rgba=(0.004, 0.018, 0.03, 1), name='sea_far')
for m, k, v in ((sea, 'IOR', 1.33), (deep, 'Roughness', 0.08)):
    next(x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED').inputs[k].default_value = v
shade = b3d.preset('ceramic', rgba=(1.0, 0.70, 0.40, 1), name='shade', emission=7.0)
flame = b3d.preset('ceramic', rgba=(1.0, 0.36, 0.06, 1), name='flame', emission=16.0)
white = b3d.preset('gloss_plastic', rgba=(0.85, 0.85, 0.82, 1), name='gelcoat')
b3d.wear([lime, trav, paving, drystone], breakup=0.25, grime=0.35)
b3d.wear([soil, hillside, bank], breakup=0.15, patches=0.2)
b3d.wet([bank], level=0.35)

# ================================================================ land, sea, mountains, sky
bed = b3d.seabed(sand, deep=(0.008, 0.20, 0.24), depth=2.6)
site = b3d.heightfield('site', land, (-50, 60), (-12, 40), step=0.4, mat=soil)
near = [b3d.heightfield('left', land, (-140, -50), (-60, 110), step=1.5, mat=hillside),
        b3d.heightfield('right', land, (60, 160), (-60, 110), step=1.5, mat=hillside),
        b3d.heightfield('back', land, (-50, 60), (40, 110), step=1.5, mat=hillside),
        b3d.heightfield('front', land, (-50, 60), (-60, -12), step=1.5, mat=hillside)]
far = b3d.heightfield('hills', land, (-400, 600), (110, 900), step=8.0, mat=hillside)
for g in (site, *near, far):
    g.data.materials.append(bed)
    g.data.materials.append(bank)
    for p in g.data.polygons:
        p.material_index = 1 if p.center.z < -0.1 else 2 if p.center.z < 1.25 and g is site else 0
sea_obj = b3d.ocean(size=500, z=0.0, frames=N, waves=0.5, mat=sea)
sea_obj.location = (-50, -40, 0)
b3d.ripples([pool_water], N, waves=((0.6, 0.008),))
b3d.ripples([sea, deep], N, waves=((3.5, 0.30), (0.8, 0.07), (0.2, 0.012)))
ring, R = bpy.data.meshes.new('sea_far'), 12000
ring.from_pydata([(-300, -290, -0.05), (200, -290, -0.05), (200, 210, -0.05), (-300, 210, -0.05),
                  (-R, -R, -0.05), (R, -R, -0.05), (R, R, -0.05), (-R, R, -0.05)], [], [(4, 5, 1, 0), (5, 6, 2, 1), (6, 7, 3, 2), (7, 4, 0, 3)])
ring.materials.append(deep)
bpy.context.scene.collection.objects.link(bpy.data.objects.new('sea_far', ring))
b3d.terrain('range', (600, 6800, -1), size=(9000, 2400), height=750, mat=far_rock, rise=2600, seed=7, segments=(180, 48), feature=1100)
b3d.terrain('mountain', (1700, 3600, -1), size=(3200, 1800), height=430, mat=far_rock, rise=800, seed=3, segments=(160, 90), feature=520)
SUN = (-0.55, 1.0)
b3d.hdri('the_sky_is_on_fire', strength=1.5, sun_toward=(-1.07, 1.0), seen=0.42)      # its glow (not its brightest pixel) behind the sun
disc, lamp = b3d.sun(toward=SUN, elevation=1.5, size=0.5, strength=60.0, color=(1.0, 0.45, 0.14), lamp=7.0)
lamp.rotation_euler = Vector((0.5, -1.0, -0.15)).to_track_quat('-Z', 'Y').to_euler()
fill = b3d.light('SUN', energy=0.7, kelvin=3000)
fill.rotation_euler = Vector((1.0, 0.35, -0.17)).to_track_quat('-Z', 'Y').to_euler()

# ================================================================ building helpers
hard, soft, count = [], [], {'lamps': 0, 'plants': 0, 'stones': 0}


def slab(name, x0, x1, y0, y1, z0, z1, side=None, top=None):
    ob = b3d.box(name, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), side)
    if top:
        ob.data.materials.append(top)
        for p in ob.data.polygons:
            p.material_index = 1 if p.normal.z > 0.5 else 0
    return ob


def glow(x, y, z, watts, kelvin=2800, size=0.06):
    count['lamps'] += 1
    return b3d.light('POINT', (x, y, z), energy=watts, size=size, kelvin=kelvin)


def stand_lamp(x, y, z, h=1.5, watts=55):
    b3d.disc('stem', (x, y, z + h / 2), 0.015, h, frames, segments=10)
    b3d.disc('shade', (x, y, z + h), 0.2, 0.28, shade, segments=24)
    glow(x, y - 0.05, z + h - 0.35, watts)
    glow(x, y, z + h + 0.3, watts * 0.5)


model = {k: b3d.model(k, (0, 0, -60)) for k in ('sofa_03', 'modern_coffee_table_01', 'modern_arm_chair_01', 'dining_table',
                                                 'modern_ceiling_lamp_01', 'potted_plant_01')}
put = lambda k, x, y, z, turn=0.0, sc=1.0: b3d.instance(model[k], (x, y, z), turn=turn, scale=sc)


def room(use, x0, x1, y0, y1, z, top):
    """A lived-in room between two walls: rug, furniture, a picture, small lamps, folded curtains."""
    xc, back, half = (x0 + x1) / 2, y1 - 0.45, min(1.7, (x1 - x0) / 2 - 0.4)
    slab('rug', xc - half, xc + half, y0 + 1.6, back - 1.0, z + 0.005, z + 0.02, rug)
    slab('art', xc - 0.8, xc + 0.8, y1 - 0.06, y1 - 0.02, z + 1.3, z + 2.4, art)
    if use == 'bed':
        soft.extend([slab('bed', xc - 1, xc + 1, back - 2.2, back, z + 0.1, z + 0.55, cushion),
                     slab('head', xc - 1.3, xc + 1.3, back, back + 0.12, z, z + 1.2, fabric),
                     slab('throw', xc - 1.02, xc + 1.02, back - 2.0, back - 1.2, z + 0.5, z + 0.58, fabric)])
    elif use == 'dining':
        put('dining_table', xc, y0 + 3, z, 90)
        put('modern_ceiling_lamp_01', xc, y0 + 3, top - 1.19)
        soft.extend(slab('seat', xc + dx - 0.22, xc + dx + 0.22, y0 + 3 + dy - 0.22, y0 + 3 + dy + 0.22, z, z + 0.46, fabric)
                    for dx in (-1.1, 1.1) for dy in (-0.8, 0, 0.8))
    else:
        put('sofa_03', xc, back - 0.8, z, 180)
        put('modern_coffee_table_01', xc, back - 2.3, z)
        put('modern_arm_chair_01', xc + 1.7, back - 3.0, z, 130)
    stand_lamp(x0 + 0.6, back - 0.4, z)
    stand_lamp(x1 - 0.6, back - 0.6, z, 1.3)
    glow(xc, y0 + 1.8, top - 0.5, 70, 3000, 0.25)
    for x in (x0 + 0.45, x1 - 0.45):
        for k in range(5):
            y = y0 + 0.25 + 0.05 * (k % 2)
            slab('curtain', x - 0.35 + 0.14 * k, x - 0.25 + 0.14 * k, y, y + 0.04, z + 0.03, top - 0.05, sheer)


def pavilion(x0, x1, y0, y1, z, h, loggia, bays, thick=0.6):
    """A stone frame (roof, ends, floor), glass set back behind a loggia; bays: (kind, width) from left to right."""
    yg, top = y0 + loggia, z + h
    hard.extend([slab('roof', x0, x1, y0, y1, top, top + thick, lime, soil), slab('end', x0, x0 + thick, y0, y1, z, top, lime),
                 slab('end', x1 - thick, x1, y0, y1, z, top, lime), slab('back', x0 + thick, x1 - thick, y1 - 0.4, y1, z, top, plaster),
                 slab('floor', x0 - 0.02, x1 + 0.02, y0 - 0.02, y1, z - 0.35, z, lime, paving),
                 slab('inner', x0 + thick, x1 - thick, yg, y1 - 0.4, z, z + 0.02, oak)])
    x = x0 + thick
    for kind, w in bays:
        if kind in ('stone', 'wood'):
            hard.append(slab('pier', x, x + w, yg - 0.35, yg + 0.35, z, top, trav if kind == 'stone' else teak))
            hard.append(slab('partition', x + w / 2 - 0.1, x + w / 2 + 0.1, yg + 0.35, y1 - 0.4, z, top, plaster))
            if kind == 'wood':
                hard.extend(slab('slat', x + 0.04 + 0.16 * k, x + 0.12 + 0.16 * k, yg - 0.43, yg - 0.35, z, top, teak) for k in range(int(w / 0.16)))
            b3d.light('SPOT', (x + w / 2, yg - 0.9, top - 0.06), energy=90, size=0.04, kelvin=2800, target=(x + w / 2, yg - 0.4, z + 0.4))
            b3d.disc('spot', (x + w / 2, yg - 0.9, top - 0.01), 0.05, 0.02, shade, segments=16)      # washes the pier with light
        else:
            b3d.window((x + w / 2, yg, z + h / 2), w, h, facing='-y', cols=max(1, round(w / 1.6)), frame=0.05, depth=0.08, mat=frames, glass=glass)
            room(kind, x - 0.1, x + w + 0.1, yg + 0.1, y1 - 0.4, z + 0.02, top)
        x += w
    return top + thick


# ================================================================ deck, pool, fire lounge
D = DECK
hard += [slab('deck', -22, 18, 18, 27.4, 2, D, drystone, paving), slab('deck_r', 12, 18, 12, 18, 2, D, drystone, paving),
         slab('deck_l', -22, -18, 12, 18, 2, D, drystone, paving), slab('deck_m', -13, -8, 12, 18, 2, D, drystone, paving),
         slab('deck_f', -18, -13, 12, 12.8, 2, D, drystone, paving), slab('deck_b', -18, -13, 17.8, 18, 2, D, drystone, paving),
         slab('pit', -18, -13, 12.8, 17.8, 2, D - 0.5, paving)]
hard += [slab('step', -20, 16, 27.5 - 0.42 * (k + 1), 27.5 - 0.42 * k, D - 0.1, HOUSE_Z - 0.2 * (k + 1), lime, paving) for k in range(3)]
for a in ((-8, 12, 12, 18, 3.9, 4.0), (-8, 12, 17.94, 18.0, 4.0, D - 0.02), (-8, -7.95, 12, 17.94, 4.0, D - 0.02),
          (11.95, 12, 12, 17.94, 4.0, D - 0.02), (-8, 12, 11.85, 12.05, 3.2, D - 0.10)):           # floor, back, sides, spill wall
    slab('pool_tile', *a, tile)
for k in range(3):
    slab('pool_step', 11.95 - 0.5 * (k + 1), 11.94 - 0.5 * k, 12.4, 17.6, 4.0, D - 0.35 - 0.33 * k, tile)
for a in ((-7.948, 11.948, 11.95, 17.938, 4.002, D - 0.07), (-7.99, 11.99, 11.80, 11.845, 3.9, D - 0.08), (-8, 12, 11.0, 11.79, 4.2, 4.5)):
    slab('pool_water', *a, pool_water).visible_shadow = False                                       # pool, sheet over the edge, gutter
hard.append(slab('gutter_wall', -8.2, 12.2, 10.7, 10.95, 3.0, 4.6, lime))
for x in (-6, -2.5, 1, 4.5, 8):
    b3d.light('SPOT', (x, 17.85, 4.75), energy=260, size=0.06, color=(0.75, 0.95, 1.0), target=(x, 13, 4.1))


def sofa(x0, x1, y0, y1, z, back):
    soft.extend([slab('base', x0, x1, y0, y1, z, z + 0.3, fabric), slab('seat', x0 + 0.03, x1 - 0.03, y0 + 0.03, y1 - 0.03, z + 0.3, z + 0.46, cushion)])
    along = x1 - x0 > y1 - y0
    a, b = (x0, x1) if along else (y0, y1)
    for k in range(3):
        u, v = a + (b - a) * k / 3 + 0.05, a + (b - a) * (k + 1) / 3 - 0.05
        soft.append(slab('pillow', u, v, back, back + 0.22, z + 0.42, z + 0.86, cushion) if along else
                    slab('pillow', back, back + 0.22, u, v, z + 0.42, z + 0.86, cushion))


pz = D - 0.5
sofa(-17.8, -16.9, 13.3, 17.4, pz, -17.78)
sofa(-14.1, -13.2, 13.3, 17.4, pz, -13.44)
sofa(-16.7, -14.3, 16.8, 17.7, pz, 17.46)
hard.append(slab('fire', -16.1, -14.9, 14.5, 15.7, pz, pz + 0.4, lime))
slab('embers', -15.9, -15.1, 14.7, 15.5, pz + 0.4, pz + 0.42, flame)
for k in range(16):
    f = b3d.disc('flame', (rnd.uniform(-15.8, -15.2), rnd.uniform(14.8, 15.4), pz + 0.55), 0.05, 0.3, flame, segments=6)
    f.scale = (1, 1, rnd.uniform(0.6, 1.8))
glow(-15.5, 15.1, pz + 1.0, 260, 1900, 0.25)
hard.append(slab('table', -1.5, 2.3, 21.4, 22.5, D + 0.7, D + 0.76, teak))
hard += [slab('leg', x, x + 0.1, 21.5, 22.4, D, D + 0.7, teak) for x in (-1.2, 1.9)]
for k in range(5):
    for y, b in ((20.9, 20.72), (23.0, 23.14)):
        soft += [slab('chair', -1.3 + 0.76 * k, -0.84 + 0.76 * k, y - 0.22, y + 0.22, D + 0.38, D + 0.46, fabric),
                 slab('chair_back', -1.3 + 0.76 * k, -0.84 + 0.76 * k, b - 0.03, b + 0.03, D + 0.46, D + 0.88, fabric)]
for x in (-0.6, 0.4, 1.4):
    b3d.disc('candle', (x, 21.95, D + 0.83), 0.05, 0.14, shade, segments=12)
    glow(x, 21.95, D + 1.05, 8, 2100)
for x in (13.0, 14.5, 16.0):
    hard.append(slab('lounger', x - 0.38, x + 0.38, 13.4, 15.5, D + 0.2, D + 0.28, teak))
    hard += [slab('foot', x + a, x + a + 0.06, y, y + 0.06, D, D + 0.2, teak) for a in (-0.36, 0.3) for y in (13.5, 15.3)]
    rest = slab('rest', x - 0.36, x + 0.36, 14.95, 15.65, D + 0.46, D + 0.56, cushion)
    rest.rotation_euler.x = math.radians(38)
    soft += [slab('mattress', x - 0.36, x + 0.36, 13.42, 15.0, D + 0.28, D + 0.38, cushion), rest]
BEDS = [(-21.6, -19.6, 18.6, 25.4), (-11.5, -4.0, 18.9, 20.0), (5.5, 11.5, 18.9, 20.1), (15.6, 17.6, 18.6, 25.2), (-12.6, -10.6, 12.4, 17.2),
        (6.0, 10.0, 24.2, 25.4), (-12.0, -8.0, 24.2, 25.4)]                                          # planted beds cut the deck down
hard += [slab('bed_wall', *b, D, D + 0.42, lime, soil) for b in BEDS]

# ================================================================ the two pavilions
roof1 = pavilion(-20, 16, 27.5, 38.5, HOUSE_Z, 3.7, 2.6, [('bed', 3.4), ('stone', 1.6), ('lounge', 6.0), ('wood', 2.2), ('dining', 4.6),
                                                          ('stone', 1.4), ('lounge', 7.2), ('wood', 2.6), ('bed', 3.6), ('stone', 2.2)])
roof2 = pavilion(20, 34, 21.5, 31.5, GUEST_Z, 3.3, 2.0, [('lounge', 5.6), ('stone', 1.4), ('bed', 6.0)], thick=0.5)
hard += [slab('guest_deck', 19, 35, 15.5, 21.6, 2, GUEST_Z - 0.02, drystone, paving), slab('link', 18, 18.98, 18.4, 21.0, 2, D - 0.2, lime, paving)]
for x, y, z, turn in ((-14, 29, HOUSE_Z, 200), (-12.4, 29.2, HOUSE_Z, 160), (3, 29, HOUSE_Z, 200), (5, 29.2, HOUSE_Z, 160), (23, 22.8, GUEST_Z, 200), (25, 22.8, GUEST_Z, 160)):
    put('modern_arm_chair_01', x, y, z, turn)
for x, y, z in ((-18.8, 28.4, HOUSE_Z), (14.8, 28.4, HOUSE_Z), (21, 22.3, GUEST_Z), (33, 22.3, GUEST_Z), (-5.6, 28.6, HOUSE_Z)):
    put('potted_plant_01', x, y, z, rnd.uniform(0, 360), 1.5)

# ================================================================ garden walls, stair, jetty, launch
for w in WALLS:
    for a, b in w[5]:
        n = max(6, int((b - a) / 0.6))
        pts = [(a + (b - a) * i / n, wall_y(w, a + (b - a) * i / n)) for i in range(n + 1)]
        zt = max(land(x, y + 0.8) for x, y in pts) + 0.12
        hard += b3d.wall(pts, zt - w[4] - 1.2, zt, 0.5, drystone, lime)
        many = int((b - a) / 5.5)
        for k in range(1, many + 1):
            x = a + (b - a) * (k + rnd.uniform(-0.25, 0.25)) / (many + 1)
            y = wall_y(w, x) - 0.27
            slab('niche', x - 0.12, x + 0.12, y - 0.02, y, zt - 0.75, zt - 0.69, shade)
            glow(x, y - 0.22, zt - 0.8, 16)
SX0, SX1 = 26.0, 28.0


def flight(ya, za, yb, zb):
    n = round((za - zb) / 0.165)
    r, t = (za - zb) / n, (ya - yb) / n
    for k in range(n):
        y, z = ya - t * k, za - r * (k + 1)
        hard.append(slab('tread', SX0, SX1, y - t - 0.03, y, z - 1.6, z + 0.002 * (k % 2), drystone, paving))
        if k % 3 == 1:
            slab('led', SX0 + 0.2, SX1 - 0.2, y - t - 0.036, y - t - 0.031, z - 0.06, z - 0.035, shade)
            glow((SX0 + SX1) / 2, y - t - 0.2, z - 0.05, 5)


flight(15.5, GUEST_Z, 12.0, 3.7)
hard.append(slab('landing', SX0, SX1, 10.4, 12.0, 1, 3.7, drystone, paving))
flight(10.4, 3.7, 6.9, 2.2)
hard.append(slab('landing', SX0, SX1, 5.3, 6.9, 0, 2.2, drystone, paving))
flight(5.3, 2.2, 1.8, 0.72)
for a, b, c, d in ((SX0 - 0.1, SX1 + 0.1, -8.6, 1.9), (SX0 - 3.9, SX0 - 0.12, -8.6, -6.4)):           # jetty: 14 cm boards, 8 mm gaps
    k = c
    while k < d - 0.1:
        slab('board', a, b, k, k + 0.14, 0.52, 0.56 + rnd.uniform(0, 0.004), deckwood)
        k += 0.148
    for x in (a + 0.12, b - 0.12):
        for y in (c + 0.2, (c + d) / 2, d - 0.3):
            b3d.disc('pile', (x, y, -1.2), 0.11, 4.3 if y < c + 0.5 else 3.4, deckwood, segments=14)
for x, y in ((SX0 - 3.7, -8.3), (SX1 - 0.1, -8.3), (SX0 - 0.05, -2.0), (SX1 + 0.05, 0.6)):
    b3d.disc('lantern', (x, y, 1.1), 0.07, 0.2, shade, segments=12)
    glow(x, y - 0.12, 1.15, 22)


def launch(x, y, turn):
    """A 7 m day boat: a hull lofted over ten stations, teak floor, screen, benches."""
    v, f, n = [], [], 10
    for i in range(n + 1):
        u = i / n
        b, yy = 1.12 * (1 - max(0, (u - 0.45) / 0.55) ** 2.2) * (0.9 + 0.1 * min(1, u * 4)), -3.5 + 7 * u
        rail, chine, keel = 0.72 + 0.30 * u * u, 0.10 + 0.35 * max(0, u - 0.6) / 0.4, -0.35 + 0.85 * max(0, (u - 0.7) / 0.3) ** 2
        v += [(-b, yy, rail), (-b * 0.84, yy, chine), (0, yy, keel), (b * 0.84, yy, chine), (b, yy, rail), (b * 0.88, yy, rail),
              (b * 0.8, yy, 0.30), (-b * 0.8, yy, 0.30), (-b * 0.88, yy, rail)]
    for i in range(n):
        f += [(9 * i + k, 9 * i + (k + 1) % 9, 9 * i + 9 + (k + 1) % 9, 9 * i + 9 + k) for k in range(9)]
    f.append(tuple(range(8, -1, -1)))
    me = bpy.data.meshes.new('launch')
    me.from_pydata(v, [], f)
    me.materials.append(white)
    me.materials.append(deckwood)
    for i, p in enumerate(me.polygons):
        p.material_index = 1 if i < 9 * n and i % 9 == 6 else 0
    ob = bpy.data.objects.new('launch', me)
    bpy.context.scene.collection.objects.link(ob)
    seats = [slab('bench', -0.8, 0.8, -3.1, -2.3, 0.3, 0.72, cushion), slab('seat', -0.55, 0.55, -0.9, -0.4, 0.3, 0.75, cushion),
             slab('sunpad', -0.6, 0.6, 1.2, 2.3, 0.5, 0.78, cushion)]
    soft.extend(seats)
    for c in seats + [slab('console', -0.45, 0.45, 0.1, 0.6, 0.3, 1.05, white), slab('screen', -0.6, 0.6, 0.55, 0.58, 0.95, 1.4, glass)]:
        c.parent = ob
    ob.location, ob.rotation_euler.z = (x, y, 0.02), math.radians(turn)


launch(SX0 - 1.9, -10.1, 90)

# ================================================================ planting
root = {k: b3d.model(k, (0, 0, -60)) for k in ('island_tree_01', 'searsia_lucida', 'othonna_cerarioides', 'wild_rooibos_bush', 'rock_moss_set_01',
                                                'rock_moss_set_02', 'namaqualand_boulder_02', 'namaqualand_boulder_04', 'namaqualand_boulder_05')}
olive = b3d.parts(root['island_tree_01'])[0]
b3d.tint([olive], hue=0.03, saturation=0.55, value=1.75, vary=0.18, skip=('branches',))
olive.data.transform(Matrix.Translation((0, 0, -0.3)))                                             # its pale disc of ground goes under
sear, otho, rooi = (b3d.parts(root[k]) for k in ('searsia_lucida', 'othonna_cerarioides', 'wild_rooibos_bush'))
b3d.tint(sear, saturation=0.85, value=1.5, vary=0.25)
b3d.tint(otho, saturation=0.75, value=1.5, vary=0.2)
b3d.tint(rooi, hue=-0.02, saturation=0.9, value=1.5, vary=0.2)
stones = [p for k in ('rock_moss_set_01', 'rock_moss_set_02', 'namaqualand_boulder_02', 'namaqualand_boulder_04', 'namaqualand_boulder_05')
          for p in b3d.parts(root[k])]
b3d.wet(b3d.tint(stones, saturation=0.28, value=1.15, vary=0.3), level=0.32)
widths = {p.name: max(b3d.bounds([p])[1].x, b3d.bounds([p])[1].y) for p in stones}
cyp = [b3d.plant('cypress', h, seed=k) for k, h in enumerate((8, 10.5, 13, 15))]
lav = b3d.plant('spike', 0.6, seed=5, bloom=(0.20, 0.16, 0.29))
rose = b3d.plant('spike', 0.7, seed=6, leaf=(0.07, 0.11, 0.07), bloom=(0.09, 0.13, 0.10))
straw = b3d.plant('spike', 1.0, width=1.5, seed=7, leaf=(0.30, 0.27, 0.15), bloom=(0.52, 0.44, 0.28))
agave = b3d.plant('agave', 0.9, seed=8)
box = b3d.plant('bush', 0.7, seed=9, leaf=(0.09, 0.15, 0.05))
laurel = b3d.plant('bush', 1.1, seed=10, leaf=(0.05, 0.10, 0.04))


def grow(src, x, y, sc, z=None, lean=0.0):
    count['plants'] += 1
    o = b3d.instance(src, (x, y, land(x, y) - 0.04 if z is None else z), turn=rnd.uniform(0, 360), scale=sc)
    if lean:
        o.rotation_euler.x = math.radians(rnd.uniform(-lean, lean))


PATH = [(-23.2, 14.5), (-24.8, 12), (-23.0, 9.8), (-16.2, 8.2), (-14.8, 6.4), (-16.6, 4.6), (-20.0, 3.4), (-20.5, 1.8)]
flags = []
for (xa, ya), (xb, yb) in zip(PATH, PATH[1:]):                                                     # stepping stones down the garden
    ln = math.hypot(xb - xa, yb - ya)
    for k in range(int(ln / 0.62)):
        u = k * 0.62 / ln
        x, y = xa + (xb - xa) * u, ya + (yb - ya) * u
        flags.append((x, y))
        st = slab('flag', x - 0.6, x + 0.6, y - 0.26, y + 0.26, land(x, y) - 0.1, land(x, y) + 0.05, paving)
        st.rotation_euler.z = math.atan2(yb - ya, xb - xa) + math.pi / 2 + rnd.uniform(-0.12, 0.12)
        if len(flags) % 5 == 0:
            glow(x + 0.8, y, land(x, y) + 0.25, 7)
NO = [(-22, 18, 12, 39), (-8.4, 12.4, 10.6, 12), (19, 35, 15.5, 32), (16, 20, 18, 39), (SX0, SX1, 1.5, 15.6)]
blocked = lambda x, y, m=0.0: any(a - m < x < b + m and c - m < y < d + m for a, b, c, d in NO)
HERO = [(-29, 10, 1.35), (-11.5, 10.6, 1.0), (-12, 4.0, 0.95), (7, 3.6, 1.05), (15, 10.4, 1.15), (21.5, 6.8, 1.2), (31.5, 12.6, 1.3), (37, 6.2, 1.25),
        (-34, 4.5, 1.2), (44, 13, 1.35), (1.5, 7.2, 0.8)]                                           # each lit from below
trees = [(x, y) for x, y, _ in HERO]
for x, y, sc in HERO:
    grow(olive, x, y, sc)
    b3d.light('SPOT', (x + 0.9, y - 1.3, land(x, y) + 0.2), energy=110, size=0.08, kelvin=2800, target=(x, y, land(x, y) + 3.2))
for x, y, k in ((-27, 28, 4), (-33, 19, 3), (-41, 30, 3), (39, 26, 4), (47, 18, 3), (18.2, 41, 2), (-13, 44, 3), (3, 47, 2), (52, 40, 5), (28, 40, 3),
                (-24, 48, 4), (66, 24, 3)):                                                          # cypresses in clumps
    for _ in range(k):
        a, b = x + rnd.gauss(0, 1.5), y + rnd.gauss(0, 1.5)
        if not blocked(a, b, 0.6):
            grow(rnd.choice(cyp), a, b, rnd.uniform(0.75, 1.15), land(a, b) - 0.35, lean=2.5)
            trees.append((a, b))
made = tries = 0
while made < 150 and tries < 20000:                                                                 # olive grove behind and beside the house
    tries += 1
    a, b = rnd.uniform(-70, 85), rnd.uniform(6, 105)
    if b - shore_y(a) > 5 and (b > 40 or not -38 < a < 48) and all((a - p) ** 2 + (b - r) ** 2 > 22 for p, r in trees):
        grow(olive, a, b, rnd.uniform(0.95, 1.5))
        trees.append((a, b))
        made += 1
y = 1.5
while y < 39:                                                                                       # drifts: neighbours share a species
    x = -50.0
    while x < 60:
        a, b = x + rnd.uniform(-0.3, 0.3), y + rnd.uniform(-0.3, 0.3)
        x += 0.72
        if b - shore_y(a) < 3.3 or blocked(a, b, 0.35) or any(abs(b - wall_y(w, a)) < 0.6 and held(w, a) > 0.3 for w in WALLS) or \
                any((a - p) ** 2 + (b - r) ** 2 < 0.85 for p, r in flags) or (b > 17 and rnd.random() < 0.45) or rnd.random() < 0.1:
            continue
        v, dice = nz(a / 4.2, b / 2.6, 4) + 0.18 * rnd.uniform(-1, 1), rnd.random()
        if dice > 0.93:
            grow(rnd.choice(sear + otho), a, b, rnd.uniform(0.7, 1.15))
        elif v < -0.28:
            grow(lav, a, b, rnd.uniform(0.85, 1.2))
        elif v < -0.10:
            grow(rnd.choice(rooi), a, b, rnd.uniform(1.1, 1.9))
        elif v < 0.06:
            grow(rose, a, b, rnd.uniform(0.8, 1.3))
        elif v < 0.20:
            grow(straw if dice < 0.6 else agave, a, b, rnd.uniform(0.7, 1.1))
        elif v < 0.36:
            grow(box, a, b, rnd.uniform(0.8, 1.3))
        else:
            grow(laurel if dice < 0.6 else rnd.choice(otho), a, b, rnd.uniform(0.6, 1.0))
    y += 0.72


def plant_bed(x0, x1, y0, y1, z, step, choice, lo, hi):
    y = y0 + 0.25
    while y < y1 - 0.15:
        x = x0 + 0.25
        while x < x1 - 0.15:
            grow(rnd.choice(choice), x + rnd.uniform(-0.12, 0.12), y + rnd.uniform(-0.12, 0.12), rnd.uniform(lo, hi), z)
            x += step
        y += step


for bd in BEDS:
    plant_bed(*bd, D + 0.4, 0.6, [lav, rose, straw, box, agave], 0.7, 1.1)
for x, y in ((-20.6, 22), (16.6, 22.5), (-11.6, 14.8)):
    grow(olive, x, y, 0.75, D + 0.35)
    glow(x + 0.5, y - 0.8, D + 0.6, 25)
ROOF = [straw, rose, rose, lav, box, rooi[0], rooi[1]]
plant_bed(-19.6, 15.6, 27.8, 38.2, roof1 - 0.02, 0.75, ROOF, 0.45, 0.85)
plant_bed(20.3, 33.7, 21.8, 31.2, roof2 - 0.02, 0.75, ROOF, 0.45, 0.85)
for i in range(5200):                                                                               # the shore: packed stones, none on the stair
    if count['stones'] >= 1500:
        break
    x, t, r = rnd.uniform(-62, 72), rnd.gauss(0.6, 1.5), rnd.random()
    y = shore_y(x) + t
    if (SX0 - 0.9 < x < SX1 + 0.9 and y > -0.5) or not -4 < t < 4.2:
        continue
    size = rnd.uniform(2.0, 3.2) if r > 0.965 else rnd.uniform(0.8, 1.7) if r > 0.72 else rnd.uniform(0.3, 0.8)
    p = rnd.choice(stones)
    o = b3d.instance(p, (x, y, land(x, y) - 0.17 * size), turn=rnd.uniform(0, 360), scale=size / widths[p.name])
    o.rotation_euler.x, o.rotation_euler.y = math.radians(rnd.uniform(-18, 18)), math.radians(rnd.uniform(-18, 18))
    count['stones'] += 1
b3d.scatter(far, olive, density=0.012, scale=(1.0, 1.6), seed=21, zmin=1.5)
for g in near[:3]:
    b3d.scatter(g, root['searsia_lucida'], density=0.10, scale=(0.5, 1.1), seed=23, zmin=1.2)
for o in [*cyp, lav, rose, straw, agave, box, laurel, *otho, *rooi, *stones] + [x for r in (*root.values(), *model.values()) for x in (r, *r.children_recursive)]:
    o.hide_render = True

# ================================================================ finish, camera, look
b3d.bevel(soft, width=0.05, segments=4)
b3d.bevel([o for o in hard if min(o.dimensions) > 0.05], width=0.015)
s.note('counts', count)
s.haze(color=(0.30, 0.31, 0.42), start=120, depth=3500, amount=0.55)
b3d.camera(path=[(1, (4, -45, 24))], target=[(1, (6, 55, 2.7))], lens=27)
s.glow(strength=0.25, threshold=1.5)
s.grade(warm=0.1, contrast=0.05, saturation=1.05)
s.render()
