"""Example loop: a watch on pure black, lit the way high-end watch films are (GoMore's Lalinga Oro, 09/12/2026).
The camera sees a black void while a studio HDRI, two light rigs and a card from below draw the gold; light linking
keeps them out of the crystal, which shows one thin glint of its own. Real size (6 cm), 100 mm lens at f/8. The dial's
texture is cleaned first (the model's hands left their shadows painted in it), hands at 10:10. One full slow turn:
three-quarter front, profile, engraved back: seamless.
Tools shown: model, hdri(background=black), rig('strips'), rig('studio'), light(target=), link_lights,
preset('window'), frame(), camera(focus=, fstop=), key(interp='LINEAR'), glow, render(bounces=).
Swap the model: lights, camera and focus adapt to the new size; the dial cleaning is this model's own.

    python rendre.py exemple_boucle.py <dest> --sortie boucle --fps-rendu 24 --largeur 1280
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.environ.get('B3D_LIB', os.path.dirname(os.path.abspath(__file__))))
import b3d  # noqa: E402

N = 240                                                    # 10 s at 24 fps: 1.5 degrees a frame
s = b3d.Scene(frames=N, exposure=0.0, look='High Contrast')
watch = b3d.model('pocket_watch', (0, 0, 0), res='2k')     # Poly Haven, CC0, 6 separate parts, real size
part = {o.name: o for o in watch.children}
hands = {k: part[f'pocket_watch_hand_{k}'] for k in ('hours', 'minutes', 'secondes')}

# ---------------------------------------------------------------- the dial: printed ink kept, everything else enamel
# the texture carries the shadows of the hands where the model had them (8:24): turned hands leave them behind, as
# dirty smears (every render until 09/12). Ink is black (luminance under 0.2), smears are grey (over 0.48): a threshold
# separates them. The maker's name and the small inner figures go too.
gold = next(m for m in bpy.data.materials if m.name == 'pocket_watch')


def repaint(word, paint):
    """Replaces the texture whose name holds `word` by a copy in which paint(rgba, u, v) changed the pixels."""
    node = next(n for n in gold.node_tree.nodes if n.type == 'TEX_IMAGE' and word in n.image.name)
    old, (w, h) = node.image, node.image.size
    px = np.empty(w * h * 4, dtype=np.float32)
    old.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    v, u = np.mgrid[0:h, 0:w]
    paint(px, (u + 0.5) / w, 1 - (v + 0.5) / h)            # u to the right, v down from the top, 0 to 1
    new = bpy.data.images.new(old.name + '_clean', w, h)
    new.colorspace_settings.name = old.colorspace_settings.name
    new.pixels.foreach_set(px.ravel())
    new.pack()
    node.image = new


def enamel(px, u, v):
    r = np.hypot(u - 0.2483, v - 0.25)                     # the dial's circle in the atlas
    ink = np.clip((0.58 - px[..., :3] @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)) / 0.38, 0, 1)
    ink[((r < 0.085) & (r > 0.01)) | ((abs(u - 0.25) < 0.036) & (abs(v - 0.148) < 0.024))] = 0
    for _ in range(2):                                     # strokes two pixels wider: hairlines vanish at web size
        wide = np.maximum.reduce([np.roll(ink, d_, ax) for d_ in (-1, 0, 1) for ax in (0, 1)])
        ink = np.where(r < 0.2, wide, ink)
    k, dial = ink[..., None], r < 0.238
    px[dial, :3] = (np.array([0.93, 0.90, 0.83]) * (1 - k) + np.array([0.07, 0.065, 0.06]) * k)[dial]


def polish(px, u, v):                                      # green = roughness: the smears were rough too
    px[np.hypot(u - 0.2483, v - 0.25) < 0.238, 1] = 0.22


repaint('diff', enamel)
repaint('rough', polish)

# ---------------------------------------------------------------- 10:10
bpy.context.view_layer.update()
to_watch = watch.matrix_world.inverted()                    # every measure in the watch's own space (parts carry scales)
away = (watch.matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized()   # the dial faces -Y: +Y points away from the viewer


def clock(h):
    """Where a hand points, clockwise from 12 o'clock (+Z), in degrees."""
    bpy.context.view_layer.update()
    m = to_watch @ h.matrix_world
    tip = max((m @ v.co - m.translation for v in h.data.vertices), key=lambda d: d.x * d.x + d.z * d.z)
    return math.degrees(math.atan2(tip.x, tip.z)) % 360


for k, target in (('hours', 305.0), ('minutes', 60.0), ('secondes', 210.0)):
    h = hands[k]
    p = h.matrix_world.translation.copy()                   # the hand's origin is the dial's centre
    turn = Matrix.Rotation(math.radians(target - clock(h)), 4, away)
    h.matrix_world = Matrix.Translation(p) @ turn @ Matrix.Translation(-p) @ h.matrix_world
    s.note(f'hand_{k}_deg', round(clock(h), 1))

# ---------------------------------------------------------------- the crystal
# the model's own glass (in the frame mesh) is 30 % opaque white and smudged: hidden. A clean one replaces it, a
# separate object, so light linking can reach it; it casts no shadow (Cycles stops shadow rays at glass)
milky = next(m for m in bpy.data.materials if m.name.startswith('pocket_watch_glass'))
pg = next(x for x in milky.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
for ln in list(pg.inputs['Alpha'].links):
    milky.node_tree.links.remove(ln)
pg.inputs['Alpha'].default_value = 0.0
bpy.context.view_layer.update()
corners = lambda o: [to_watch @ o.matrix_world @ Vector(c) for c in o.bound_box]
case = corners(part['pocket_watch_frame'])
centre = (to_watch @ hands['secondes'].matrix_world).translation
front = min(v.y for h in hands.values() for v in corners(h))
radius = (max(v.x for v in case) - min(v.x for v in case)) / 2 * 0.85
dome = bmesh.new()                                          # a domed crystal: flat, it was invisible and the watch looked open
bmesh.ops.create_uvsphere(dome, u_segments=64, v_segments=32, radius=1.0)
bmesh.ops.delete(dome, geom=[v for v in dome.verts if v.co.z < -0.01], context='VERTS')
me = bpy.data.meshes.new('crystal')
dome.to_mesh(me)
dome.free()
me.materials.append(b3d.preset('window', name='crystal'))
for f in me.polygons:
    f.use_smooth = True
crystal = bpy.data.objects.new('crystal', me)
bpy.context.scene.collection.objects.link(crystal)
crystal.parent, crystal.location, crystal.rotation_euler = watch, (centre.x, front + radius * 0.01, centre.z), (math.radians(90), 0, 0)
crystal.scale = (radius, radius, radius * 0.10)
crystal.visible_shadow = False

# ---------------------------------------------------------------- light
b3d.hdri('studio_small_09', strength=0.5, background=(0, 0, 0))
c, size = b3d.bounds([watch])
d = 1.5 * size.length
lamps = b3d.rig('strips', [watch], power=0.9) + b3d.rig('studio', [watch], power=0.45)
for lp, k in zip(lamps, (0.15, 0.12, 1.0, 0.25)):           # the rims low: in a full turn the polished back mirrors each
    lp.data.energy *= k                                      # of them straight at the camera (0.5 burnt 12 % of the case);
                                                             # the front fill too: the softbox at upper left shades the dial
lamps.append(b3d.light('AREA', tuple(c + Vector((0, -0.6, -0.9)) * d), energy=9 * d * d, size=0.8 * d, color=(1.0, 0.88, 0.72),
                       target=tuple(c)))                    # a warm card from below: the lower case no longer dies in black
b3d.link_lights(lamps, list(part.values()))                 # the metal and the dial take them, the crystal does not
view = Vector((0, -1, 0.14)).normalized()                   # from the watch towards the camera
mirror = -view.reflect(-away)                               # where a light shows in the crystal when the watch faces front
glint = b3d.light('AREA', tuple(c + mirror * d), energy=0.035 * d * d, size=0.025 * d, size_y=0.35 * d, target=tuple(c))
window = b3d.light('AREA', tuple(c + Vector((-1.1, -1.0, 0.9)) * d), energy=1.6 * d * d, size=0.35 * d, size_y=1.1 * d, target=tuple(c))
b3d.link_lights([glint, window], [crystal])                 # a thin line and a soft window, for the glass alone
steel = b3d.color('blued_steel', (0.035, 0.06, 0.16, 1), rough=0.2, metallic=1.0)
for h in hands.values():
    h.data.materials.clear()
    h.data.materials.append(steel)

# ---------------------------------------------------------------- one turn, camera, look
lean = math.radians(5)
b3d.key(watch, 'rotation_euler', [(1, (lean, 0, math.radians(-27))), (N + 1, (lean, 0, math.radians(333)))], interp='LINEAR')
loc, aim = b3d.frame([watch], direction=tuple(view), lens=100, fill=0.88)
b3d.camera(path=[(1, loc)], target=[(1, aim)], lens=100, focus=crystal, fstop=8.0)
s.sc.frame_set(1 + N // 4)
s.note('yaw_at_quarter_deg', round(math.degrees(watch.rotation_euler.z), 1))   # 63 = constant speed, 29 = eased
s.note('size_m', [round(v, 3) for v in size])
s.glow(strength=0.12, threshold=1.0)
s.render(bounces={'transmission': 12, 'glossy': 6})         # light through the crystal and back off the gold
