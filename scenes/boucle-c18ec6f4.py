"""Example loop: a watch on pure black, lit the way high-end watch films are (GoMore's Lalinga Oro, 09/12/2026).
The camera sees a black void while a dim studio HDRI and long strip lights draw thin white lines along the metal;
light linking keeps those strips out of the crystal (a clean one: the model's own glass is milky and smudged), which
shows only one thin glint of its own; a strip light circles the watch once per loop, so a highlight glides over the
case. Real size (6 cm), macro lens at f/8: the dial sharp,
the far edge of the case soft. Hands at 10:10, as in every watch advert. The watch sways from three-quarter left to
three-quarter right and back like a pendulum, opening on the front view, while the camera breathes in: seamless.
Tools shown: model, hdri(background=black), rig('strips'), light(target=), link_lights, disc + preset('window'),
frame(), camera(focus=, fstop=), key(interp='LINEAR'), glow, motion_blur.
Swap the model and the colours: the calls adapt to the new size by themselves.

    python rendre.py exemple_boucle.py <dest> --sortie boucle --fps-rendu 24 --largeur 1280
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.environ.get('B3D_LIB', os.path.dirname(os.path.abspath(__file__))))
import b3d  # noqa: E402

N = 144                                                    # 6 s at 24 fps
s = b3d.Scene(frames=N, exposure=0.0, look='High Contrast')
watch = b3d.model('pocket_watch', (0, 0, 0), res='2k')     # Poly Haven, CC0, 6 separate parts, real size
part = {o.name: o for o in watch.children}
hands = {k: part[f'pocket_watch_hand_{k}'] for k in ('hours', 'minutes', 'secondes')}
bpy.context.view_layer.update()
to_watch = watch.matrix_world.inverted()                    # every measure in the watch's own space (parts carry scales)
away = (watch.matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized()   # the dial faces -Y: +Y points away from the viewer


def clock(h):
    """Where a hand points, clockwise from 12 o'clock (+Z), in degrees."""
    bpy.context.view_layer.update()
    m = to_watch @ h.matrix_world
    tip = max((m @ v.co - m.translation for v in h.data.vertices), key=lambda d: d.x * d.x + d.z * d.z)
    return math.degrees(math.atan2(tip.x, tip.z)) % 360


def turn(h, deg):
    """Turns a hand about the dial's axis through its own origin (the dial centre), whatever its rotation mode."""
    p = h.matrix_world.translation.copy()
    h.matrix_world = Matrix.Translation(p) @ Matrix.Rotation(math.radians(deg), 4, away) @ Matrix.Translation(-p) @ h.matrix_world


for k, target in (('hours', 305.0), ('minutes', 60.0), ('secondes', 210.0)):   # 10:10:35
    delta = (target - clock(hands[k]) + 180) % 360 - 180
    turn(hands[k], delta)
    if abs((clock(hands[k]) - target + 180) % 360 - 180) > 2:   # the axis turned the other way: go back and beyond
        turn(hands[k], -2 * delta)
    s.note(f'hand_{k}_deg', round(clock(hands[k]), 1))
    hands[k].visible_shadow = False   # raised hands lit by strips cast long dark copies of themselves on the dial (09/12)

# the model's own glass (inside the frame mesh, material pocket_watch_glass) is 30 % opaque white with smudged roughness:
# that milky, stained layer was the "dirty dial" of every earlier render (09/12). It goes; a clean thin crystal replaces it,
# a separate object, so light linking can keep the strips out of it; it casts no shadow, so the lamps still reach the dial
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
crystal = b3d.disc('crystal', (0, 0, 0), radius, radius * 0.02, b3d.preset('window', name='crystal'))
crystal.parent, crystal.location, crystal.rotation_euler = watch, (centre.x, front - radius * 0.02, centre.z), (math.radians(90), 0, 0)
crystal.visible_shadow = False
s.note('crystal_radius_vs_case', round(radius / ((max(v.x for v in case) - min(v.x for v in case)) / 2), 2))

# light: a dim studio for soft reflections (the camera sees black), strips for the lines of light, a sweep that circles
b3d.hdri('studio_small_09', strength=0.15, background=(0, 0, 0))
strips = b3d.rig('strips', [watch], power=1.2)
for lp, k in zip(strips, (0.3, 0.3, 0.7, 2.2)):     # rims and top softer (at 26 deg their bands burn the case edge), the front
    lp.data.energy *= k                              # fill on the dial stronger: measured 09/12 (edge glare 2 % > 1.5, dial dim)
c, size = b3d.bounds([watch])
d = 3.2 * size.length / 2
orbit = b3d.empty('orbit', tuple(c))
sweep = b3d.light('AREA', (0, 0, 0), energy=9 * d * d, size=0.06 * d, size_y=1.6 * d, target=tuple(c))   # L ~ 30: a white line
sweep.parent, sweep.location = orbit, (0, -d, 0.6 * d)
b3d.key(orbit, 'rotation_euler', [(1, (0, 0, 0)), (N + 1, (0, 0, 2 * math.pi))], interp='LINEAR')   # once round per loop
b3d.link_lights(strips + [sweep], [p for p in part.values()])   # the metal takes them, the crystal (not a part) does not
view = Vector((0, -1, 0.12)).normalized()                       # from the watch towards the camera: in front, a little above
dial = -away
mirror = -view.reflect(dial)                                    # where a light shows in the crystal when the watch faces front
g = 1.5 * size.length
glint = b3d.light('AREA', tuple(c + mirror * g), energy=0.035 * g * g, size=0.025 * g, size_y=0.35 * g,
                  target=tuple(c))   # L = P / (pi A) ~ 1.3: a thin line that crosses the crystal as the watch turns (a wide one veils the dial, 09/12)
b3d.link_lights([glint], [crystal])

A, B = (math.radians(4), 0, math.radians(-26)), (math.radians(-2), 0, math.radians(26))   # three-quarter left, right
b3d.key(watch, 'rotation_euler', [(1 - N // 4, A), (1 + N // 4, B), (1 + 3 * N // 4, A), (1 + 5 * N // 4, B)])
# keys a quarter loop before frame 1: the film opens facing front (the poster: the best view, no edge glare, 09/12),
# swings like a pendulum (eased at both ends) and frame N + 1 is frame 1 again, speed included
loc, aim = b3d.frame([watch], direction=tuple(view), lens=100, fill=0.72)
far = tuple(a + (b - a) * 1.06 for a, b in zip(aim, loc))      # a slow push-in and back: alive, and the loop still closes
b3d.camera(path=[(1 - N // 4, far), (1 + N // 4, loc), (1 + 3 * N // 4, far), (1 + 5 * N // 4, loc)], target=[(1, aim)], lens=100,
           focus=crystal, fstop=8.0)
s.note('size_m', [round(v, 3) for v in size])
s.glow(strength=0.1, threshold=1.0)                        # more bloom burns the case edge into a halo (09/12)
s.motion_blur(0.5)
s.render(bounces={'transmission': 12, 'glossy': 6})   # light through the crystal and back off the gold, without milk
