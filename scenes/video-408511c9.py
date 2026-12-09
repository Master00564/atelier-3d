"""Example transformation (architecture), rebuilt on GoMore's home film (09/12/2026). An architect's site plan in white
ink on night blue (house and furniture, pool, terraced gardens, trees seen from above, boulders, jetty), the
villa rising from it as a white model with glowing edges, furniture dropping in, then a wide light sweep into the real
place at sunset: a long stone pavilion and its guest house on terraces above the sea, an infinity pool, olive trees and
cypresses, lavender and box hedges, pale boulders in turquoise water, a walled stair to a jetty, warm lamps
along every path and in every room, the sun setting over the sea on the left and mountains across the bay. The camera
comes down slowly from the plan to a drone view from the sea. 144 frames (12 s at 12 renders a second).
Tools shown: Plan + sheet(fade=) (the site plan drawn from the scene's own numbers), heightfield (coast, sea bed and
hills from one function), box, window, bevel, wear, appear, s.lines, reveal, void, hdri(sun_toward=), sun,
water (pool), ocean + seabed + ripples, model + parts + instance + tint (olives, shrubs, boulders), plant (cypresses, lavender, box),
scatter (a forest on the far hills, shrubs under the near trees, zmin=), light(kelvin), terrain (mountains), haze,
glow, grade, camera.
Change the numbers of section 1: the plan, the model and the real place all follow.

    python rendre.py exemple_transformation.py <dest> --qualite essai --images 1,40,72,100,144
    python rendre.py exemple_transformation.py <dest> --sortie video
"""
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.environ.get('B3D_LIB', os.path.dirname(os.path.abspath(__file__))))
import b3d  # noqa: E402

N = 144
s = b3d.Scene(frames=N, exposure=0.0, look='Medium High Contrast')
rnd = random.Random(4)
smooth = lambda t: (lambda u: u * u * (3 - 2 * u))(min(max(t, 0.0), 1.0))
rect = lambda x0, x1, y0, y1: [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

# ================================================================ 1. the site in numbers
# metres: x along the shore, y inland, z up, sea level 0. The plan, the model and the real place all read these.
SUN = (-0.55, 1.0)                         # the setting sun: left of the view, over open sea


def shore_y(x):
    """The coast: wobbly, turning inland on the left (open sea and the sun there) and a little on the right."""
    return 1.6 * noise.noise(Vector((x / 13.0, 0.5, 3.0))) + 1.1 * max(0.0, -40 - x) ** 1.3 + 0.35 * max(0.0, x - 75)


TERRACES = [(-36, 48, 3, 10, 2.2),         # (x0, x1, y0, y1, top): lower garden
            (-32, 44, 10, 16, 4.3),        # upper garden
            (-30, 46, 16, 36, 6.5),        # pool deck and guest terrace
            (-26, 20, 31, 46, 7.4)]        # house terrace and floor
HOUSE, GUEST = (-26, 20, 36, 46), (24, 38, 26, 36)           # pavilions (x0, x1, y0, y1)
POOL = (-9, 13, 18.5, 25.5)
PROFILE = [(0, 0.0), (3, 1.4), (10, 3.2), (16, 5.2), (31, 6.6), (46, 8.4), (70, 11.5), (120, 16), (200, 21), (320, 24),
           (500, 26), (900, 28)]          # natural ground by distance from the shore: gentle, or the hill hides sea and sky


def level(x, y):
    """Top of the built terraces at (x, y), None outside them."""
    tops = [z for x0, x1, y0, y1, z in TERRACES if x0 <= x <= x1 and y0 <= y <= y1]
    return max(tops) if tops else None


def land(x, y):
    """Ground height anywhere: sea bed below the coast, a rising hillside above it, kept under the terraces."""
    t = y - shore_y(x)
    if t < 0:
        return max(-0.4 + 0.45 * t, -14.0)                  # a steep shore: turquoise starts at the rocks
    k = next(i for i in range(1, len(PROFILE)) if PROFILE[i][0] >= t or i == len(PROFILE) - 1)
    (t0, h0), (t1, h1) = PROFILE[k - 1], PROFILE[k]
    h = h0 + (h1 - h0) * min((t - t0) / (t1 - t0), 1.0)
    h += (0.4 + 0.035 * t) * noise.fractal(Vector((x / 35.0, y / 35.0, 1.7)), 1.0, 2.0, 4) * smooth(t / 6)
    top = level(x, y)
    if POOL[0] - 3 < x < POOL[1] + 3 and POOL[2] - 3 < y < POOL[3] + 3:
        return min(h, 4.0)                                  # under the pool's floor: the hill showed through it, half black
    return min(h, top - 0.5) if top is not None else h


EXCL = [(-31, -26, -1.5, 16.5), (32, 36.5, -3.5, 16.5), (-30, 46, 16, 46), (30, 38.5, -18, -2.5),   # stairs, deck, dock
        (-29, 35, 5.6, 7.6), (-29, 35, 12.2, 14.0)]                                                 # garden paths


def free(x, y, spots=(), gap=0.0):
    return not any(x0 <= x <= x1 and y0 <= y <= y1 for x0, x1, y0, y1 in EXCL) and \
        all((x - a) ** 2 + (y - b) ** 2 > gap * gap for a, b, *_ in spots)


def sprinkle(n, x, y, gap, spots, ok=lambda a, b: True, tries=4000):
    """n free points in the box x, y, at least `gap` apart from each other and from `spots`."""
    out = []
    for _ in range(tries):
        if len(out) == n:
            break
        a, b = rnd.uniform(*x), rnd.uniform(*y)
        if ok(a, b) and free(a, b, spots + out, gap):
            out.append((a, b))
    return out


ground_z = lambda x, y: level(x, y) if level(x, y) is not None else land(x, y)
# trees: (x, y, scale); the plan draws them where the scene plants them
olives = [(x, 4.6 if k % 2 else 8.9, rnd.uniform(1.15, 1.45)) for k, x in enumerate((-33, -24, -16, -8, 0, 8, 16, 24, 28.5, 39, 45))]
olives += [(x, 11.3 if k % 2 else 15.0, rnd.uniform(1.1, 1.4)) for k, x in enumerate((-30, -21, 24, 39, 42.5))]   # none before the pool
olives += [(-28.3, 20.5, 1.0), (-28.3, 28.0, 1.1), (41.5, 18.8, 1.2), (44.2, 24.0, 1.0), (41.5, 30.0, 1.15)]
SITE_OLIVES = len(olives)                                       # these get an uplight
cypresses = [(-32.2, 18, 1.0), (-32.6, 24, 1.15), (-32.2, 30, 0.9), (-31.5, 36.5, 1.2), (47.6, 19.5, 1.0), (48.0, 26.5, 1.2),
             (47.6, 33.5, 0.95), (22.0, 38.6, 1.25), (27.0, 38.6, 1.0), (35.0, 38.6, 1.1)]
cypresses += [(x, 48.6, rnd.uniform(0.95, 1.3)) for x in range(-24, 19, 7)]
for box_x, n_ol, n_cy in (((-30, 48), 12, 0), ((-78, -38), 22, 14), ((50, 100), 22, 14)):
    pts = sprinkle(n_ol + n_cy, box_x, (47, 66) if box_x[0] == -30 else (2, 62), 6.0, [(a, b) for a, b, _ in olives + cypresses],
                   ok=lambda a, b: b - shore_y(a) > 3)
    olives += [(a, b, rnd.uniform(1.0, 1.5)) for a, b in pts[:n_ol]]
    cypresses += [(a, b, rnd.uniform(0.85, 1.3)) for a, b in pts[n_ol:]]
hill = sprinkle(300, (-140, 160), (62, 109), 5.0, [], ok=lambda a, b: land(a, b) > 2 and not (-40 < a < 52 and b < 70))
olives += [(a, b, rnd.uniform(1.0, 1.6)) for a, b in hill[:220]]
cypresses += [(a + rnd.gauss(0, 2.2), b + rnd.gauss(0, 2.2), rnd.uniform(0.6, 1.4)) for a, b in hill[220:234] for _ in range(rnd.randint(3, 6))]   # in groups
trees = [(a, b) for a, b, _ in olives + cypresses]
shrubs = sprinkle(150, (-35, 47), (3.6, 9.6), 1.3, trees) + sprinkle(110, (-31, 43), (10.6, 15.6), 1.3, trees)
shrubs += sprinkle(40, (-28, 46), (46.5, 62), 2.0, trees, ok=lambda a, b: not (HOUSE[0] < a < GUEST[1] and b < 46.5))
lavender = [(x / 4, y) for y in (3.75, 10.75) for x in range(-140, 190, 3) if free(x / 4, y)]
lavender += [(x / 4, y) for y in (5.35, 7.85) for x in range(-112, 140, 4) if not -31 < x / 4 < -26 and not 32 < x / 4 < 36.5]
hedges = [(x, y) for y in (9.45, 15.45) for x in range(-35, 47) if free(x, y)]
rocks = []                                     # shore boulders: (x, y, size)
for i in range(190):
    x = -72 + i * 0.88
    for row in range(6):                       # a few boulders, many stones
        y = shore_y(x) + rnd.uniform(-1.8, 2.6)
        if not (30 < x < 38.5 and y < -2):     # the dock's water stays open
            size = rnd.uniform(1.5, 2.4) if rnd.random() < 0.06 else rnd.uniform(0.7, 1.3) if row == 0 else rnd.uniform(0.25, 0.6)
            rocks.append((x + rnd.uniform(-0.4, 0.4), y, size))

# ================================================================ 2. the plan (drawn from the numbers above)
plan = b3d.Plan(x=(-80, 100), y=(-26, 80), px=34, seed=3)
coast = [(x, min(shore_y(x), 80)) for x in range(-80, 101)]
plan.shape(coast + [(100, 80), (-80, 80)], line=0.1, alpha=0.9, tone=0.14)          # land on the paper, the coast line
plan.grid(5.0, alpha=0.07)
plan.waves(lambda x, y: y < shore_y(x) - 1.5, n=1400, alpha=0.4)
plan.line(rect(-62, 96, -6, 74), width=0.07, alpha=0.55, dash=(2.2, 1.0), closed=True)    # property line
for x, y, size in rocks:
    plan.stone((x, y), size * 0.45)
for x0, x1, y0, y1, _ in TERRACES[:3]:
    plan.shape(rect(x0, x1, y0, y0 + 0.45), line=0.05, fill=0.4)                     # retaining walls
    plan.line([(x0, y0), (x0, y1)], 0.05, 0.7); plan.line([(x1, y0), (x1, y1)], 0.05, 0.7)
for y0, y1 in ((5.8, 7.2), (12.4, 13.6)):                                             # gravel paths and their stones
    plan.shape(rect(-28, 34, y0, y1), line=0.04, alpha=0.7, fill=0.06)
    for x in range(-27, 34, 2):
        plan.stone((x + rnd.uniform(-0.3, 0.3), (y0 + y1) / 2), 0.35, alpha=0.6, fill=0.1)
for x0, x1, y0, y1 in ((-30, -9, 16.5, 31), (13, 46, 16.5, 26), (13, 20, 26, 31), (-9, 13, 25.5, 31), (-9, 13, 16.5, 17.3)):
    plan.hatch(rect(x0, x1, y0, y1), 1.2, 0, 0.02, 0.22); plan.hatch(rect(x0, x1, y0, y1), 0.6, 90, 0.02, 0.18)   # paving
plan.shape(rect(*POOL), line=0.08, tone=1.0)
plan.shape(rect(POOL[0], POOL[1], 17.3, 18.25), line=0.04, tone=0.8)                   # overflow basin
for k in range(1, 4):
    plan.line([(POOL[1] - 0.45 * k, 19.5), (POOL[1] - 0.45 * k, 24.5)], 0.03, 0.7)
    plan.line([(POOL[0] + 0.45 * k, 19.5), (POOL[0] + 0.45 * k, 24.5)], 0.03, 0.7)
plan.label((2, 22), '05', 0.9)
plan.shape(rect(-24, -11.5, 19, 27), line=0.06)                                       # lounge, sofas, fire
for cx, cy, w, d in ((-21.2, 23, 0.9, 3.4), (-14.3, 23, 0.9, 3.4), (-17.75, 25.9, 3.4, 0.9)):
    plan.shape(rect(cx - w / 2, cx + w / 2, cy - d / 2, cy + d / 2), line=0.04, fill=0.25)
plan.circle((-17.75, 23), 0.75, line=0.05, fill=0.35)
plan.label((-17.75, 20.3), '04', 0.7)
for x in (15.0, 16.4, 17.8):                                                           # loungers, dining table
    plan.shape(rect(x - 0.4, x + 0.4, 20.5, 22.6), line=0.035, fill=0.2)
plan.shape(rect(0.5, 3.5, 27.9, 29.1), line=0.04, fill=0.2)
for k in range(4):
    for yy in (27.5, 29.5):
        plan.shape(rect(0.7 + 0.75 * k, 1.15 + 0.75 * k, yy - 0.22, yy + 0.22), line=0.03)
for (x0, x1, y0, y1), bays in ((HOUSE, 10), (GUEST, 3)):                              # the pavilions, cut at 1 m
    for wall in (rect(x0, x1, y1 - 0.4, y1), rect(x0, x0 + 0.4, y0, y1), rect(x1 - 0.4, x1, y0, y1)):
        plan.shape(wall, line=0.05, fill=0.55)
        plan.hatch(wall, 0.25, 45, 0.02, 0.6)
    step = (x1 - x0) / bays
    for k in range(bays + 1):
        plan.shape(rect(x0 + k * step - 0.3, x0 + k * step + 0.3, y0 - 0.35, y0 + 0.35), line=0.04, fill=0.6)   # piers
    plan.line([(x0, y0 + 0.05), (x1, y0 + 0.05)], 0.03, 0.8); plan.line([(x0, y0 - 0.05), (x1, y0 - 0.05)], 0.03, 0.8)
    plan.line(rect(x0 - 1, x1 + 1, y0 - 1.4, y1 + 0.4), width=0.04, alpha=0.5, dash=(0.6, 0.4), closed=True)   # roof above
ROOMS = [-21.4, -12.2, -3.0, 6.2, 15.4]
for xc in (-16.8, -7.6, 1.6, 10.8):
    plan.shape(rect(xc - 0.1, xc + 0.1, 36.4, 45.6), line=0.03, fill=0.5)
for xc, use in zip(ROOMS, ('lounge', 'dining', 'lounge', 'kitchen', 'bed')):
    if use == 'lounge':
        plan.shape(rect(xc - 1.3, xc + 1.3, 43.6, 44.6), line=0.04, fill=0.2)
        plan.shape(rect(xc - 0.6, xc + 0.6, 41.4, 42.4), line=0.03)
        for dx in (-1.9, 1.9):
            plan.shape(rect(xc + dx - 0.45, xc + dx + 0.45, 39.6, 40.5), line=0.03, fill=0.15)
    elif use == 'dining':
        plan.shape(rect(xc - 1.0, xc + 1.0, 40.0, 42.4), line=0.04, fill=0.15)
        for dy in (40.4, 41.2, 42.0):
            plan.circle((xc - 1.35, dy), 0.22, 0.03); plan.circle((xc + 1.35, dy), 0.22, 0.03)
    elif use == 'kitchen':
        plan.shape(rect(xc - 1.8, xc + 1.8, 40.4, 41.5), line=0.04, fill=0.25)
        plan.shape(rect(xc - 3.6, xc + 3.6, 45.0, 45.6), line=0.03, fill=0.3)
    else:
        plan.shape(rect(xc - 1.0, xc + 1.0, 41.8, 44.0), line=0.04, fill=0.15)
        for dx in (-0.5, 0.5):
            plan.shape(rect(xc + dx - 0.4, xc + dx + 0.4, 43.4, 43.9), line=0.03)
plan.shape(rect(29.5, 32.1, 33.4, 34.4), line=0.04, fill=0.2); plan.shape(rect(34.4, 36.6, 30.8, 33.0), line=0.04, fill=0.15)
plan.label((-3, 38.5), '01', 0.9); plan.label((31, 28), '02', 0.8)
plan.shape(rect(20.3, 23.7, 31.5, 36), line=0.05, fill=0.3)


def flight_plan(x0, x1, y_top, y_end, n):
    for k in range(n):
        y = y_top - (y_top - y_end) * k / n
        plan.line([(x0, y), (x1, y)], 0.03, 0.75)
    plan.line(rect(x0, x1, y_end, y_top), width=0.05, alpha=0.9, closed=True)


flight_plan(-29.5, -27.5, 16, 11, 13); flight_plan(-29.5, -27.5, 10, 5.2, 12); flight_plan(-29.5, -27.5, 3, -0.6, 9)
flight_plan(33, 35.5, 16, -3, 35)
DOCK = [rect(33, 35.5, -5.5, -3), rect(31.4, 37.1, -7.8, -5.5)]                      # a jetty and its landing, whole in the last frame
for d in DOCK:
    plan.shape(d, line=0.05, fill=0.12)
    plan.hatch(d, 0.45, 90 if d is DOCK[1] else 0, 0.015, 0.35)
plan.label((29.0, -7.0), '03', 0.8)
for x, y, sc in olives:
    if plan.x[0] < x < plan.x[1] and y < plan.y[1]:
        plan.canopy((x, y), 2.5 * sc, fill=0.05)
for x, y, sc in cypresses:
    if plan.x[0] < x < plan.x[1] and y < plan.y[1]:
        plan.circle((x, y), 1.05 * sc, line=0.05, fill=0.2)
        for a in range(0, 360, 45):
            plan.line([(x, y), (x + 0.9 * sc * math.cos(math.radians(a)), y + 0.9 * sc * math.sin(math.radians(a)))], 0.025, 0.6)
for x, y in shrubs:
    if y < plan.y[1]:
        plan.canopy((x, y), 0.75, alpha=0.7, fill=0.04)
for x, y in lavender[::2] + hedges:
    plan.circle((x, y), 0.42, line=0.03, alpha=0.6, fill=0.12)
plan.shape(rect(52, 70, 40, 56), line=0.05, fill=0.05)                                # parking, two cars, the drive
for cx in (57, 63):
    plan.shape(rect(cx - 1.0, cx + 1.0, 44, 48.6), line=0.04, fill=0.15)
    plan.line(rect(cx - 0.8, cx + 0.8, 45.4, 47.4), 0.025, 0.6, closed=True)
plan.line([(55, 56), (55, 74)], 0.05, 0.7); plan.line([(67, 56), (67, 74)], 0.05, 0.7)
plan.label((61, 52), '08', 0.8); plan.label((6, 7.5), '06', 0.8); plan.label((-6, 14.6), '07', 0.8)
plan.line([(97, -4), (97, 70)], 0.04, 0.7)                                            # dimension line
for k in range(8):
    plan.line([(96.4, -4 + 10 * k), (97.6, -4 + 10 * k)], 0.04, 0.7)
    plan.label((98.6, 1 + 10 * k), f'{10 * k}', 0.55, ring=False, alpha=0.6)
plan.line([(80, -22), (95, -22)], 0.06, 0.8)                                          # scale bar and north arrow
for k in range(4):
    plan.line([(80 + 5 * k, -22.6), (80 + 5 * k, -21.4)], 0.05, 0.8)
plan.label((87.5, -24.2), '0   5   10   15 m', 0.6, ring=False, alpha=0.7)
plan.line([(91, 64), (91, 70), (89.8, 67.6), (91, 70), (92.2, 67.6)], 0.07, 0.85)
plan.label((91, 62), 'N', 0.9, ring=False)
sheet, _ = plan.sheet(z=0.02, fade=(80, 96), font=b3d.download(
    'https://github.com/google/fonts/raw/main/ofl/barlowsemicondensed/BarlowSemiCondensed-Medium.ttf'))

# ================================================================ 3. materials (Poly Haven, CC0) and presets
facade = b3d.pbr('beige_wall_002', scale=0.5, rough=(0.5, 0.8), tint=(0.6, 1.2))[0]   # cream stone, not brown at dusk
paving = b3d.pbr('patio_tiles', scale=0.45, tint=(0.55, 0.75), rough=(0.4, 0.7))[0]        # warm slabs turned travertine (1.3: burnt white)
wall_stone = b3d.pbr('sandstone_blocks_05', scale=0.45, rough=(0.6, 0.9))[0]
soil = b3d.pbr('dry_ground_rocks', scale=0.35, rough=(0.8, 1.0), tint=(0.85, 0.55))[0]
gravel = b3d.pbr('gravel_floor_02', scale=0.6, rough=(0.8, 1.0))[0]
hillside = b3d.pbr('aerial_rocks_04', scale=0.03, rough=(0.8, 1.0), tint=(0.75, 0.9))[0]   # photographed from above: right for hills
sand = b3d.pbr('coast_sand_01', scale=0.25, tint=(0.7, 1.25))[0]                           # a light bed: the water reads turquoise
far_rock = b3d.pbr('aerial_rocks_02', scale=0.004, tint=(0.6, 0.45))[0]                 # far ranges read dark, then haze
teak = b3d.pbr('teak_veneer', scale=0.8, rough=(0.55, 0.75), tint=(0.5, 0.45))[0]            # weathered, not orange
oak = b3d.pbr('oak_veneer_01', per_object=True, rough=(0.25, 0.5))[0]
plaster = b3d.color('plaster', (0.78, 0.7, 0.6, 1), rough=0.8)                             # warm room walls catch the lamps
frames = b3d.preset('black_metal', rgba=(0.03, 0.028, 0.025, 1), name='frames')
glass = b3d.preset('window', name='window_glass')
fabric = b3d.color('fabric', (0.42, 0.37, 0.30, 1), rough=0.9)
cushion = b3d.color('cushion', (0.60, 0.55, 0.46, 1), rough=0.95)
sheer = b3d.color('sheer', (0.95, 0.9, 0.82, 1), rough=0.7)
p_sheer = next(x for x in sheer.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
p_sheer.inputs['Transmission Weight'].default_value, p_sheer.inputs['Thin Wall'].default_value = 0.55, True   # light through curtains
counter = b3d.preset('ceramic', rgba=(0.88, 0.86, 0.82, 1), name='counter')
liner = b3d.preset('ceramic', rgba=(0.72, 0.9, 0.93, 1), name='pool_tiles')
pool_water = b3d.water((0.35, 0.88, 0.90), density=0.6, name='pool_water')
sea = b3d.preset('glass', name='sea')                                                      # a clear surface: the bed gives the colour
next(x for x in sea.node_tree.nodes if x.type == 'BSDF_PRINCIPLED').inputs['IOR'].default_value = 1.33
deep = b3d.preset('gloss_plastic', rgba=(0.004, 0.018, 0.03, 1), name='sea_far')
next(x for x in deep.node_tree.nodes if x.type == 'BSDF_PRINCIPLED').inputs['Roughness'].default_value = 0.08   # a long sun path
lamp_glow = b3d.preset('ceramic', rgba=(1.0, 0.72, 0.42, 1), name='lamp_glow', emission=6.0)
downlight = b3d.preset('ceramic', rgba=(1.0, 0.8, 0.55, 1), name='downlight', emission=25.0)
fire = b3d.preset('matte_plastic', rgba=(1.0, 0.45, 0.12, 1), name='fire', emission=12.0)
b3d.wear([facade, paving, wall_stone], breakup=0.25, grime=0.4)
b3d.wear([soil, hillside, sand], breakup=0.15, patches=0.15)
b3d.wear([teak, oak], breakup=0.2)

# ================================================================ 4. ground, sea, mountains, sky (the real place: from frame 80)
bed = b3d.seabed(sand, deep=(0.008, 0.20, 0.24), depth=2.2)                              # sand at the edge, teal 2 m down
near = b3d.heightfield('land', land, (-140, 160), (-90, 110), step=1.5, mat=hillside)
far = b3d.heightfield('hills', land, (-400, 600), (110, 900), step=8.0, mat=hillside)    # same function: the seam matches
for g in (near, far):
    g.data.materials.append(bed)
    for p in g.data.polygons:
        p.material_index = 1 if p.center.z < -0.15 else 0                                    # beach and sea bed
sea_obj = b3d.ocean(size=500, z=0.0, frames=N, waves=0.6, mat=sea)
b3d.ripples([pool_water], N, waves=((1.2, 0.02),))
b3d.ripples([sea, deep], N, waves=((4.0, 0.35), (0.7, 0.07)))                                                                # glints of the lamps and of the sun
sea_obj.location = (-50, -40, 0)                                                           # covers x -300..200, y -290..210
ring = bpy.data.meshes.new('sea_far')
ring.from_pydata([(-300, -290, -0.05), (200, -290, -0.05), (200, 210, -0.05), (-300, 210, -0.05),
                  (-12000, -12000, -0.05), (12000, -12000, -0.05), (12000, 12000, -0.05), (-12000, 12000, -0.05)], [],
                 [(4, 5, 1, 0), (5, 6, 2, 1), (6, 7, 3, 2), (7, 4, 0, 3)])                 # to the horizon, around the sea slab
ring.materials.append(deep)
far_water = bpy.data.objects.new('sea_far', ring)
bpy.context.scene.collection.objects.link(far_water)
ridge = b3d.terrain('range', (600, 6800, -1), size=(9000, 2400), height=750, mat=far_rock, rise=2600, seed=7,
                    segments=(180, 48), feature=1100)                                     # low at its left end: the sun sets there
peak = b3d.terrain('mountain', (1500, 3600, -1), size=(3200, 1800), height=400, mat=far_rock, rise=800, seed=3,
                   segments=(160, 90), feature=520)
sky, sky_tint = b3d.hdri('the_sky_is_on_fire', strength=1.5, sun_toward=SUN, seen=0.42)       # 1.0 left the land dark; seen 0.4 burnt 2.5 %
sun_disc, sun_lamp = b3d.sun(toward=SUN, elevation=1.6, size=0.5, strength=14.0, color=(1.0, 0.42, 0.12), lamp=0.0)   # 1: a grey ball
sun_lamp.rotation_euler = Vector((0.5, -1.0, -0.17)).to_track_quat('-Z', 'Y').to_euler()     # 9 deg up: at the disc's 1.6 the hill hides it
key_light = b3d.light('SUN', energy=0.0, kelvin=2900)            # film light: the sun sets behind the house, whose shadow covers the deck
key_light.rotation_euler = Vector((1.0, 0.5, -0.17)).to_track_quat('-Z', 'Y').to_euler()     # low, from the left, raking
b3d.key(key_light.data, 'energy', [(1, 0.0), (80, 0.0), (100, 2.6)])
opening = b3d.void((0.008, 0.03, 0.08))
b3d.key(opening, 'default_value', [(1, 1.0), (80, 1.0), (100, 0.0)])
b3d.key(sky, 'default_value', [(1, 0.6), (76, 0.6), (100, 1.5)])                           # model stage: a dim, cool light
b3d.key(sky_tint, 'default_value', [(1, (0.55, 0.7, 1.0, 1)), (76, (0.55, 0.7, 1.0, 1)), (100, (0.93, 1.0, 0.88, 1))])   # less magenta
b3d.key(sun_lamp.data, 'energy', [(1, 0.0), (80, 0.0), (100, 9.0)])
for o in (near, far, sea_obj, far_water, ridge, peak, sun_disc):
    b3d.key(o, 'hide_render', [(1, True), (79, True), (80, False)], interp='CONSTANT')
for g in (near, far):                                                                      # the land rises from the paper
    b3d.key(g, 'scale', [(1, (1, 1, 0.001)), (80, (1, 1, 0.001)), (96, (1, 1, 1))])


# ================================================================ 5. the villa: terraces, pavilions, pool, stairs, dock
def slab(name, x0, x1, y0, y1, z0, z1, side=None, top=None):
    """A block from (x0, y0, z0) to (x1, y1, z1); its top face can take another material (paving, soil)."""
    ob = b3d.box(name, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), side)
    if top:
        ob.data.materials.append(top)
        for p in ob.data.polygons:
            p.material_index = 1 if p.normal.z > 0.5 else 0
    return ob


parts = []                                                       # (object, frame it rises at)
garden = [slab('garden_low', *TERRACES[0][:4], -3, 2.2, wall_stone, soil), slab('garden_high', *TERRACES[1][:4], -3, 4.3, wall_stone, soil)]
deck = slab('deck', -30, 46, 16, 36, -3, 6.5, wall_stone, paving)
for name, (x0, x1, y0, y1, z0) in {'pool': (*POOL, 5.0), 'basin': (POOL[0], POOL[1], 17.3, 18.25, 6.0),
                                   'edge': (POOL[0], POOL[1], 18.2, 18.55, 6.43)}.items():
    cut = b3d.box(name + '_cut', ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + 7.0) / 2), (x1 - x0, y1 - y0, 7.0 - z0))
    cut.hide_render = True
    dig = deck.modifiers.new(name, 'BOOLEAN')
    dig.object, dig.operation = cut, 'DIFFERENCE'
built = [deck, slab('terrace', -26, 20, 31, 46, 6.4, 7.4, wall_stone, paving)]
built += [slab(f'step{k}', -26, 20, 31 - 0.4 * (k + 1), 31 - 0.4 * k, 6.4, 7.1 - 0.3 * k, wall_stone, paving) for k in range(2)]
copings = [slab('coping', x0 - 0.1, x1 + 0.1, y0 - 0.12, y0 + 0.35, z, z + 0.08, paving) for x0, x1, y0, _, z in TERRACES[:3]]
paths = [slab('path', -28, 34, y0, y1, z, z + 0.03, gravel) for y0, y1, z in ((5.8, 7.2, 2.2), (12.4, 13.6, 4.3))]
parts += [(o, 8) for o in built]
# pool: tiled liner, steps at both ends, water over the front edge into the basin
x0, x1, y0, y1 = POOL
liner_parts = [slab('pool_floor', x0, x1, y0, y1, 5.0, 5.04, liner), slab('pool_back', x0, x1, y1 - 0.04, y1, 5.04, 6.5, liner),
               slab('pool_front', x0, x1, y0, y0 + 0.04, 5.04, 6.43, liner), slab('pool_left', x0, x0 + 0.04, y0 + 0.04, y1 - 0.04, 5.04, 6.5, liner),
               slab('pool_right', x1 - 0.04, x1, y0 + 0.04, y1 - 0.04, 5.04, 6.5, liner), slab('basin_floor', x0, x1, 17.3, 18.2, 6.0, 6.03, liner)]
for k in range(3):                                               # steps that touch, never overlap (no shared visible face)
    liner_parts += [slab('pool_step', x1 - 0.45 * (k + 1), x1 - 0.45 * k - (0.05 if k == 0 else 0), 19.5, 24.5, 5.04, 6.15 - 0.35 * k, liner),
                    slab('pool_step', x0 + 0.45 * k + (0.05 if k == 0 else 0), x0 + 0.45 * (k + 1), 19.5, 24.5, 5.04, 6.15 - 0.35 * k, liner)]
waters = [slab('pool_water', x0 + 0.042, x1 - 0.042, 18.3, y1 - 0.042, 5.042, 6.47, pool_water),     # 2 mm off every tile
          slab('basin_water', x0 + 0.002, x1 - 0.002, 17.302, 18.198, 6.032, 6.2, pool_water)]
parts += [(o, 12) for o in liner_parts] + [(o, 18) for o in waters]
for o in waters:
    o.visible_shadow = False                                     # or the pool floor gets no light (Cycles: no caustics)
# lounge with a fire, loungers, dining table (blocks: they read at 60 m)
lounge = [slab('lounge', -24, -11.5, 19, 27, 6.45, 6.95, wall_stone, paving), slab('fire_pit', -18.55, -16.95, 22.2, 23.8, 6.95, 7.3, wall_stone, fire)]


def sofa(cx, cy, w, d, back):
    """A low outdoor sofa: base and seat cushion, a backrest on the side `back` ('-x', '+x', '+y')."""
    out = [slab('sofa', cx - w / 2, cx + w / 2, cy - d / 2, cy + d / 2, 6.95, 7.3, fabric),
           slab('seat', cx - w / 2 + 0.05, cx + w / 2 - 0.05, cy - d / 2 + 0.05, cy + d / 2 - 0.05, 7.3, 7.42, cushion)]
    bx = {'-x': (cx - w / 2, cx - w / 2 + 0.22, cy - d / 2, cy + d / 2), '+x': (cx + w / 2 - 0.22, cx + w / 2, cy - d / 2, cy + d / 2),
          '+y': (cx - w / 2, cx + w / 2, cy + d / 2 - 0.22, cy + d / 2)}[back]
    return out + [slab('backrest', *bx, 7.42, 7.75, fabric)]


lounge += sofa(-21.2, 23, 0.9, 3.4, '-x') + sofa(-14.3, 23, 0.9, 3.4, '+x') + sofa(-17.75, 25.9, 3.4, 0.9, '+y')
loungers = []
for x in (15.0, 16.4, 17.8):
    loungers += [slab('lounger', x - 0.4, x + 0.4, 20.5, 22.6, 6.5, 6.78, teak), slab('mattress', x - 0.36, x + 0.36, 20.55, 22.0, 6.78, 6.86, cushion),
                 slab('lounger_back', x - 0.36, x + 0.36, 22.0, 22.55, 6.78, 7.2, cushion)]
dining = [slab('table', 0.5, 3.5, 27.9, 29.1, 7.2, 7.26, teak)] + [slab('table_leg', a, a + 0.1, b, b + 0.1, 6.5, 7.2, teak)
                                                                   for a in (0.6, 3.3) for b in (28.0, 28.9)]
dining += [slab('chair', 0.7 + 0.75 * k, 1.15 + 0.75 * k, yy - 0.22, yy + 0.22, 6.5, 6.95, fabric) for k in range(4) for yy in (27.5, 29.5)]
parts += [(o, 14) for o in lounge[:2]]


def pavilion(name, x0, x1, y0, y1, z, height, bays, frame0):
    """A flat-roofed stone pavilion: floor, back and side walls, piers between full-height glazed bays, a roof slab with
    a parapet and a planted bed along its front edge. Returns (rooms' centres, roof top z)."""
    zt = z + height
    step = (x1 - x0) / bays
    walls = [slab(f'{name}_floor', x0 + 0.4, x1 - 0.4, y0 + 0.4, y1 - 0.4, z, z + 0.03, oak),
             slab(f'{name}_back', x0, x1, y1 - 0.4, y1, z, zt, facade), slab(f'{name}_left', x0, x0 + 0.4, y0, y1 - 0.4, z, zt, facade),
             slab(f'{name}_right', x1 - 0.4, x1, y0, y1 - 0.4, z, zt, facade)]
    walls += [slab(f'{name}_pier', x0 + k * step - 0.3, x0 + k * step + 0.3, y0 - 0.35, y0 + 0.35, z, zt, facade) for k in range(bays + 1)]
    for o in walls:
        parts.append((o, frame0 + 18 * (o.location.x - HOUSE[0]) / 72))
    roof = [slab(f'{name}_roof', x0 - 1, x1 + 1, y0 - 1.4, y1 + 0.4, zt, zt + 0.38, facade),
            slab(f'{name}_parapet', x0 - 1, x1 + 1, y1 + 0.2, y1 + 0.4, zt + 0.38, zt + 0.62, facade),
            slab(f'{name}_bed', x0 - 0.6, x1 + 0.6, y0 - 1.1, y0 + 0.9, zt + 0.38, zt + 0.8, facade, soil)]
    parts.extend((o, frame0 + 10 + 4 * k) for k, o in enumerate(roof))
    for k in range(bays):
        w = b3d.window((x0 + (k + 0.5) * step, y0, z + height / 2), step - 0.6, height, facing='-y', cols=2, frame=0.05,
                       depth=0.08, mat=frames, glass=glass)
        for o in w.children:
            parts.append((o, frame0 + 14 + 18 * k / bays))
        for dx in (-(step - 0.6) / 2 + 0.4, (step - 0.6) / 2 - 0.4):                           # sheer curtains at each side
            parts.append((slab('curtain', x0 + (k + 0.5) * step + dx - 0.35, x0 + (k + 0.5) * step + dx + 0.35, y0 + 0.45, y0 + 0.5,
                               z + 0.05, zt - 0.1, sheer), frame0 + 20))
    return zt + 0.38


roof_z = pavilion('house', *HOUSE, 7.4, 3.8, 10, 16)
roof_q = pavilion('guest', *GUEST, 6.5, 3.6, 3, 24)
house_extra = [slab('stair_head', -1, 4, 39.5, 44.5, roof_z, roof_z + 2.4, facade), slab('link', 20.3, 23.7, 31.5, 36, 6.45, 8.8, facade)]
house_extra += [slab('partition', xc - 0.1, xc + 0.1, 36.4, 45.6, 7.43, 11.2, plaster) for xc in (-16.8, -7.6, 1.6, 10.8)]
parts += [(house_extra[0], 36), (house_extra[1], 28)] + [(o, 22) for o in house_extra[2:]]


def flight(name, x0, x1, y_top, z_top, y_end, z_end, cheeks=True):
    """A straight stair down towards -y, from (y_top, z_top) to (y_end, z_end); steps solid down to z = -1 (they stand on
    the plan as a model before the gardens rise), stepped side walls. The last step is the ground itself (no shared face)."""
    n = max(2, round((z_top - z_end) / 0.17))
    rise, tread, out = (z_top - z_end) / n, (y_top - y_end) / n, []
    for k in range(n - 1):
        y1 = y_top - tread * k
        out.append(slab(f'{name}{k}', x0, x1, y1 - tread, y1, -1.0, z_top - rise * (k + 1), wall_stone, paving))
        if cheeks:
            out += [slab(f'{name}_side', a, b, y1 - tread, y1, -1.0, z_top - rise * (k + 1) + 0.45, wall_stone) for a, b in ((x0 - 0.3, x0), (x1, x1 + 0.3))]
    return out


stairs = flight('s1a', -29.5, -27.5, 16, 6.5, 11, 4.3) + flight('s1b', -29.5, -27.5, 10, 4.3, 5.2, 2.2) + \
    flight('s1c', -29.5, -27.5, 3, 2.2, -0.6, 0.6, cheeks=False)
dock_stair = flight('s2', 33, 35.5, 16, 6.5, -3, 0.6)
dock = [slab('dock', a[0], b[0], a[1], b[1], 0.45, 0.65, teak) for a, _, b, _ in DOCK]
dock += [slab('post', x - 0.11, x + 0.11, y - 0.11, y + 0.11, -3, 0.45, teak) for x in (31.7, 34.25, 36.8) for y in (-7.5, -5.8)]
parts += [(o, 20 + 8 * k / len(stairs)) for k, o in enumerate(stairs)] + [(o, 24 + 10 * k / len(dock_stair)) for k, o in enumerate(dock_stair)]
parts += [(o, 34) for o in dock] + [(copings[2], 36)]

# rooms: real furniture (Poly Haven), warm lamps, downlights in the ceiling
furniture, lamps, rooms = [], [], []                         # (light, watts): lamps switch on at dusk, rooms glow in the model too
models = {k: b3d.model(k, (0, 0, -60)) for k in ('sofa_03', 'modern_coffee_table_01', 'modern_arm_chair_01', 'dining_table',
                                                  'modern_ceiling_lamp_01', 'potted_plant_02')}
place = lambda k, x, y, z, turn=0.0: furniture.append(b3d.instance(models[k], (x, y, z), turn=turn))
for xc, use, mood in zip(ROOMS, ('lounge', 'dining', 'lounge', 'kitchen', 'bed'), (0.55, 0.9, 0.4, 0.7, 0.12)):   # no two rooms alike
    if use == 'lounge':
        place('sofa_03', xc, 44.1, 7.43, 180); place('modern_coffee_table_01', xc, 41.9, 7.43)
        place('modern_arm_chair_01', xc - 1.9, 40.0, 7.43, 210); place('modern_arm_chair_01', xc + 1.9, 40.0, 7.43, 150)
        place('potted_plant_02', xc + 2.6, 45.0, 7.43)
    elif use == 'dining':
        place('dining_table', xc, 41.2, 7.43, 90); place('modern_ceiling_lamp_01', xc, 41.2, 11.2 - 1.19)
    elif use == 'kitchen':
        furniture += [slab('island', xc - 1.8, xc + 1.8, 40.4, 41.5, 7.43, 8.35, counter), slab('counter', xc - 3.6, xc + 3.6, 45.0, 45.6, 7.43, 8.35, counter)]
    else:
        furniture += [slab('bed', xc - 1.0, xc + 1.0, 41.8, 44.0, 7.43, 7.95, cushion), slab('headboard', xc - 1.2, xc + 1.2, 44.0, 44.15, 7.43, 8.6, fabric)]
        furniture += [slab('pillow', xc + dx - 0.4, xc + dx + 0.4, 43.4, 43.9, 7.95, 8.1, cushion) for dx in (-0.5, 0.5)]
    rooms.append((b3d.light('AREA', (xc, 41.0, 11.05), energy=0, size=3.6, size_y=7.5, kelvin=4000), 950 * mood))
    furniture += [b3d.disc('downlight', (xc + dx, 41.0 + dy, 11.19), 0.07, 0.01, downlight, segments=16) for dx in (-1.6, 1.6) for dy in (-2.5, 2.5)]
place('sofa_03', 31.0, 34.6, 6.53, 180); place('potted_plant_02', 36.8, 34.8, 6.53)
furniture += [slab('bed', 34.4, 36.6, 30.8, 33.0, 6.53, 7.05, cushion)]
for x, y in ((-10.5, 28.5), (-10.5, 30), (14.5, 28.8), (21.5, 24.5), (21.5, 18), (-25.5, 18.5), (-9.5, 26.5), (39.5, 24.8), (24.5, 24.8)):
    place('potted_plant_02', x, y, 6.5, rnd.uniform(0, 360))       # pots give the deck its scale
place('potted_plant_02', -24.6, 33.0, 7.4); place('potted_plant_02', 18.6, 33.0, 7.4)
for xc, mood in ((26.3, 0.6), (31.0, 0.15), (35.7, 0.45)):
    rooms.append((b3d.light('AREA', (xc, 31.0, 10.0), energy=0, size=3.6, size_y=8.0, kelvin=4000), 800 * mood))
furniture += lounge[2:] + loungers + dining
for k, o in enumerate(furniture):
    parts.append((o, 46 + 14 * k / len(furniture)))
for m in models.values():
    for o in (m, *m.children_recursive):
        o.hide_render = True                                      # sources out of shot; their copies render

for obj, fr in parts:                                             # everything rises from the plan (flat first, then up)
    b3d.appear(obj, round(fr), length=14, mode='drop' if obj in furniture else 'grow', children=obj.type == 'EMPTY')
for obj in garden + paths + copings[:2]:                          # the gardens rise with the land, at dusk
    b3d.appear(obj, 80, length=14, mode='grow')
soft = [o for o, _ in parts if o.type == 'MESH' and o.data.materials and o.data.materials[0] in (fabric, cushion)]
b3d.bevel(soft, width=0.035, segments=4)                           # cushions are round, stone is not
b3d.bevel([o for o, _ in parts if o.type == 'MESH' and o not in soft and min(o.dimensions) > 0.06] + garden, width=0.015)

# ================================================================ 6. the planting (real models + built plants)
roots = {k: b3d.model(k, (0, 0, -60)) for k in ('island_tree_01', 'searsia_lucida', 'rock_moss_set_02', 'namaqualand_boulder_05',
                                                 'namaqualand_boulder_03')}
olive = b3d.parts(roots['island_tree_01'])[0]                     # a Mediterranean tree with a twisted trunk: our olive
b3d.tint([olive], hue=0.03, saturation=0.55, value=1.7, vary=0.15, skip=('branches',))   # silver-green leaves
shrub = b3d.parts(roots['searsia_lucida'])                        # three dense shrubs
b3d.tint(shrub, saturation=0.8, value=1.4, vary=0.25)
stones = [p for k in ('rock_moss_set_02', 'namaqualand_boulder_05', 'namaqualand_boulder_03') for p in b3d.parts(roots[k])]
b3d.tint(stones, saturation=0.3, value=1.0, vary=0.3)           # pale limestone, as on that coast
cypress = [b3d.plant('cypress', h, seed=k) for k, h in enumerate((9.0, 12.0, 15.0))]
lav = b3d.plant('spike', 0.6, seed=5, bloom=(0.17, 0.14, 0.25))                              # lavender
box_bush = b3d.plant('bush', 0.9, width=1.7, seed=6, leaf=(0.10, 0.16, 0.055))                                     # box hedges
olive.data.transform(Matrix.Translation((0, 0, -0.3)))          # the scan stands on a pale disc of its own ground: buried
s.note('olive_size_m', [round(v, 1) for v in b3d.bounds([olive])[1]])
s.note('stones', len(stones))
sweep_at = lambda x: 84 + 18 * min(max((x + 90) / 250, 0.0), 1.0)                          # things grow as the sweep passes
growing = []
for k, (x, y, sc) in enumerate(olives):
    t = b3d.instance(olive, (x, y, ground_z(x, y)), turn=rnd.uniform(0, 360), scale=sc)
    growing.append((t, sweep_at(x) + rnd.uniform(0, 4), 'grow'))
    if k < SITE_OLIVES:                                           # garden trees lit from below at night
        lamps.append((b3d.light('SPOT', (x + 1.2, y - 1.2, ground_z(x, y) + 0.3), energy=0, size=0.1, kelvin=2700,
                                target=(x, y, ground_z(x, y) + 3.5)), 60))
for x, y, sc in cypresses:
    tree = b3d.instance(rnd.choice(cypress), (x, y, ground_z(x, y)), turn=rnd.uniform(0, 360), scale=sc)
    tree.rotation_euler.x = math.radians(rnd.uniform(-3, 3))       # none perfectly upright
    growing.append((tree, sweep_at(x) + rnd.uniform(0, 4), 'grow'))
for x, y in shrubs:
    growing.append((b3d.instance(rnd.choice(shrub), (x, y, ground_z(x, y)), turn=rnd.uniform(0, 360), scale=rnd.uniform(0.8, 1.4)),
                    sweep_at(x) + 4, 'grow'))
for x, y in lavender:
    growing.append((b3d.instance(lav, (x, y, ground_z(x, y)), turn=rnd.uniform(0, 360), scale=rnd.uniform(0.85, 1.15)), sweep_at(x) + 6, 'grow'))
for x, y in hedges + [(x, 35.9) for x in range(-24, 19, 1)] + [(x, 26.0) for x in range(25, 38)]:
    z = roof_z + 0.42 if y == 35.9 else roof_q + 0.42 if y == 26.0 else ground_z(x, y)
    growing.append((b3d.instance(box_bush, (x, y, z), turn=rnd.uniform(0, 360), scale=rnd.uniform(0.85, 1.1)), sweep_at(x) + 6, 'grow'))
for x, y, size in rocks:
    growing.append((b3d.instance(rnd.choice(stones), (x, y, land(x, y) - 0.3 * size), turn=rnd.uniform(0, 360), scale=size / 1.5),
                    sweep_at(x) - 2, 'pop'))
for obj, fr, mode in growing:
    b3d.appear(obj, round(fr), length=12, mode=mode)
# the far hills: a scattered forest of the same olives and cypresses (thousands of copies of two meshes), and shrubs
# under the trees of the near slopes; nothing below 1 m (sea bed, beach), nothing on the built terraces
forest = b3d.scatter(far, olive, density=0.0, scale=(1.0, 1.6), seed=21, zmin=1.5)
spires = b3d.scatter(far, cypress[2], density=0.0, scale=(0.6, 1.0), seed=22, zmin=1.5)
cover = b3d.scatter(near, roots['searsia_lucida'], density=0.0, scale=(0.5, 1.0), seed=23, zmin=1.0,
                    avoid=[deck, *garden, built[1], *stairs[::4], *dock_stair[::4]], margin=1.5)
for socket, value in ((forest, 0.014), (spires, 0.0007), (cover, 0.03)):
    b3d.key(socket, 'default_value', [(1, 0.0), (88, 0.0), (104, value)])
for o in [lav, box_bush, *stones, cypress[0], cypress[1]] + [x for r in roots.values() for x in (r, *r.children_recursive)]:
    o.hide_render = True                  # sources out of shot; scattered sources stay renderable: scatter hides them itself

# ================================================================ 7. lights of the evening
for x0, x1, y, z in ((-35, 47, 2.95, 1.2), (-31, 43, 9.95, 3.4), (-29, 45, 15.95, 5.6)):     # wall lights on every terrace
    for x in range(int(x0) + 2, int(x1), 5):
        if free(x, y + 0.1) or y > 15:
            b3d.appear(slab('wall_light', x - 0.09, x + 0.09, y - 0.06, y, z, z + 0.08, lamp_glow), 82, length=4, mode='pop')
            lamps.append((b3d.light('POINT', (x, y - 0.3, z), energy=0, size=0.05, kelvin=2700), 14))
for k in range(0, len(dock_stair), 12):                            # lamps on the stair walls, on the paths, at the dock
    o = dock_stair[k + 1]
    lamps.append((b3d.light('POINT', (o.location.x, o.location.y, o.location.z + o.dimensions.z / 2 + 0.25), energy=0, size=0.05, kelvin=2700), 10))
for x, y, z in [(x, y, 2.25) for x in range(-26, 34, 6) for y in (5.65, 7.35)] + [(x, y, 4.35) for x in range(-26, 34, 6) for y in (12.25, 13.75)] + \
        [(31.6, -7.6, 0.65), (36.9, -7.6, 0.65)]:
    b3d.appear(b3d.disc('bollard', (x, y, z + 0.22), 0.06, 0.44, lamp_glow, segments=12), 92, length=6, mode='grow')
    lamps.append((b3d.light('POINT', (x, y, z + 0.5), energy=0, size=0.04, kelvin=2700), 9))
for x in (-6, 0, 6, 11):                                           # pool lights and the water's own glow
    for y in (18.75, 25.25):
        lamps.append((b3d.light('POINT', (x, y, 5.9), energy=0, size=0.08, color=(0.75, 0.95, 1.0)), 150))
pool_glow = b3d.light('AREA', (2, 22, 5.1), (180, 0, 0), energy=0, size=21, size_y=6.5, color=(0.5, 0.9, 1.0))
b3d.key(pool_glow.data, 'energy', [(1, 0), (18, 0), (28, 260), (76, 260), (92, 20), (118, 260)])   # the model's pool reads blue, as on the plan
lamps.append((b3d.light('POINT', (-17.75, 23, 7.6), energy=0, size=0.3, color=(1.0, 0.5, 0.2)), 150))
for lp, watts in lamps:
    b3d.key(lp.data, 'energy', [(1, 0), (96, 0), (118, watts)])
for lp, watts in rooms:                                           # the white model's rooms read lit through its glass, as GoMore's
    b3d.key(lp.data, 'energy', [(1, 0), (30, 0), (44, 0.35 * watts), (76, 0.35 * watts), (90, 0.15 * watts), (118, watts)])
for m, strength in ((lamp_glow, 6.0), (downlight, 25.0), (fire, 12.0)):
    p = next(x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
    b3d.key(p.inputs['Emission Strength'], 'default_value', [(1, 0.0), (96, 0.0), (118, strength)])

# ================================================================ 8. white model -> real place, lines, camera, post
model_mats = {sl.material for m in models.values() for o in m.children_recursive if o.type == 'MESH' for sl in o.material_slots if sl.material}
built_mats = [facade, paving, wall_stone, soil, gravel, teak, oak, plaster, frames, fabric, cushion, sheer, counter, liner,
              lamp_glow, downlight, fire, *model_mats]
sweeps = [b3d.reveal(built_mats, front=-90, axis=(1, 0.25, 0), soft=35.0, clay=(0.86, 0.87, 0.9, 1)),
          b3d.reveal([hillside, bed, far_rock], front=-90, axis=(1, 0.25, 0), soft=35.0, clay=(0.004, 0.012, 0.03, 1))]   # lit by the sunset, a lighter navy turned electric blue
for sw in sweeps:                                                   # a wide soft front: reads as a dissolve, left to right
    b3d.key(sw, 'default_value', [(1, -90), (76, -90), (100, 160), (104, 9000)])
ground_objs = [sheet, near, far, sea_obj, far_water, ridge, peak, sun_disc]
s.lines(color=(0.8, 0.9, 1.0), thickness=1.2, alpha=[(1, 1.0), (62, 1.0), (78, 0.0)], exclude=ground_objs + waters)
haze = s.haze(color=(0.25, 0.27, 0.4), start=150, depth=4000, amount=0.0)                  # dusk distance: dark blue-violet ranges
b3d.key(haze, 'default_value', [(1, 0.0), (80, 0.0), (100, 0.5)])
b3d.camera(path=[(1, (8, -18, 105)), (72, (8, -45, 58)), (N, (5, -50, 26))],    # plan seen from above -> drone view from the sea
           target=[(1, (8, 22, 0)), (72, (8, 25, 2)), (N, (8, 60, 3.0))], lens=27)   # last: 11 deg down, sky = top fifth
s.note('counts', {'olives': len(olives), 'cypresses': len(cypresses), 'shrubs': len(shrubs), 'lavender': len(lavender),
                  'hedges': len(hedges), 'rocks': len(rocks), 'lamps': len(lamps) + len(rooms)})
s.glow(strength=0.2, threshold=1.5)
s.grade(warm=0.15, contrast=0.05, saturation=1.08)
s.render()
