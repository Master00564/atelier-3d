"""Example scene (template): a room of an old flat renovated before the eyes, then furnished, in a warm evening light.
Bare screed and raw plaster; herringbone parquet laid from the windows to the camera; walls painted; mouldings grow;
CC0 furniture arrives; the sun turns orange. 160 frames. Copy it, then change the set, the materials and the moves
to fit the company (its trade, its colours, its real finished work).

    blender -b --factory-startup -P exemple_piece.py -- out 1,60,120,160 960
"""
import os
import random
import sys

sys.path.insert(0, os.environ.get('B3D_LIB', os.path.dirname(os.path.abspath(__file__))))
import b3d  # noqa: E402

s = b3d.Scene(frames=160)
W, D, H = 6.0, 7.0, 3.2                      # room: x in [-3, 3], y in [0, 7]
WIN_X, WIN_W, WIN_H = (-1.4, 1.4), 1.25, 2.75   # two French doors in the back wall

# ---------------------------------------------------------------- materials (Poly Haven, CC0)
plaster, wall_paint, wall_colour = b3d.pbr('grey_plaster', scale=0.6)
wall_colour.default_value = (0.93, 0.90, 0.85, 1)
b3d.key(wall_paint, 'default_value', [(1, 0.0), (70, 0.0), (112, 1.0)])          # raw plaster -> warm white paint
oak = b3d.pbr('oak_veneer_01', per_object=True, rough=(0.18, 0.42), tint=(1.15, 1.0))[0]
marble, dust, dust_colour = b3d.pbr('marble_01', scale=2.5, tint=(0.35, 1.15))
dust_colour.default_value = (0.36, 0.33, 0.30, 1)
b3d.key(dust, 'default_value', [(1, 0.75), (80, 0.75), (115, 0.0)])              # the kept fireplace gets cleaned
white = b3d.color('white', (0.94, 0.92, 0.88, 1))
screed = b3d.color('screed', (0.22, 0.21, 0.20, 1), rough=0.95)
black = b3d.color('black', (0.02, 0.02, 0.02, 1), rough=0.4, metallic=0.6)
stone = b3d.color('stone', (0.72, 0.68, 0.60, 1), rough=0.8)

# ---------------------------------------------------------------- the room
b3d.box('floor', (0, D / 2, -0.01), (W, D, 0.02), screed)
b3d.box('ceiling', (0, D / 2, H + 0.05), (W, D, 0.1), white)
for side in (-1, 1):
    b3d.box('wall', (side * (W / 2 + 0.1), D / 2, H / 2), (0.2, D, H), plaster)
b3d.box('wall', (0, -0.1, H / 2), (W, 0.2, H), plaster)
edges = [-W / 2] + [e for x in WIN_X for e in (x - WIN_W / 2, x + WIN_W / 2)] + [W / 2]
for a, b in zip(edges[::2], edges[1::2]):                                            # back wall around the doors
    b3d.box('wall', ((a + b) / 2, D + 0.1, H / 2), (b - a, 0.2, H), plaster)
for x in WIN_X:
    top = H - WIN_H
    b3d.box('lintel', (x, D + 0.1, H - top / 2), (WIN_W, 0.2, top), plaster)
    for cx, cz, sx, sz in ((x - WIN_W / 2 + 0.04, WIN_H / 2, 0.08, WIN_H - 0.16), (x + WIN_W / 2 - 0.04, WIN_H / 2, 0.08, WIN_H - 0.16),
                           (x, WIN_H / 2, 0.06, WIN_H - 0.16), (x, WIN_H - 0.04, WIN_W, 0.08), (x, 0.04, WIN_W, 0.08)):
        b3d.box('frame', (cx, D + 0.05, cz), (sx, 0.06, sz), white)                 # never two faces on one plane
    for z in (WIN_H * 0.36, WIN_H * 0.68):
        b3d.box('bar', (x, D + 0.05, z), (WIN_W, 0.04, 0.035), white)
    b3d.box('sill', (x, D + 0.1, 0.015), (WIN_W, 0.24, 0.03), stone)
    b3d.light('AREA', (x, D - 0.05, WIN_H / 2), (-90, 0, 0), energy=25, size=WIN_W)
    b3d.light('AREA', (x, D + 0.1, WIN_H / 2), (-90, 0, 0), size=WIN_W, size_y=WIN_H, portal=True)   # the sky comes in here
b3d.box('balcony', (0, D + 0.75, -0.01), (8, 1.1, 0.04), stone)
for k in range(41):
    b3d.box('rail', (-4 + k * 0.2, D + 1.25, 0.5), (0.02, 0.02, 1.0), black)
b3d.box('handrail', (0, D + 1.25, 1.0), (8, 0.05, 0.04), black)

# fireplace kept on the right wall (header between the columns: no coplanar faces)
fx = W / 2
b3d.box('mantel', (fx - 0.22, 3.6, 1.12), (0.44, 1.7, 0.06), marble)
for y in (2.9, 4.3):
    b3d.box('column', (fx - 0.12, y, 0.55), (0.24, 0.22, 1.1), marble)
b3d.box('header', (fx - 0.12, 3.6, 1.0), (0.24, 1.18, 0.2), marble)
b3d.box('hearth', (fx - 0.02, 3.6, 0.45), (0.04, 1.18, 0.9), black)

# ---------------------------------------------------------------- the parquet, laid from the windows towards the camera
random.seed(3)
for p in b3d.herringbone(-W / 2, W / 2, 0, D + 0.05, oak):
    t = min(1, max(0, 1 - p.location.y / D + random.uniform(-0.03, 0.03)))
    b3d.appear(p, int(18 + t * 78), length=7, mode='stretch', children=False)

# ---------------------------------------------------------------- mouldings: dado rail, panels, cornice, skirting
def panel(side, yc, zc, w, h, frame):
    xw = (W / 2 - 0.012) * side
    # rails run the full width, stiles stop under them: no two faces on one plane at the corners (no dark dots)
    for cy, cz, sy, sz in ((yc, zc + h / 2, w + 0.035, 0.035), (yc, zc - h / 2, w + 0.035, 0.035), (yc - w / 2, zc, 0.035, h - 0.035), (yc + w / 2, zc, 0.035, h - 0.035)):
        b3d.appear(b3d.box('moulding', (xw, cy, cz), (0.025, sy, sz), white), frame, mode='pop')

for i, yc in enumerate((0.9, 1.9, 5.2, 6.2)):
    panel(-1, yc, 0.55, 0.8, 0.5, 92 + 3 * i); panel(-1, yc, 1.95, 0.8, 1.5, 96 + 3 * i)
for i, yc in enumerate((1.1, 6.0)):
    panel(1, yc, 0.55, 0.9, 0.5, 100 + 3 * i); panel(1, yc, 1.95, 0.9, 1.5, 104 + 3 * i)
panel(1, 3.6, 2.15, 1.3, 1.5, 108)
for c, sz in (((-W / 2 + 0.02, D / 2 + 0.02, 0.95), (0.04, D - 0.04, 0.05)), ((W / 2 - 0.02, D / 2 + 0.02, 0.95), (0.04, D - 0.04, 0.05)), ((0, 0.02, 0.95), (W, 0.04, 0.05)),
              ((0, 0.06, H - 0.07), (W, 0.12, 0.14)), ((0, D - 0.06, H - 0.07), (W, 0.12, 0.14)),
              ((-W / 2 + 0.06, D / 2, H - 0.07), (0.12, D - 0.24, 0.14)), ((W / 2 - 0.06, D / 2, H - 0.07), (0.12, D - 0.24, 0.14))):   # side pieces butt the end ones
    b3d.appear(b3d.box('moulding', c, sz, white), 96, length=14)
for c, sz in [((-W / 2 + 0.01, D / 2, 0.06), (0.02, D - 0.04, 0.12)), ((W / 2 - 0.01, D / 2, 0.06), (0.02, D - 0.04, 0.12)), ((0, 0.01, 0.06), (W, 0.02, 0.12))] \
        + [(((a + b) / 2, D - 0.01, 0.06), (b - a, 0.02, 0.12)) for a, b in zip(edges[::2], edges[1::2])]:
    b3d.appear(b3d.box('skirting', c, sz, white), 96, length=12)

# ---------------------------------------------------------------- staging: CC0 furniture arrives once the room is done
for k, (ident, loc, turn) in enumerate((('sofa_03', (-2.45, 5.0, 0.016), 90), ('modern_coffee_table_01', (-1.25, 5.0, 0.016), 0),
                                         ('mid_century_lounge_chair', (0.6, 5.8, 0.016), 325), ('side_table_01', (-2.45, 3.6, 0.016), 0),
                                         ('ceramic_vase_01', (-2.45, 3.6, 0.566), 0), ('potted_plant_02', (-2.45, 6.55, 0.016), 0),
                                         ('modern_ceiling_lamp_01', (-1.25, 5.0, H - 1.186), 0))):
    b3d.appear(b3d.model(ident, loc, turn), 122 + 4 * k, mode='drop')

# ---------------------------------------------------------------- light: real garden sky, afternoon sun, warm evening
strength, tint = b3d.hdri('borghese_gardens')
b3d.key(strength, 'default_value', [(1, 1.0), (110, 1.0), (160, 0.55)])
b3d.key(tint, 'default_value', [(1, (1, 1, 1, 1)), (110, (1, 1, 1, 1)), (160, (1.0, 0.62, 0.40, 1))])
sun = b3d.light('SUN', energy=7.0, color=(1.0, 0.95, 0.88))
b3d.key(sun, 'rotation_euler', [(1, (1.012, 0, 3.421)), (160, (1.326, 0, 3.595))])     # radians: low sun turning
b3d.key(sun.data, 'energy', [(1, 7.0), (110, 7.0), (160, 4.5)])
b3d.key(sun.data, 'color', [(1, (1.0, 0.95, 0.88)), (110, (1.0, 0.92, 0.80)), (160, (1.0, 0.62, 0.36))])
lamp = b3d.light('POINT', (-1.25, 5.0, 2.15), energy=0, color=(1.0, 0.72, 0.45), size=0.4)
b3d.key(lamp.data, 'energy', [(1, 0), (120, 0), (155, 420)])

# ---------------------------------------------------------------- camera: a slow walk in, level like an architect's photo
b3d.camera(path=[(1, (-2.2, 0.35, 1.6)), (160, (-1.5, 1.6, 1.45))], target=[(1, (0.9, 6.8, 1.45)), (160, (1.3, 6.9, 1.35))],
           lens=22, shift_y=-0.16, focus=4.0, fstop=4.0)
s.render()
