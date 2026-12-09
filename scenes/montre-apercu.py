"""Example loop: a product on a black void (the dark-studio technique of high-end product films).
Tools shown: hdri(background=black) so reflections stay but the camera sees black, rig('strips') + a soft rig('studio')
sized from the object, a black gloss floor for the reflection,
frame() for any object size, spread() + explode() for an exploded view that closes again, a hand turning exactly one
turn (key interp LINEAR) and a slow eased sway: the loop is seamless. glow() blooms the highlights.
Swap the model and the colours: the calls adapt to the new size by themselves.

    python rendre.py exemple_boucle.py <dest> --sortie boucle --fps-rendu 24 --largeur 1280
"""
import math
import os
import sys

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
c, size = b3d.bounds([watch])
b3d.box('floor', (c.x, c.y, c.z - size.z / 2 - 0.12), (40, 40, 0.02), b3d.color('black_gloss', (0.004, 0.004, 0.004, 1), rough=0.12))

# exploded view: the hands float towards the camera one after the other, the ring and the crown rise, then all close
hands = [part[n] for n in ('pocket_watch_hand_hours', 'pocket_watch_hand_minutes', 'pocket_watch_hand_secondes')]
b3d.explode(b3d.spread(hands, direction=(0, -1, 0), step=0.012)
            + [(part['pocket_watch_ring'], (0, 0, 0.018)), (part['pocket_watch_button'], (0, -0.006, 0.014))],
            out=(24, 60), back=(96, 132))
b3d.key(part['pocket_watch_hand_secondes'], 'rotation_euler', [(1, (0, 0, 0)), (N + 1, (0, 2 * math.pi, 0))], interp='LINEAR')
b3d.key(watch, 'rotation_euler', [(1, (math.radians(4), 0, math.radians(-16))), (N // 2 + 1, (math.radians(-2), 0, math.radians(16))),
                                  (N + 1, (math.radians(4), 0, math.radians(-16)))])

loc, aim = b3d.frame([watch], direction=(0.75, -1, 0.2), lens=85, fill=0.78)   # three-quarter: the depth of the explosion reads
dist = sum((a - b) ** 2 for a, b in zip(loc, aim)) ** 0.5
b3d.camera(path=[(1, loc)], target=[(1, aim)], lens=85, focus=dist, fstop=4.0)
s.glow(strength=0.35, threshold=0.9)
s.note('parts', sorted(part))
s.render()
