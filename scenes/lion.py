"""A room of an old Dijon flat being renovated, built and animated in Blender for a scroll-driven hero.

Frame 1: bare room (screed floor, raw plaster, dusty fireplace kept). Then the herringbone parquet (bâtons rompus)
lays down from the windows to the camera, the walls get their paint, the mouldings grow, and the light turns to a
warm evening. Matches Lion Rénovation's own work caption: « Bâtons rompus, peinture fraîche, cheminée conservée ».

Run:  blender -b --factory-startup -P piece_renovee.py -- <out_dir> [frames e.g. 1,50,100,160 | all] [width]
"""
import bpy, math, random, sys, os
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = argv[0] if argv else os.path.join(os.path.dirname(__file__), 'rendu')
QUELLES = argv[1] if len(argv) > 1 else '1,60,110,160'
LARGEUR = int(argv[2]) if len(argv) > 2 else 1600
N = 160
random.seed(7)
ASSETS = os.environ.get('POLYHAVEN', r'C:\Users\lyceen-bfc\tools\blender\assets\polyhaven')   # CC0 textures and sky


def image(n, l, fichier, couleur=True, boite_=False):
    tx = n.new('ShaderNodeTexImage')
    tx.image = bpy.data.images.load(os.path.join(ASSETS, fichier), check_existing=True)
    if not couleur:
        tx.image.colorspace_settings.name = 'Non-Color'
    if boite_:
        tx.projection = 'BOX'; tx.projection_blend = 0.25
    return tx

sc = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
sc.frame_start, sc.frame_end = 1, N

W, D, H = 6.0, 7.0, 3.2          # room: x in [-3, 3], y in [0, 7], z in [0, 3.2]


# ---------------------------------------------------------------- helpers
def boite(nom, cx, cy, cz, sx, sy, sz, mat=None):
    me = bpy.data.meshes.new(nom)
    x, y, z = sx / 2, sy / 2, sz / 2
    v = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z), (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me.from_pydata(v, [], f)
    me.update()
    ob = bpy.data.objects.new(nom, me)
    ob.location = (cx, cy, cz)
    sc.collection.objects.link(ob)
    if mat:
        ob.data.materials.append(mat)
    return ob


def principled(nom):
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes['Principled BSDF']


def cle(socket_ou_obj, chemin, valeurs):
    """valeurs: [(frame, value), ...] keyed with smooth easing."""
    for fr, val in valeurs:
        if chemin == 'default_value':
            socket_ou_obj.default_value = val
            socket_ou_obj.keyframe_insert('default_value', frame=fr)
        else:
            setattr(socket_ou_obj, chemin, val)
            socket_ou_obj.keyframe_insert(chemin, frame=fr)


def douce(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- materials
# screed, then hidden by the parquet
chape, n, l, p = principled('chape')
tx = n.new('ShaderNodeTexNoise'); tx.inputs['Scale'].default_value = 18
rp = n.new('ShaderNodeValToRGB'); rp.color_ramp.elements[0].color = (0.16, 0.15, 0.14, 1); rp.color_ramp.elements[1].color = (0.30, 0.29, 0.27, 1)
l.new(tx.outputs['Fac'], rp.inputs['Fac']); l.new(rp.outputs['Color'], p.inputs['Base Color'])
p.inputs['Roughness'].default_value = 0.95

# walls: raw plaster -> warm white paint, driven by one animated value
mur, n, l, p = principled('mur')
avance = n.new('ShaderNodeValue'); avance.label = 'peinture'
co_ = n.new('ShaderNodeTexCoord'); ma_ = n.new('ShaderNodeMapping'); ma_.inputs['Scale'].default_value = (0.6, 0.6, 0.6)
l.new(co_.outputs['Object'], ma_.inputs['Vector'])
rp = image(n, l, 'grey_plaster_Diffuse_2k.jpg', boite_=True); l.new(ma_.outputs[0], rp.inputs['Vector'])
nm_ = image(n, l, 'grey_plaster_nor_gl_2k.jpg', couleur=False, boite_=True); l.new(ma_.outputs[0], nm_.inputs['Vector'])
nn_ = n.new('ShaderNodeNormalMap'); l.new(nm_.outputs['Color'], nn_.inputs['Color']); l.new(nn_.outputs['Normal'], p.inputs['Normal'])
inv_ = n.new('ShaderNodeMath'); inv_.operation = 'SUBTRACT'; inv_.inputs[0].default_value = 1.0
l.new(inv_.outputs[0], nn_.inputs['Strength'])
mix = n.new('ShaderNodeMix'); mix.data_type = 'RGBA'
l.new(avance.outputs[0], mix.inputs['Factor']); l.new(rp.outputs['Color'], mix.inputs[6])
mix.inputs[7].default_value = (0.93, 0.90, 0.85, 1)
l.new(mix.outputs[2], p.inputs['Base Color'])
rmix = n.new('ShaderNodeMath'); rmix.operation = 'MULTIPLY_ADD'
l.new(avance.outputs[0], rmix.inputs[0]); rmix.inputs[1].default_value = -0.35; rmix.inputs[2].default_value = 0.95
l.new(rmix.outputs[0], p.inputs['Roughness'])
l.new(avance.outputs[0], inv_.inputs[1])
cle(avance.outputs[0], 'default_value', [(1, 0.0), (70, 0.0), (112, 1.0)])

blanc, n, l, p = principled('blanc')       # mouldings, window frames, ceiling
p.inputs['Base Color'].default_value = (0.94, 0.92, 0.88, 1); p.inputs['Roughness'].default_value = 0.5

marbre, n, l, p = principled('marbre')     # the fireplace that is kept
co_ = n.new('ShaderNodeTexCoord'); mm_ = n.new('ShaderNodeMapping'); mm_.inputs['Scale'].default_value = (2.5, 2.5, 2.5)
l.new(co_.outputs['Object'], mm_.inputs['Vector'])
im_ = image(n, l, 'marble_01_Diffuse_2k.jpg', boite_=True); l.new(mm_.outputs[0], im_.inputs['Vector'])
rp = n.new('ShaderNodeHueSaturation'); rp.inputs['Saturation'].default_value = 0.35; rp.inputs['Value'].default_value = 1.15
l.new(im_.outputs['Color'], rp.inputs['Color'])
p.inputs['Roughness'].default_value = 0.25
poussiere = n.new('ShaderNodeMix'); poussiere.data_type = 'RGBA'
l.new(rp.outputs['Color'], poussiere.inputs[6]); poussiere.inputs[7].default_value = (0.36, 0.33, 0.30, 1)
l.new(poussiere.outputs[2], p.inputs['Base Color'])
cle(poussiere.inputs['Factor'], 'default_value', [(1, 0.75), (80, 0.75), (115, 0.0)])

# oak planks: grain + a tone per plank
chene, n, l, p = principled('chene')
info = n.new('ShaderNodeObjectInfo'); coord = n.new('ShaderNodeTexCoord')
decal = n.new('ShaderNodeCombineXYZ')
for k_, f_ in ((0, 7.31), (1, 3.17)):
    m_ = n.new('ShaderNodeMath'); m_.operation = 'MULTIPLY'; m_.inputs[1].default_value = f_
    l.new(info.outputs['Random'], m_.inputs[0]); l.new(m_.outputs[0], decal.inputs[k_])
mp = n.new('ShaderNodeMapping'); mp.inputs['Rotation'].default_value = (0, 0, math.radians(90))
l.new(coord.outputs['Object'], mp.inputs['Vector']); l.new(decal.outputs[0], mp.inputs['Location'])
bois = image(n, l, 'oak_veneer_01_Diffuse_2k.jpg'); l.new(mp.outputs[0], bois.inputs['Vector'])
rug = image(n, l, 'oak_veneer_01_Rough_2k.jpg', couleur=False); l.new(mp.outputs[0], rug.inputs['Vector'])
nor = image(n, l, 'oak_veneer_01_nor_gl_2k.jpg', couleur=False); l.new(mp.outputs[0], nor.inputs['Vector'])
teinte = n.new('ShaderNodeHueSaturation')
val = n.new('ShaderNodeMapRange'); val.inputs['To Min'].default_value = 0.72; val.inputs['To Max'].default_value = 1.12
l.new(info.outputs['Random'], val.inputs['Value']); l.new(val.outputs[0], teinte.inputs['Value'])
teinte.inputs['Saturation'].default_value = 1.15
l.new(bois.outputs['Color'], teinte.inputs['Color']); l.new(teinte.outputs['Color'], p.inputs['Base Color'])
rr = n.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value = 0.18; rr.inputs['To Max'].default_value = 0.42
l.new(rug.outputs['Color'], rr.inputs['Value']); l.new(rr.outputs[0], p.inputs['Roughness'])
nmap = n.new('ShaderNodeNormalMap'); nmap.inputs['Strength'].default_value = 0.5
l.new(nor.outputs['Color'], nmap.inputs['Color']); l.new(nmap.outputs['Normal'], p.inputs['Normal'])


# ---------------------------------------------------------------- the room
boite('sol', 0, D / 2, -0.01, W, D, 0.02, chape)
boite('plafond', 0, D / 2, H + 0.05, W, D, 0.1, blanc)
boite('mur_gauche', -W / 2 - 0.1, D / 2, H / 2, 0.2, D, H, mur)
boite('mur_droit', W / 2 + 0.1, D / 2, H / 2, 0.2, D, H, mur)
boite('mur_avant', 0, -0.1, H / 2, W, 0.2, H, mur)
# back wall with two tall French windows (built around the openings)
fen_x, fen_w, fen_h, allege = (-1.4, 1.4), 1.25, 2.75, 0.02
morceaux = [(-3.0, fen_x[0] - fen_w / 2), (fen_x[0] + fen_w / 2, fen_x[1] - fen_w / 2), (fen_x[1] + fen_w / 2, 3.0)]
for k, (a, b) in enumerate(morceaux):
    boite(f'mur_fond_{k}', (a + b) / 2, D + 0.1, H / 2, b - a, 0.2, H, mur)
for k, fx in enumerate(fen_x):
    boite(f'allege_{k}', fx, D + 0.1, allege / 2, fen_w, 0.2, allege, mur)
    haut = H - allege - fen_h
    boite(f'linteau_{k}', fx, D + 0.1, H - haut / 2, fen_w, 0.2, haut, mur)
    # frame and glazing bars
    z0, z1 = allege, allege + fen_h
    for (cx, cz, sx, sz) in [(fx - fen_w / 2 + 0.04, (z0 + z1) / 2, 0.08, fen_h - 0.16), (fx + fen_w / 2 - 0.04, (z0 + z1) / 2, 0.08, fen_h - 0.16),
                             (fx, (z0 + z1) / 2, 0.06, fen_h - 0.16), (fx, z1 - 0.04, fen_w, 0.08), (fx, z0 + 0.04, fen_w, 0.08)]:
        boite(f'cadre_{k}', cx, D + 0.05, cz, sx, 0.06, sz, blanc)
    for zz in (z0 + fen_h * 0.36, z0 + fen_h * 0.68):
        boite(f'petit_bois_{k}', fx, D + 0.05, zz, fen_w, 0.04, 0.035, blanc)
pierre, n, l, p = principled('pierre'); p.inputs['Base Color'].default_value = (0.72, 0.68, 0.60, 1); p.inputs['Roughness'].default_value = 0.8
for fx in fen_x:
    boite('seuil', fx, D + 0.1, 0.015, fen_w, 0.24, 0.03, pierre)
boite('balcon', 0, D + 0.75, -0.01, 8, 1.1, 0.04, pierre)
fer, n, l, p = principled('fer'); p.inputs['Base Color'].default_value = (0.02, 0.02, 0.02, 1); p.inputs['Metallic'].default_value = 0.6; p.inputs['Roughness'].default_value = 0.4
for k in range(41):
    boite('barreau', -4 + k * 0.2, D + 1.25, 0.5, 0.02, 0.02, 1.0, fer)
boite('main_courante', 0, D + 1.25, 1.0, 8, 0.05, 0.04, fer)


# fireplace kept, on the right wall
boite('cheminee_tablette', W / 2 - 0.22, 3.6, 1.12, 0.44, 1.7, 0.06, marbre)
boite('cheminee_g', W / 2 - 0.12, 2.9, 0.55, 0.24, 0.22, 1.1, marbre)
boite('cheminee_d', W / 2 - 0.12, 4.3, 0.55, 0.24, 0.22, 1.1, marbre)
boite('cheminee_fronton', W / 2 - 0.12, 3.6, 1.0, 0.24, 1.18, 0.2, marbre)
foyer, n, l, p = principled('foyer'); p.inputs['Base Color'].default_value = (0.03, 0.03, 0.03, 1)
boite('cheminee_foyer', W / 2 - 0.02, 3.6, 0.45, 0.04, 1.18, 0.9, foyer)


# ---------------------------------------------------------------- herringbone parquet (bâtons rompus), laid from the windows
L, Lg, ep = 0.42, 0.07, 0.016
JEU = 0.0025   # joint between planks
proto = bpy.data.meshes.new('lame')
x, y, z = L / 2 - JEU, Lg / 2 - JEU, ep / 2
proto.from_pydata([(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z), (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)], [],
                  [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
proto.materials.append(chene)
# herringbone in a frame turned 45°: staircases of a horizontal plank H_k and a vertical one V_k, repeated
# along (L, -L); H_k covers [kW, kW+L] x [kW, kW+W], V_k covers [kW+L, kW+L+W] x [kW+W-L, kW+W]
s2 = math.sqrt(0.5)
lames = []
for m_ in range(-40, 41):
    for k in range(-260, 261):
        du, dv = m_ * L, -m_ * L
        for (u, v, ang) in ((k * Lg + L / 2 + du, k * Lg + Lg / 2 + dv, 45), (k * Lg + L + Lg / 2 + du, k * Lg + Lg - L / 2 + dv, 135)):
            cx, cy = (u - v) * s2, (u + v) * s2
            if -W / 2 - 0.35 < cx < W / 2 + 0.35 and -0.35 < cy < D + 0.05:
                lames.append((cx, cy, ang))
# order: from the windows (high y) towards the camera, in a soft wave
debut_pose, fin_pose = 18, 96
for (cx, cy, ang) in lames:
    ob = bpy.data.objects.new('lame', proto)
    sc.collection.objects.link(ob)
    ob.location = (cx, cy, ep / 2 + 0.001)
    ob.rotation_euler = (0, 0, math.radians(ang))
    t = 1 - (cy / D)
    t = min(1, max(0, t + 0.06 * math.sin(cx * 1.7) + random.uniform(-0.02, 0.02)))
    f0 = int(debut_pose + t * (fin_pose - debut_pose))
    ob.hide_render = True; ob.keyframe_insert('hide_render', frame=1); ob.keyframe_insert('hide_render', frame=max(1, f0 - 1))
    ob.hide_render = False; ob.keyframe_insert('hide_render', frame=f0)
    ob.scale = (0.05, 1, 1); ob.location.z = 0.03
    ob.keyframe_insert('scale', frame=f0); ob.keyframe_insert('location', frame=f0)
    ob.scale = (1, 1, 1); ob.location.z = ep / 2 + 0.001
    ob.keyframe_insert('scale', frame=f0 + 7); ob.keyframe_insert('location', frame=f0 + 7)
print('lames', len(lames))

# ---------------------------------------------------------------- mouldings: wainscot panels and cornice grow in
def cadre_moulure(cote, yc, zc, larg, haut, f0):
    xw = (W / 2 - 0.012) * cote
    morceaux_ = [(yc, zc + haut / 2, larg, 0.035), (yc, zc - haut / 2, larg, 0.035), (yc - larg / 2, zc, 0.035, haut), (yc + larg / 2, zc, 0.035, haut)]
    for (py, pz, sy, sz) in morceaux_:
        ob = boite('moulure', xw, py, pz, 0.025, sy, sz, blanc)
        ob.scale = (1, 0.001, 0.001); ob.keyframe_insert('scale', frame=f0)
        ob.scale = (1, 1, 1); ob.keyframe_insert('scale', frame=f0 + 10)


for (cx, cy, sx, sy) in [(-W / 2 + 0.02, D / 2, 0.04, D), (W / 2 - 0.02, D / 2, 0.04, D), (0, 0.02, W, 0.04)]:
    ob = boite('cimaise', cx, cy, 0.95, sx, sy, 0.05, blanc)
    ob.scale = (1, 1, 0.001); ob.keyframe_insert('scale', frame=90)
    ob.scale = (1, 1, 1); ob.keyframe_insert('scale', frame=100)
for i, yc in enumerate((0.9, 1.9, 5.2, 6.2)):
    cadre_moulure(-1, yc, 0.55, 0.8, 0.5, 92 + i * 3)
    cadre_moulure(-1, yc, 1.95, 0.8, 1.5, 96 + i * 3)
cadre_moulure(1, 3.6, 2.15, 1.3, 1.5, 108)
for i, yc in enumerate((1.1, 6.0)):
    cadre_moulure(1, yc, 0.55, 0.9, 0.5, 100 + i * 3)
    cadre_moulure(1, yc, 1.95, 0.9, 1.5, 104 + i * 3)
for (cx, cy, sx, sy) in [(0, 0.06, W, 0.12), (0, D - 0.06, W, 0.12), (-W / 2 + 0.06, D / 2, 0.12, D), (W / 2 - 0.06, D / 2, 0.12, D)]:
    ob = boite('corniche', cx, cy, H - 0.07, sx, sy, 0.14, blanc)
    ob.scale = (1, 1, 0.001); ob.keyframe_insert('scale', frame=100)
    ob.scale = (1, 1, 1); ob.keyframe_insert('scale', frame=116)
plinthes = [(-W / 2 + 0.01, D / 2, 0.02, D), (W / 2 - 0.01, D / 2, 0.02, D), (0, 0.01, W, 0.02)] + [((a_ + b_) / 2, D - 0.01, b_ - a_, 0.02) for a_, b_ in morceaux]
for (cx, cy, sx, sy) in plinthes:
    ob = boite('plinthe', cx, cy, 0.06, sx, sy, 0.12, blanc)
    ob.scale = (1, 1, 0.001); ob.keyframe_insert('scale', frame=96)
    ob.scale = (1, 1, 1); ob.keyframe_insert('scale', frame=108)

# ---------------------------------------------------------------- staging: the furniture arrives once the room is finished (CC0 models)
MEUBLES = {   # model: (x, y, z, turn in degrees)
    'sofa_03': (-1.15, 4.6, 0, 90),
    'modern_coffee_table_01': (0.35, 4.6, 0, 0),
    'mid_century_lounge_chair': (1.75, 5.95, 0, 325),
    'side_table_01': (-1.15, 6.35, 0, 0),
    'ceramic_vase_01': (-1.15, 6.35, 0.55, 0),
    'potted_plant_02': (-2.45, 6.55, 0, 0),
    'modern_ceiling_lamp_01': (0.35, 4.6, H - 1.17 - 0.016, 0),
}
for k, (nom, (x, y, z, tour)) in enumerate(MEUBLES.items()):
    avant = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS, 'modeles', nom, nom + '.gltf'))
    socle = bpy.data.objects.new('meuble_' + nom, None); sc.collection.objects.link(socle)
    f0 = 122 + 4 * k
    for o in set(bpy.data.objects) - avant - {socle}:
        if o.parent is None:
            o.parent = socle
        for fr, cache in ((1, True), (f0 - 1, True), (f0, False)):
            o.hide_render = cache; o.keyframe_insert('hide_render', frame=fr)
    socle.rotation_euler.z = math.radians(tour)
    for fr, haut, taille in ((f0, 0.10, 0.92), (f0 + 10, 0.0, 1.0)):
        socle.location = (x, y, z + 0.016 + haut); socle.scale = (taille,) * 3
        socle.keyframe_insert('location', frame=fr); socle.keyframe_insert('scale', frame=fr)

# ---------------------------------------------------------------- light: afternoon sun, then a warm evening
soleil = bpy.data.lights.new('soleil', 'SUN'); soleil.angle = math.radians(2.5)
so = bpy.data.objects.new('soleil', soleil); sc.collection.objects.link(so)
so.rotation_euler = (math.radians(62), 0, math.radians(200))
cle(soleil, 'energy', [(1, 7.0), (110, 7.0), (160, 4.5)])
cle(soleil, 'color', [(1, (1.0, 0.95, 0.88)), (110, (1.0, 0.92, 0.80)), (160, (1.0, 0.62, 0.36))])
cle(so, 'rotation_euler', [(1, (math.radians(58), 0, math.radians(196))), (160, (math.radians(76), 0, math.radians(206)))])
for k, fx in enumerate(fen_x):           # soft light coming through each window
    a = bpy.data.lights.new(f'fenetre_{k}', 'AREA'); a.shape = 'RECTANGLE'; a.size = fen_w; a.size_y = fen_h
    ao = bpy.data.objects.new(f'fenetre_{k}', a); sc.collection.objects.link(ao)
    ao.location = (fx, D - 0.05, allege + fen_h / 2); ao.rotation_euler = (math.radians(-90), 0, 0); ao.visible_camera = False
    cle(a, 'energy', [(1, 25), (110, 25), (160, 12)])
    cle(a, 'color', [(1, (0.85, 0.9, 1.0)), (160, (1.0, 0.75, 0.55))])
lampe = bpy.data.lights.new('lustre', 'POINT'); lampe.shadow_soft_size = 0.4; lampe.color = (1.0, 0.72, 0.45)
lo = bpy.data.objects.new('lustre', lampe); sc.collection.objects.link(lo); lo.location = (0.35, 4.6, 2.15)   # inside the ceiling lamp
cle(lampe, 'energy', [(1, 0), (120, 0), (155, 420)])
monde = bpy.data.worlds.new('monde'); sc.world = monde; monde.use_nodes = True
nw = monde.node_tree.nodes; lw = monde.node_tree.links
bg = next(x for x in nw if x.type == 'BACKGROUND')
env = nw.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load(os.path.join(ASSETS, 'borghese_gardens_2k.hdr'))
cw = nw.new('ShaderNodeTexCoord'); mw = nw.new('ShaderNodeMapping'); mw.inputs['Rotation'].default_value = (0, 0, math.radians(float(os.environ.get('HDRI_ROT', '0'))))
lw.new(cw.outputs['Generated'], mw.inputs['Vector']); lw.new(mw.outputs[0], env.inputs['Vector'])
soir = nw.new('ShaderNodeMix'); soir.data_type = 'RGBA'; soir.blend_type = 'MULTIPLY'; soir.inputs['Factor'].default_value = 1.0
lw.new(env.outputs['Color'], soir.inputs[6]); lw.new(soir.outputs[2], bg.inputs['Color'])
cle(soir.inputs[7], 'default_value', [(1, (1, 1, 1, 1)), (110, (1, 1, 1, 1)), (160, (1.0, 0.62, 0.40, 1))])
cle(bg.inputs['Strength'], 'default_value', [(1, 1.0), (110, 1.0), (160, 0.55)])

# ---------------------------------------------------------------- camera: a slow walk into the room
cam = bpy.data.cameras.new('cam'); cam.lens = 22; cam.shift_y = -0.16
cam.dof.use_dof = True; cam.dof.focus_distance = 4.0; cam.dof.aperture_fstop = 4.0   # a soft depth, like a photo
co = bpy.data.objects.new('cam', cam); sc.collection.objects.link(co); sc.camera = co
cible = bpy.data.objects.new('cible', None); sc.collection.objects.link(cible)
contrainte = co.constraints.new('TRACK_TO'); contrainte.target = cible
cle(co, 'location', [(1, Vector((-2.2, 0.35, 1.6))), (160, Vector((-1.5, 1.6, 1.45)))])
cle(cible, 'location', [(1, Vector((0.9, 6.8, 1.45))), (160, Vector((1.3, 6.9, 1.35)))])
for ob in (co, cible):
    if ob.animation_data and ob.animation_data.action:
        try:
            for fc in ob.animation_data.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = 'SINE'; kp.easing = 'EASE_IN_OUT'
        except AttributeError:
            pass

# ---------------------------------------------------------------- render
r = sc.render
r.engine = 'BLENDER_EEVEE'
r.resolution_x, r.resolution_y, r.resolution_percentage = LARGEUR, int(LARGEUR * 9 / 16), 100
r.image_settings.file_format = 'PNG'
ev = sc.eevee
for nom_, val in (('taa_render_samples', 48), ('use_raytracing', True), ('use_shadows', True), ('use_gtao', True), ('use_bloom', True)):
    try:
        setattr(ev, nom_, val)
    except Exception:
        pass
if os.environ.get('MOTEUR') == 'CYCLES':   # on a cloud NVIDIA GPU (Modal): path tracing, denoised
    r.engine = 'CYCLES'
    sc.cycles.device = 'GPU'
    sc.cycles.samples = int(os.environ.get('ECHANTILLONS', '96'))
    sc.cycles.use_denoising = True
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for type_ in ('OPTIX', 'CUDA'):
        try:
            prefs.compute_device_type = type_
            prefs.get_devices()
            if any(d.type != 'CPU' for d in prefs.devices):
                break
        except TypeError:
            pass
    for d in prefs.devices:
        d.use = d.type != 'CPU'
    print('cycles', prefs.compute_device_type, [d.name for d in prefs.devices if d.use], flush=True)
try:
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = -0.4
except Exception:
    pass
os.makedirs(OUT, exist_ok=True)
images = range(1, N + 1) if QUELLES == 'all' else [] if QUELLES == 'none' else [int(v) for v in QUELLES.split(',')]   # 'none': build only (live Blender)
for fr in images:
    sc.frame_set(fr)
    r.filepath = os.path.join(OUT, f'f{fr:03d}.png')
    bpy.ops.render.render(write_still=True)
    print('rendu', fr, flush=True)
