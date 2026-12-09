"""Lab A/B, side A: a chandelier lit the way exemple_boucle.py lit the watch (before the method of 09/12/2026):
studio HDRI 0.7 behind a black camera background, rig strips + soft studio, a matte wall behind with a warm spot pool,
subject centred at 78 % fill. Same model and lens as side B, so only the method differs."""
import math
import os
import sys

from mathutils import Vector

sys.path.insert(0, os.environ.get('B3D_LIB', os.path.dirname(os.path.abspath(__file__))))
import b3d  # noqa: E402

s = b3d.Scene(frames=1, exposure=0.0, look='High Contrast')
lustre = b3d.model('Chandelier_03', (0, 0, 0), res='2k')
b3d.hdri('studio_small_09', strength=0.7, background=(0, 0, 0))
b3d.rig('strips', [lustre], power=1.1)
b3d.rig('studio', [lustre], power=0.45)
view = Vector((0.35, -1, -0.12)).normalized()
centre, size = b3d.bounds([lustre])
wall = b3d.box('backdrop', centre - view * 4 * size.length, (12, 0.02, 12), b3d.color('backdrop', (0.008, 0.0075, 0.007, 1), rough=0.85))
wall.rotation_euler = view.to_track_quat('Y', 'Z').to_euler()
pool = b3d.light('SPOT', centre + Vector((0, 0, 2.2)) + view * 0.6, energy=4000, color=(1.0, 0.86, 0.7),
                 target=tuple(centre - view * 4 * size.length + Vector((0, 0, 0.25))))
pool.data.spot_size, pool.data.spot_blend = math.radians(34), 1.0
loc, aim = b3d.frame([lustre], direction=tuple(view), lens=85, fill=0.78)
b3d.camera(path=[(1, loc)], target=[(1, aim)], lens=85, focus=float((Vector(loc) - centre).length), fstop=4.0)
s.glow(strength=0.35, threshold=0.9)
s.note('size_m', [round(v, 2) for v in size])
s.render()
