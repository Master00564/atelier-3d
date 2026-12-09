"""Example transformation (architecture): on a night-blue void, a plan drawn on an island grows into a white model with
architect's lines; a sweep turns it into the real villa (stone, oak, glass, a furnished lit living room), the void opens
onto a sunset sky over a moving sea, grass grows, lamps come on. 144 frames (12 s at 12 renders a second).
Tools shown: disc, box, window, bevel, wear, appear(hide=False), s.lines(exclude=), reveal, void, sky, light(kelvin),
model, instance, scatter (grass), ocean, haze, glow, frame, camera. Change the volumes and the materials: the rest adapts.

    python rendre.py exemple_transformation.py <dest> --sortie video
"""
import math
import os
import random
import sys

sys.path.insert(0, os.environ.get('B3D_LIB', os.path.dirname(os.path.abspath(__file__))))
import b3d  # noqa: E402

N = 144
s = b3d.Scene(frames=N, exposure=0.5, look='Medium High Contrast')
random.seed(4)

# ---------------------------------------------------------------- materials (Poly Haven, CC0) and presets
stone = b3d.pbr('stone_tiles_03', scale=0.5)[0]
stucco = b3d.pbr('white_stucco', scale=0.5)[0]
teak = b3d.pbr('teak_veneer', scale=0.8)[0]
oak_floor = b3d.pbr('oak_veneer_01', per_object=True, rough=(0.2, 0.45))[0]
concrete = b3d.pbr('brushed_concrete_04', scale=0.4)[0]
cliff = b3d.pbr('rock_face_03', scale=0.15)[0]
lawn = b3d.pbr('leafy_grass', scale=0.6, tint=(1.4, 0.55))[0]
frame_mat = b3d.preset('black_metal', rgba=(0.035, 0.03, 0.025, 1), name='frames')
glass = b3d.preset('window', name='window_glass')
water = b3d.preset('glass', rgba=(0.45, 0.78, 0.82, 1), name='pool_water')
sea = b3d.preset('glass', rgba=(0.12, 0.32, 0.38, 1), name='sea')
for m in (water, sea):
    next(x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED').inputs['IOR'].default_value = 1.33
b3d.wear([stucco, concrete, stone], breakup=0.25, grime=0.5)   # weathered corners, no flat roughness
b3d.wear([teak, oak_floor, cliff], breakup=0.2)

# ---------------------------------------------------------------- site: island, cliff, sea (metres; terrace top z = 0.5)
lawn_disc = b3d.disc('lawn', (0, 2, -0.05), 23.5, 0.1, lawn)
cliff_disc = b3d.disc('cliff', (0, 2, -2.2), 24.0, 4.2, cliff)
sea_obj = b3d.ocean(size=400, z=-3.4, frames=N, waves=0.6, mat=sea)

# ---------------------------------------------------------------- the villa: (object, frame it grows at)
parts = [(b3d.box('terrace', (0, -1, 0.25), (26, 16, 0.5), stone), 6)]
parts += [(b3d.box(f'step{k}', (-6, -9.15 - 0.35 * k, 0.5 - 0.17 * (k + 1)), (5, 0.35, 0.17), stone), 8) for k in range(3)]
gf = [b3d.box('gf_back', (-2, 6.0, 2.1), (12.5, 0.25, 3.2), stucco), b3d.box('gf_left', (-8.15, 2.5, 2.1), (0.25, 7.25, 3.2), stucco),
      b3d.box('gf_right', (4.15, 2.5, 2.1), (0.25, 7.25, 3.2), stucco), b3d.box('gf_floor', (-2, 2.5, 0.52), (12.1, 6.9, 0.04), oak_floor)]
parts += [(o, 12) for o in gf]
parts += [(b3d.box('roof_low', (-1.5, 2.3, 3.85), (14, 9.2, 0.3), concrete), 20)]
up = [b3d.box('up_back', (2, 6.0, 5.5), (10.5, 0.25, 3.0), teak), b3d.box('up_left', (-3.15, 3.0, 5.5), (0.25, 6.25, 3.0), teak),
      b3d.box('up_right', (7.15, 3.0, 5.5), (0.25, 6.25, 3.0), teak)]
parts += [(o, 26) for o in up]
parts += [(b3d.box('roof_high', (2, 2.8, 7.15), (11.6, 8.0, 0.3), concrete), 32)]
for k in range(16):                                       # oak fins in front of the upper glazing
    parts.append((b3d.box('fin', (-2.85 + k * 0.66, -0.55, 5.5), (0.07, 0.4, 3.0), teak), 36))
pool = [b3d.box('pool_water', (8.5, -4.5, 0.47), (7.0, 3.4, 0.02), water)]
pool += [b3d.box('coping', c, sz, stone) for c, sz in (((8.5, -2.65, 0.53), (7.6, 0.3, 0.06)), ((8.5, -6.35, 0.53), (7.6, 0.3, 0.06)),
                                                          ((4.85, -4.5, 0.53), (0.3, 3.4, 0.06)), ((12.15, -4.5, 0.53), (0.3, 3.4, 0.06)))]
parts += [(o, 30) for o in pool]
volumes = [o for o, _ in parts]
b3d.bevel(volumes, width=0.012)

# glazing: the ground floor front is all glass (the room shows through), the upper floor front too
windows = [b3d.window((x, -1.0, 2.1), 3.0, 3.2, facing='-y', cols=2, mat=frame_mat, glass=glass) for x in (-6.5, -3.5, -0.5, 2.5)]
windows += [b3d.window((x, 0.0, 5.5), 3.3, 3.0, facing='-y', cols=3, mat=frame_mat, glass=glass) for x in (-1.3, 2.0, 5.3)]
for k, w in enumerate(windows):
    for o in w.children:
        parts.append((o, 40 + k))
    b3d.bevel(list(w.children), width=0.004, segments=2)

for obj, fr in parts:   # ground parts show their flat footprint first (the plan); higher parts appear when they grow
    c, size = b3d.bounds([obj])
    b3d.appear(obj, fr, length=14, mode='grow', hide=c.z - size.z / 2 > 1.0, children=False)

# ---------------------------------------------------------------- model -> real, void -> sky, lines fading out
built = [stone, stucco, teak, oak_floor, concrete, frame_mat, glass, water]
sweeps = [b3d.reveal(built, front=-30, axis=(1, 0.35, 0), soft=4.0),
          b3d.reveal([lawn, cliff, sea], front=-30, axis=(1, 0.35, 0), soft=4.0, clay=(0.03, 0.08, 0.2, 1))]
for sw in sweeps:
    b3d.key(sw, 'default_value', [(1, -30), (60, -30), (100, 32)])
navy = (0.01, 0.022, 0.05)
sun, _ = b3d.sky(elevation=8, heading=150)   # physical golden-hour sky and its sun (measured colour and strength)
opening = b3d.void(navy)
b3d.key(opening, 'default_value', [(1, 1.0), (76, 1.0), (104, 0.0)])
s.lines(color=(0.78, 0.88, 1.0), thickness=1.3, alpha=[(1, 1.0), (60, 1.0), (96, 0.0)], exclude=[sea_obj, lawn_disc, cliff_disc])
b3d.key(sea_obj, 'hide_render', [(1, True), (59, True), (60, False)], interp='CONSTANT')

# ---------------------------------------------------------------- life: furniture, lamps, grass, shrubs, rocks
inside = [('sofa_03', (-3.5, 4.6, 0.54), 180), ('modern_coffee_table_01', (-3.5, 2.9, 0.54), 0), ('modern_arm_chair_01', (-0.6, 2.6, 0.54), 230),
          ('modern_ceiling_lamp_01', (-3.5, 2.9, 3.7 - 1.19), 0), ('dining_table', (1.8, 3.6, 0.54), 90)]
outside = [('outdoor_table_chair_set_01', (-7.0, -5.5, 0.5), 20), ('modern_arm_chair_01', (5.6, -7.6, 0.5), 160),
           ('modern_arm_chair_01', (7.6, -7.6, 0.5), 200)]
for k, (ident, loc, turn) in enumerate(inside + outside):
    b3d.appear(b3d.model(ident, loc, turn), 98 + 2 * k, mode='drop')
lamps = [b3d.light('AREA', (x, 3.0, 3.6), (0, 0, 0), energy=0, size=1.6, kelvin=2700) for x in (-5.0, -1.5, 2.0)]
lamps += [b3d.light('AREA', (x, 3.0, 6.9), (0, 0, 0), energy=0, size=1.6, kelvin=2700) for x in (-0.5, 4.5)]
for lp in lamps:
    b3d.key(lp.data, 'energy', [(1, 0), (104, 0), (128, 220)])

grass = b3d.model('grass_bermuda_01', (0, 0, -60))                       # 941 triangles a clump, scattered by the thousand
blade = next(o for o in grass.children_recursive if o.type == 'MESH')
density = b3d.scatter(lawn_disc, blade, density=0.0, scale=(0.8, 1.6), seed=3)
b3d.key(density, 'default_value', [(1, 0.0), (84, 0.0), (112, 50.0)])
species = [b3d.model(i, (0, 0, -60)) for i in ('shrub_02', 'shrub_03', 'shrub_04')]
spots = []
while len(spots) < 30:
    x, y = random.uniform(-22, 22), random.uniform(-20, 24)
    if x * x + (y - 2) ** 2 < 22 ** 2 and (abs(x) > 13.5 or y > 7.5 or y < -10):
        spots.append((x, y))
plants = [b3d.instance(species[k % 3], (x, y, 0), turn=random.uniform(0, 360), scale=random.uniform(1.8, 3.4)) for k, (x, y) in enumerate(spots)]
rock = b3d.model('rock_09', (0, 0, -60))
rocks = [b3d.instance(rock, (24 * math.cos(a), 2 + 24 * math.sin(a), -3.2), turn=random.uniform(0, 360), scale=random.uniform(2.0, 4.0))
         for a in (random.uniform(0, 2 * math.pi) for _ in range(9))]
for o in [x for src in [grass, rock, *species] for x in (src, *src.children_recursive)]:
    o.hide_render = True                                                 # sources out of shot; their instances render
for obj in plants + rocks:
    b3d.appear(obj, random.randint(96, 112), length=16, mode='grow')

# ---------------------------------------------------------------- light, camera, post
start, aim = b3d.frame([cliff_disc], direction=(-0.55, -1, 0.85), lens=35, fill=0.92)
end, aim2 = b3d.frame(volumes, direction=(-0.6, -1, 0.42), lens=35, fill=0.86)
b3d.camera(path=[(1, start), (N, end)], target=[(1, aim), (N, aim2)], lens=35)
haze = s.haze(color=(0.95, 0.72, 0.55), start=40, depth=320, amount=0.0)
b3d.key(haze, 'default_value', [(1, 0.0), (76, 0.0), (104, 0.55)])
s.glow(strength=0.3, threshold=1.0)
s.render()
