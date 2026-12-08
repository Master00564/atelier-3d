"""Maintenance test: enables every extension of outils/extensions.txt on a render machine (background, factory startup)
and records, for each one, 'ok' with the operators it registers (bl_idname), or the error. One tiny frame is rendered.

    python ~/.claude/skills/blender-guide/scripts/rendre.py test_extensions.py <dest> --nom test-extensions --images 1 --lots 1 --largeur 320
"""
import os
import sys

sys.path.insert(0, os.environ.get('B3D_LIB', os.path.dirname(os.path.abspath(__file__))))
import b3d  # noqa: E402
import bpy  # noqa: E402


def operators(module):
    found, todo = [], list(bpy.types.Operator.__subclasses__())
    while todo:
        c = todo.pop()
        todo += c.__subclasses__()
        if c.__module__.startswith(module) and getattr(c, 'bl_idname', ''):
            found.append(c.bl_idname)
    return sorted(set(found))


s = b3d.Scene(frames=1)
ids = [l.strip() for l in open('outils/extensions.txt', encoding='utf-8') if l.strip() and not l.startswith('#')]
for ident in ids:
    try:
        b3d.extension(ident)
        s.note(ident, {'ok': True, 'operators': operators(f'bl_ext.user_default.{ident}')})
    except Exception as e:   # noqa: BLE001 - the error itself is the result
        s.note(ident, {'ok': False, 'error': f'{type(e).__name__}: {e}'[:300]})
b3d.box('cube', (0, 0, 0.5), (1, 1, 1), b3d.color('grey', (0.5, 0.5, 0.5, 1)))
b3d.light('SUN', energy=3, rotation=(40, 0, 30))
b3d.camera(path=[(1, (3, -3, 2))], target=[(1, (0, 0, 0.5))], lens=35)
s.render()
