"""Example transformation (architecture), built on GoMore's home film: on a night-blue ground, a site plan (villa,
pool, trees as circles, shore, dock) grows into a white model with architect's lines; a sweep turns it into the real
villa by the sea (stucco, teak, stone, glass, lit pool, furnished lit living room), the void opens onto a sunset over
mountains, gardens grow, lamps come on, the camera comes down from the plan to a drone view from the sea.
144 frames (12 s at 12 renders a second).
Tools shown: box, disc, window, bevel, wear, marks, terrain, appear(hide=False), s.lines(exclude=), s.grade, reveal, void,
hdri(sun_toward=), light(kelvin), model, instance, scatter (a forest of whole tree models), ocean, haze, glow, frame,
camera(shift_y).
Change the volumes, the materials and the site: the rest adapts.

    python rendre.py exemple_transformation.py <dest> --qualite essai --images 1,40,80,104,144
    python rendre.py exemple_transformation.py <dest> --sortie video
"""
import math
import os
import random
import sys

sys.path.insert(0, os.environ.get('B3D_LIB', os.path.dirname(os.path.abspath(__file__))))
import b3d  # noqa: E402

N = 144
s = b3d.Scene(frames=N, exposure=0.7, look='Medium High Contrast')   # dusk: the sky lights everything softly
random.seed(4)
SHORE = -20.0                                             # the plateau ends here, the sea starts below (metres)

# ---------------------------------------------------------------- materials (Poly Haven, ambientCG: CC0) and presets
stone = b3d.pbr('stone_tiles_03', scale=0.5)[0]
stucco = b3d.pbr('white_stucco', scale=0.5)[0]
teak = b3d.pbr('teak_veneer', scale=0.8)[0]
oak_floor = b3d.pbr('oak_veneer_01', per_object=True, rough=(0.2, 0.45))[0]
concrete = b3d.pbr('brushed_concrete_04', scale=0.4)[0]
cliff = b3d.pbr('rock_face_03', scale=0.15)[0]
lawn = b3d.pbr('acg:Grass004', scale=0.35, rough=(0.75, 1.0), tint=(1.15, 0.8))[0]   # grass is matte, a deeper green
meadow = b3d.pbr('aerial_grass_rock', scale=0.04, rough=(0.8, 1.0))[0]  # photographed from above: right for hills seen from the air
frame_mat = b3d.preset('black_metal', rgba=(0.035, 0.03, 0.025, 1), name='frames')
glass = b3d.preset('window', name='window_glass')
tiles = b3d.preset('ceramic', rgba=(0.55, 0.78, 0.8, 1), name='pool_tiles')
water = b3d.preset('glass', rgba=(0.6, 0.85, 0.88, 1), name='pool_water')
sea = b3d.preset('glass', rgba=(0.55, 0.85, 0.85, 1), name='sea')
sand = b3d.pbr('aerial_beach_01', scale=0.05)[0]
sea_far = b3d.preset('gloss_plastic', rgba=(0.012, 0.04, 0.05, 1), name='sea_far')
for m in (water, sea, sea_far):
    next(x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED').inputs['IOR'].default_value = 1.33
b3d.wear([stucco, concrete, stone], breakup=0.25, grime=0.5)   # weathered corners, no flat roughness
b3d.wear([teak, oak_floor, cliff], breakup=0.2)
b3d.wear([lawn, meadow], breakup=0.15, patches=0.18)                    # no visible repeat over 100 m of grass

# ---------------------------------------------------------------- site: a lawn plateau on the shore, cliff, sea to the horizon
plateau = b3d.box('lawn', (40, SHORE + 85, -0.05), (160, 170, 0.1), lawn)          # a headland: sea in front and on the left
cliff_wall = b3d.box('cliff', (40, SHORE + 84.6, -1.75), (160.5, 170, 3.3), cliff)
hills = b3d.terrain('hills', (80, 150, -0.3), size=(140, 240), height=14, mat=meadow, rise=70, seed=2)   # ~1.7 deg from the camera: mountains show above   # right and behind only: the sun sets over open sea
sea_obj = b3d.ocean(size=400, z=-3.4, frames=N, waves=0.5, mat=sea)
sea_obj.location = (-60, -60, -3.4)                                  # covers the front and the bay on the left
seabed = b3d.box('seabed', (-60, -60, -6.0), (400, 400, 0.2), sand)  # sand under clear shallow water reads turquoise
far_obj = b3d.disc('sea_far', (0, 0, -4.0), 5000.0, 0.02, sea_far, segments=64)   # flat water to the horizon
rocks_far = b3d.pbr('aerial_rocks_02', scale=0.004)[0]
mountains = b3d.terrain('mountains', (1800, 3600, -4.5), size=(3000, 1000), height=320, mat=rocks_far, rise=300, seed=7,
                        segments=(160, 60), feature=600)   # ~4 km, ~4-6 deg: above the wooded hill, azimuth 50-85, right of the sun (95)
rock = b3d.model('boulder_01', (0, 0, -60))
shore = [(x, SHORE - random.uniform(0.3, 2.0)) for x in [-40 + 2.2 * k for k in range(46)]]
shore += [(-40 - random.uniform(0.3, 2.0), y) for y in [SHORE + 2.2 * k for k in range(1, 37)]]
rocks = [b3d.instance(rock, (x, y, -3.4), turn=random.uniform(0, 360), scale=random.uniform(1.2, 2.2)) for x, y in shore]   # boulders hide the foot of the cliff
dock = [b3d.box('dock', (10, SHORE - 14, -2.55), (2.6, 20, 0.18), teak)]
dock += [b3d.box('post', (10 + sx * 1.15, SHORE - 5.5 - 4 * k, -3.2), (0.2, 0.2, 1.3), teak) for k in range(5) for sx in (-1, 1)]
stairs = [b3d.box(f'stair{k}', (10, SHORE + 0.15 - 0.3 * k, -0.085 - 0.17 * k), (1.8, 0.3, 0.17), stone) for k in range(15)]

# ---------------------------------------------------------------- the villa: (object, frame it grows at)
terrace = b3d.box('terrace', (0, -1, 0.25), (26, 16, 0.5), stone)
cut = b3d.box('pool_cut', (8.5, -4.5, 0.35), (7.0, 3.4, 0.6), stone)   # digs the pool into the terrace
cut.hide_render = True
dig = terrace.modifiers.new('pool', 'BOOLEAN')
dig.object, dig.operation = cut, 'DIFFERENCE'
parts = [(terrace, 6)]
parts += [(b3d.box(f'step{k}', (-6, -9.15 - 0.35 * k, 0.5 - 0.17 * (k + 1)), (5, 0.35, 0.17), stone), 8) for k in range(3)]
gf = [b3d.box('gf_back', (-2, 6.0, 2.1), (12.5, 0.25, 3.2), stucco), b3d.box('gf_left', (-8.15, 2.5, 2.1), (0.25, 7.25, 3.2), stucco),
      b3d.box('gf_right', (4.15, 2.5, 2.1), (0.25, 7.25, 3.2), stucco), b3d.box('gf_floor', (-2, 2.5, 0.52), (12.1, 6.9, 0.04), oak_floor)]
parts += [(o, 12) for o in gf]
parts += [(b3d.box('roof_low', (-1.5, 2.3, 3.85), (14, 9.2, 0.3), concrete), 20)]
up = [b3d.box('up_back', (2, 6.0, 5.5), (10.5, 0.25, 3.0), teak), b3d.box('up_left', (-3.15, 3.0, 5.5), (0.25, 6.25, 3.0), teak),
      b3d.box('up_right', (7.15, 3.0, 5.5), (0.25, 6.25, 3.0), teak)]
parts += [(o, 26) for o in up]
parts += [(b3d.box('roof_high', (2, 2.8, 7.15), (11.6, 8.0, 0.3), concrete), 32)]
for k in range(16):                                       # teak fins in front of the upper glazing
    parts.append((b3d.box('fin', (-2.85 + k * 0.66, -0.55, 5.5), (0.07, 0.4, 3.0), teak), 36))
pool = [b3d.box('pool_floor', (8.5, -4.5, 0.06), (7.0, 3.4, 0.02), tiles), b3d.box('pool_water', (8.5, -4.5, 0.42), (7.0, 3.4, 0.02), water)]
pool += [b3d.box('coping', c, sz, stone) for c, sz in (((8.5, -2.65, 0.53), (7.6, 0.3, 0.06)), ((8.5, -6.35, 0.53), (7.6, 0.3, 0.06)),
                                                          ((4.85, -4.5, 0.53), (0.3, 3.4, 0.06)), ((12.15, -4.5, 0.53), (0.3, 3.4, 0.06)))]
parts += [(o, 30) for o in pool]
parts += [(o, 34) for o in dock + stairs]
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
    b3d.appear(obj, fr, length=14, mode='grow', hide=c.z - size.z / 2 > 1.0 or c.z < -1.0, children=False)

# ---------------------------------------------------------------- gardens (their circles are on the plan from frame 1)
tree = b3d.model('jacaranda_tree', (0, 0, -60))                          # 3.9 M triangles, shared by every copy
s.note('tree_size_m', [round(v, 1) for v in b3d.bounds([tree])[1]])
tree_spots = []
while len(tree_spots) < 18:                                              # around the house, off the terrace, the stairs and each other
    x, y, sc = random.uniform(-36, 45), random.uniform(SHORE + 4, 14), random.uniform(0.3, 0.45)   # 6 to 9 m tall
    if not (abs(x) < 16 and -11 < y < 8) and not (abs(x - 10) < 4 and y < -9) and all((x - a) ** 2 + (y - b) ** 2 > 36 for (a, b), _ in tree_spots):
        tree_spots.append(((x, y), sc))
trees = [b3d.instance(tree, (x, y, 0), turn=random.uniform(0, 360), scale=sc) for (x, y), sc in tree_spots]
forest = b3d.scatter(hills, tree, density=0.0, scale=(0.3, 0.55), seed=5)
b3d.key(forest, 'default_value', [(1, 0.0), (105, 0.0), (120, 0.02)])   # ~34 000 m2 x 0.02 = ~690 trees, once the sweep has passed
cover = b3d.scatter(plateau, tree, density=0.0, scale=(0.06, 0.12), seed=11, within=((0, 0), 45), avoid=[terrace, *stairs, *dock], margin=1.2)
b3d.key(cover, 'default_value', [(1, 0.0), (105, 0.0), (120, 0.05)])     # the same tree at 1.2-2.3 m: leafy shrubs (shrub_02 is bare twigs)
for o in (tree, *tree.children_recursive, rock, *rock.children_recursive):
    o.hide_render = True                                                 # sources out of shot; their copies render
for obj in trees:
    b3d.appear(obj, random.randint(96, 112), length=16, mode='grow')
for obj in rocks:                                                        # after the lines are off: Freestyle would rebuild each copy
    b3d.appear(obj, 86, length=4, mode='pop')
s.note('rock_size_m', [round(v, 1) for v in b3d.bounds([rocks[0]])[1]])

forest_marks = [((random.uniform(20, 140), random.uniform(40, 140)), random.uniform(3.5, 6.0)) for _ in range(110)]   # the planted hills
rect = lambda x, y, w, d: [(x - w / 2, y - d / 2), (x + w / 2, y - d / 2), (x + w / 2, y + d / 2), (x - w / 2, y + d / 2), (x - w / 2, y - d / 2)]
furniture = [rect(-3.5, 4.6, 2.3, 0.95), rect(-3.5, 2.9, 1.2, 0.7), rect(1.8, 3.6, 1.0, 2.0), rect(-7.0, -5.5, 1.6, 1.6),
             rect(5.6, -7.6, 0.8, 0.8), rect(7.6, -7.6, 0.8, 0.8)]                                            # sofa, tables, chairs
b3d.marks(circles=[((x, y), 12 * sc) for (x, y), sc in tree_spots] + forest_marks,   # crown ~ 24 m x scale
          lines=furniture + [[(-40, 150), (-40, SHORE), (120, SHORE)], [(-42.5, 150), (-42.5, SHORE - 2.5), (120, SHORE - 2.5)],
                 [(8.7, SHORE), (8.7, SHORE - 24), (11.3, SHORE - 24), (11.3, SHORE)]], fade=(60, 96))

# ---------------------------------------------------------------- model -> real, void -> sunset, lines fading out
built = [stone, stucco, teak, oak_floor, concrete, frame_mat, glass, water, tiles]
sweeps = [b3d.reveal(built, front=-40, axis=(1, 0.35, 0), soft=4.0),
          b3d.reveal([lawn, meadow, cliff, sea, sea_far, sand, rocks_far], front=-40, axis=(1, 0.35, 0), soft=6.0, clay=(0.03, 0.08, 0.2, 1))]
for sw in sweeps:   # slow across the house, then fast to the far end of the site
    b3d.key(sw, 'default_value', [(1, -40), (60, -40), (96, 40), (110, 240), (114, 6000)])   # then to the far mountains
b3d.hdri('the_sky_is_on_fire', strength=1.0, sun_toward=(-0.09, 1.0))  # sunset over open sea, 22 deg left of the view (half field 27): in frame
opening = b3d.void((0.012, 0.03, 0.07))
b3d.key(opening, 'default_value', [(1, 1.0), (76, 1.0), (104, 0.0)])
ground = [sea_obj, far_obj, plateau, cliff_wall, hills, seabed, mountains]
s.lines(color=(0.78, 0.88, 1.0), thickness=1.3, alpha=[(1, 1.0), (60, 1.0), (84, 0.0)], exclude=ground)
for o in (sea_obj, far_obj, seabed, mountains):
    b3d.key(o, 'hide_render', [(1, True), (59, True), (60, False)], interp='CONSTANT')

# ---------------------------------------------------------------- life: furniture, pots, lamps, pool light
inside = [('sofa_03', (-3.5, 4.6, 0.54), 180), ('modern_coffee_table_01', (-3.5, 2.9, 0.54), 0), ('modern_arm_chair_01', (-0.6, 2.6, 0.54), 230),
          ('modern_ceiling_lamp_01', (-3.5, 2.9, 3.7 - 1.19), 0), ('dining_table', (1.8, 3.6, 0.54), 90)]
outside = [('outdoor_table_chair_set_01', (-7.0, -5.5, 0.5), 20), ('modern_arm_chair_01', (5.6, -7.6, 0.5), 160),
           ('modern_arm_chair_01', (7.6, -7.6, 0.5), 200), ('potted_plant_01', (-12.2, -8.2, 0.5), 0),
           ('potted_plant_02', (3.4, -8.4, 0.5), 40), ('planter_box_02', (-9.6, -8.6, 0.5), 0)]
for k, (ident, loc, turn) in enumerate(inside + outside):
    b3d.appear(b3d.model(ident, loc, turn), 98 + 2 * k, mode='drop')
lamps = [b3d.light('AREA', (x, 3.0, 3.6), (0, 0, 0), energy=0, size=1.6, kelvin=2700) for x in (-5.0, -1.5, 2.0)]
lamps += [b3d.light('AREA', (x, 3.0, 6.9), (0, 0, 0), energy=0, size=1.6, kelvin=2700) for x in (-0.5, 4.5)]
for lp in lamps:
    b3d.key(lp.data, 'energy', [(1, 0), (104, 0), (128, 220)])
garden = [(x, -8.8, 0.5) for x in (-12, -9, -3, 0, 3, 6, 12)]          # terrace front edge (terrace top z = 0.5, y from -9)
garden += [(10 + sx, SHORE + 0.15 - 0.3 * k, -0.17 * k) for k in (0, 4, 8, 12) for sx in (-1.1, 1.1)]   # on stair k (top z = -0.17 k)
bollard = b3d.preset('ceramic', rgba=(1.0, 0.72, 0.42, 1), name='bollard', emission=4.0)
for k, (x, y, z) in enumerate(garden):                                  # small warm lights along the paths, as at dusk
    b3d.appear(b3d.box('bollard', (x, y, z + 0.2), (0.1, 0.1, 0.4), bollard), 104 + k % 6, length=6, mode='grow')
    lp = b3d.light('POINT', (x, y, z + 0.45), energy=0, size=0.05, kelvin=2700)
    b3d.key(lp.data, 'energy', [(1, 0), (104, 0), (124, 25)])
pool_light = b3d.light('AREA', (8.5, -4.5, 0.1), (180, 0, 0), energy=0, size=6.5, size_y=3.0, color=(0.45, 0.9, 1.0))   # faces up
b3d.key(pool_light.data, 'energy', [(1, 0), (104, 0), (128, 400)])

# ---------------------------------------------------------------- camera (plan from above -> drone view from the sea), post
house = volumes[:-len(dock + stairs)]
start, aim = b3d.frame(house, direction=(-0.3, -1, 1.9), lens=35, fill=0.62)
end, aim2 = b3d.frame(house, direction=(-0.3, -1, 0.165), lens=35, fill=0.5)   # 9 deg up, ~51 m away: sea below, horizon at 30 %
b3d.camera(path=[(1, start), (N, end)], target=[(1, aim), (N, aim2)], lens=35, shift_y=0.04)   # frame top at +9.8 deg: sun and mountains in
haze = s.haze(color=(0.95, 0.78, 0.62), start=80, depth=900, amount=0.0)
b3d.key(haze, 'default_value', [(1, 0.0), (76, 0.0), (104, 0.35)])
s.glow(strength=0.25, threshold=1.5)
s.grade(warm=0.3, contrast=0.04, saturation=1.06)   # warmer whites, a soft S-curve: the evening reads
s.render()
