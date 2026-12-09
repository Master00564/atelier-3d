"""Example loop: a product in a dark studio (the technique of high-end product films).
Tools shown: hdri(background=black) so reflections stay but the camera sees black, rig('strips') + a soft rig('studio')
sized from the object (no floor: a gloss floor seen at a grazing angle mirrors the bright studio and turns grey),
a matte near-black wall with a soft warm spot pool behind (depth without a floor), a thin crystal added over the dial
(disc + preset('window')), frame() for any object size, spread() + explode() for an exploded view that closes again,
a hand turning exactly one turn (key interp LINEAR) and a slow eased sway: the loop is seamless. glow() blooms,
motion_blur() softens the moving parts.
Swap the model and the colours: the calls adapt to the new size by themselves.

    python rendre.py exemple_boucle.py <dest> --sortie boucle --fps-rendu 24 --largeur 1280
"""
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.environ.get('B3D_LIB', os.path.dirname(os.path.abspath(__file__))))
import b3d  # noqa: E402

N = 144                                                    # 6 s at 24 fps
s = b3d.Scene(frames=N, exposure=0.0, look='High Contrast')
watch = b3d.model('pocket_watch', (0, 0, 0), res='2k')     # Poly Haven, CC0, 6 separate parts, real size (6 cm)
watch.scale = (10, 10, 10)                                 # 60 cm: lights and depth of field behave like a studio set
part = {o.name: o for o in watch.children}

b3d.hdri('studio_small_09', strength=0.7, background=(0, 0, 0))
b3d.rig('strips', [watch], power=1.1)                      # long highlights along the case
b3d.rig('studio', [watch], power=0.45)                     # a soft key so the dial reads

# the model has no glass: a thin crystal over the dial (watch space, dial faces -Y) catches the softbox reflections
hands = [part[n] for n in ('pocket_watch_hand_hours', 'pocket_watch_hand_minutes', 'pocket_watch_hand_secondes')]
bpy.context.view_layer.update()
to_watch = watch.matrix_world.inverted()                    # every measure in the watch's own space (parts carry scales)
corners = lambda o: [to_watch @ o.matrix_world @ Vector(c) for c in o.bound_box]
case = corners(part['pocket_watch_frame'])
pivot = (to_watch @ hands[2].matrix_world).translation       # the hands turn about their origin: the dial centre
front = min(v.y for h in hands for v in corners(h))
radius = (max(v.x for v in case) - min(v.x for v in case)) / 2 * 0.85
crystal = b3d.disc('crystal', (0, 0, 0), radius, radius * 0.02, b3d.preset('window', name='crystal'))
crystal.parent, crystal.location, crystal.rotation_euler = watch, (pivot.x, front - radius * 0.02, pivot.z), (math.radians(90), 0, 0)

# exploded view: the hands float out one after the other, the ring and the crown rise, then all close. The crystal stays:
# flying, it turns edge-on and mirrors the strip lights (~100 %): a white blob (09/12/2026)
b3d.explode(b3d.spread(hands, direction=(0, -1, 0), step=0.012)
            + [(part['pocket_watch_ring'], (0, 0, 0.018)), (part['pocket_watch_button'], (0, -0.006, 0.014))],
            out=(24, 60), back=(96, 132))
b3d.key(part['pocket_watch_hand_secondes'], 'rotation_euler', [(1, (0, 0, 0)), (N + 1, (0, 2 * math.pi, 0))], interp='LINEAR')
b3d.key(watch, 'rotation_euler', [(1, (math.radians(4), 0, math.radians(-16))), (N // 2 + 1, (math.radians(-2), 0, math.radians(16))),
                                  (N + 1, (math.radians(4), 0, math.radians(-16)))])

view = Vector((0.75, -1, 0.2)).normalized()               # from the watch towards the camera
centre, size = b3d.bounds([watch])
wall = b3d.box('backdrop', centre - view * 4 * size.length, (12, 0.02, 12), b3d.color('backdrop', (0.008, 0.0075, 0.007, 1), rough=0.85))
wall.rotation_euler = view.to_track_quat('Y', 'Z').to_euler()                  # faces the camera
pool = b3d.light('SPOT', centre + Vector((0, 0, 2.2)) + view * 0.6, energy=4000, color=(1.0, 0.86, 0.7),
                 target=tuple(centre - view * 4 * size.length + Vector((0, 0, 0.25))))
pool.data.spot_size, pool.data.spot_blend = math.radians(34), 1.0              # a soft warm pool behind the watch
bpy.context.view_layer.update()
dial = (watch.matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized()
mirror = -view.reflect(dial)                                # where a light must be for the crystal to show it to the camera
d = 1.5 * size.length
glint = b3d.light('AREA', centre + mirror * d, energy=2.5 * d * d, size=0.08 * d, size_y=0.5 * d, target=tuple(centre))   # L = P / (pi A) ~ 20
b3d.key(glint.data, 'energy', [(1, 2.5 * d * d), (24, 2.5 * d * d), (40, 0.0), (116, 0.0), (132, 2.5 * d * d)])   # off while the crystal flies: seen edge-on, glass mirrors ~100 %
s.note('crystal_radius_vs_case', round(radius / ((max(v.x for v in case) - min(v.x for v in case)) / 2), 2))

loc, aim = b3d.frame([watch], direction=tuple(view), lens=85, fill=0.78)   # three-quarter: the depth of the explosion reads
far = tuple(a + (b - a) * 1.07 for a, b in zip(aim, loc))   # a slow push-in and back: alive, and the loop still closes
b3d.camera(path=[(1, far), (N // 2 + 1, loc), (N + 1, far)], target=[(1, aim)], lens=85, focus=part['pocket_watch_frame'], fstop=4.0)
s.glow(strength=0.35, threshold=0.9)
s.motion_blur(0.5)                                          # the flying parts blur like on film
s.note('parts', sorted(part))
s.render()
