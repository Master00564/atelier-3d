"""Example transformation: on a night-blue void, a plan drawn on a round island grows into a white model with
architect's lines, a sweep turns the model and the island into real materials, shrubs grow, windows light up under a
low warm sun. 144 frames (12 s at 12 renders a second). No horizon, so nothing to fake around the subject.
Tools shown: disc() island, appear('grow', hide=False) from flat footprints (Freestyle draws them as a plan), s.lines()
faded out, reveal() on the building (white clay) and the island (blueprint blue) with one sweep, hdri(background=)
for a void that still gives sky reflections, rig('golden_hour'), instance() for planting, emissive windows keyed on,
frame() push-in. Any building made of boxes or models works the same.

    python rendre.py exemple_transformation.py <dest> --sortie video
"""
import os
import random
import sys

sys.path.insert(0, os.environ.get('B3D_LIB', os.path.dirname(os.path.abspath(__file__))))
import b3d  # noqa: E402
import bpy  # noqa: E402

N = 144
s = b3d.Scene(frames=N, exposure=-0.2, look='Medium High Contrast')

# ---------------------------------------------------------------- materials (Poly Haven, CC0)
stucco = b3d.pbr('white_stucco', scale=0.5)[0]
concrete = b3d.pbr('brushed_concrete_04', scale=0.4)[0]
oak = b3d.pbr('oak_veneer_01', scale=0.6)[0]
pavers = b3d.pbr('stone_pavers', scale=0.35)[0]
grass = b3d.pbr('leafy_grass', scale=0.5, tint=(1.3, 0.7))[0]   # greener, darker than the raw scan
glass = b3d.preset('glass', name='window')
water = b3d.preset('glass', rgba=(0.55, 0.85, 0.9, 1), name='water')
warm = b3d.preset('matte_plastic', rgba=(0.05, 0.04, 0.035, 1), name='interior')   # dark room, lit later
bsdf = next(x for x in warm.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
bsdf.inputs['Emission Color'].default_value = (1.0, 0.68, 0.40, 1)
glow_in = bsdf.inputs['Emission Strength']

# ---------------------------------------------------------------- the house (metres), each part grows from its footprint
island = b3d.disc('island', (0, 2, -0.3), 21, 0.6, grass)   # its top is z = 0
parts = [(b3d.box('plinth', (0, 0, 0.2), (22, 13, 0.4), pavers), 8),
         (b3d.box('ground_floor', (-2.5, 1.0, 1.9), (12, 7, 3.0), stucco), 14),
         (b3d.box('upper_floor', (1.5, 1.5, 4.9), (10, 6, 3.0), oak), 22),
         (b3d.box('roof_low', (-2.5, 1.0, 3.53), (13, 8, 0.25), concrete), 28),
         (b3d.box('roof_high', (1.5, 1.5, 6.53), (11, 7, 0.25), concrete), 32),
         (b3d.box('pool', (5.5, -3.6, 0.42), (8, 3.6, 0.02), water), 36)]   # water skin on the terrace
for x in (-7.0, -4.2, -1.4, 1.4):          # glass bays on the ground floor's face (y = -2.5): glass, lit room, wall
    parts += [(b3d.box('glass', (x + 0.7, -2.545, 1.75), (2.5, 0.03, 2.6), glass), 40),
              (b3d.box('room', (x + 0.7, -2.515, 1.75), (2.4, 0.01, 2.5), warm), 40)]
for k in range(13):                         # vertical fins in front of the upper floor: rhythm and shadow lines
    parts.append((b3d.box('fin', (-3.3 + k * 0.8, -1.75, 4.9), (0.08, 0.4, 3.0), concrete), 46 + k))
for x in (-2.0, 1.5, 5.0):                 # upper floor windows on its face (y = -1.5)
    parts += [(b3d.box('glass', (x, -1.545, 4.9), (2.6, 0.03, 2.2), glass), 44),
              (b3d.box('room', (x, -1.515, 4.9), (2.5, 0.01, 2.1), warm), 44)]
for obj, fr in parts:   # what stands on the ground shows its flat footprint first (the plan); what sits higher appears
    c, size = b3d.bounds([obj])
    b3d.appear(obj, fr, length=16, mode='grow', hide=c.z - size.z / 2 > 1.0)

# ---------------------------------------------------------------- model -> real: one sweep for the building and the ground
building = [stucco, concrete, oak, pavers, glass, water, warm]
sweep_b = b3d.reveal(building, front=-16, axis=(1, 0.3, 0), soft=3.0)
sweep_g = b3d.reveal([grass], front=-16, axis=(1, 0.3, 0), soft=3.0, clay=(0.03, 0.08, 0.2, 1))
b3d.key(sweep_b, 'default_value', [(1, -16), (64, -16), (104, 18)])
b3d.key(sweep_g, 'default_value', [(1, -24), (64, -24), (104, 26)])
s.lines(color=(0.78, 0.88, 1.0), thickness=1.4, alpha=[(1, 1.0), (64, 1.0), (100, 0.0)])
b3d.key(glow_in, 'default_value', [(1, 0.0), (104, 0.0), (128, 1.2)])

# ---------------------------------------------------------------- planting: one import per species, linked copies around
random.seed(4)
species = [b3d.model(i, (0, 0, -50)) for i in ('shrub_02', 'shrub_03', 'shrub_04')]   # originals parked out of shot
spots = []
while len(spots) < 34:                                 # on the island, around the plinth (22 x 13 at the centre)
    x, y = random.uniform(-19, 19), random.uniform(-17, 21)
    if x * x + (y - 2) ** 2 < 19 ** 2 and (abs(x) > 12 or abs(y) > 7.5):
        spots.append((x, y))
for k, (x, y) in enumerate(spots):                     # light shrubs (8-27 k triangles) scaled into bushes
    b3d.instance(species[k % 3], (x, y, 0), turn=random.uniform(0, 360), scale=random.uniform(1.8, 3.2))
for o in [x for sp in species for x in (sp, *sp.children_recursive)]:
    o.hide_render = True                               # hiding a parent does not hide its children
for obj in [o for o in bpy.data.objects if o.parent is None and o.name.startswith('model_') and o not in species]:
    b3d.appear(obj, 104, length=20, mode='grow')                      # the garden grows in with the real look

# ---------------------------------------------------------------- light and camera
strength, _ = b3d.hdri('qwantani_sunset_puresky', strength=1.0, turn=200, background=(0.01, 0.022, 0.05))   # night-blue void
b3d.key(strength, 'default_value', [(1, 0.35), (64, 0.35), (110, 1.0)])
b3d.rig('golden_hour', [p for p, _ in parts], power=1.0)
start, aim = b3d.frame([island], direction=(-0.6, -1, 0.75), lens=35, fill=0.95)   # the whole island, from above
end, _ = b3d.frame([p for p, _ in parts], direction=(-0.5, -1, 0.42), lens=35, fill=0.9)   # closer on the house
b3d.camera(path=[(1, start), (N, end)], target=[(1, aim), (N, aim)], lens=35)
s.glow(strength=0.25, threshold=1.2)
s.render()
