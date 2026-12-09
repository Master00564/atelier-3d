import os, sys
sys.path.insert(0, os.environ.get('B3D_LIB', os.path.dirname(os.path.abspath(__file__))))
import b3d
s = b3d.Scene(frames=2, exposure=0.2)
b3d.hdri('the_sky_is_on_fire', strength=2.2, sun_toward=(-0.55, 1.0), seen=0.35)
lp = b3d.light('SUN', energy=2.5, kelvin=3000); lp.rotation_euler = (1.35, 0, -0.9)
b3d.box('ground', (0, 10, -0.1), (200, 120, 0.2), b3d.pbr('dry_ground_rocks', scale=0.35, rough=(0.8, 1.0))[0])
cy = [b3d.plant('cypress', h, seed=k) for k, h in enumerate((9, 12, 15))]
box, lav = b3d.plant('bush', 1.0, seed=6), b3d.plant('spike', 0.6, seed=5, bloom=(0.20, 0.15, 0.30))
for k, x in enumerate((-13, -10.5, -8)):
    b3d.instance(cy[k], (x, 12 + k, 0), turn=70 * k)
scan = b3d.parts(b3d.model('othonna_cerarioides', (0, 0, -60)))
for k, p in enumerate(scan[:4]):                      # scanned columnar shrubs, seven times their size
    b3d.instance(p, (-3 + 2.6 * k, 12, 0), turn=40 * k, scale=7)
tree = b3d.parts(b3d.model('island_tree_01', (0, 0, -60)))[0]
b3d.tint([tree], hue=0.03, saturation=0.55, value=1.7, vary=0.15, skip=('branches',))
for k in range(2):
    b3d.instance(tree, (10 + 6 * k, 11 + k, 0), turn=90 * k, scale=1.3)
for k in range(14):
    b3d.instance(box, (-12 + 0.95 * k, 4, 0), turn=47 * k, scale=1 + 0.1 * (k % 3))
for k in range(40):
    b3d.instance(lav, (2 + 0.55 * (k % 20), 3 + 0.8 * (k // 20), 0), turn=61 * k, scale=0.9 + 0.1 * (k % 4))
b3d.camera(path=[(1, (0, -16, 5)), (2, (0, -52, 16))], target=[(1, (0, 9, 3.6)), (2, (0, 9, 4))], lens=32)
s.render()
