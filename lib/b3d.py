"""b3d: the building blocks of a Blender scene written in Python (runs inside Blender 5.3.1, `import b3d`).

A scene script imports this module, builds its set with the helpers, animates it, then calls `s.render()`:

    import os, sys; sys.path.insert(0, os.environ.get('B3D_LIB', os.path.dirname(os.path.abspath(__file__))))
    import b3d
    s = b3d.Scene(frames=160)
    oak = b3d.pbr('oak_veneer_01')[0]          # Poly Haven id, or 'acg:Wood049' for ambientCG
    ...
    s.render()

Command line (render machines):  blender -b --factory-startup -P scene.py -- <out_dir> <all|none|1,60,160> <width> [aspect]
Environment: B3D_ASSETS (asset cache, default ./assets), B3D_ENGINE (cycles | eevee, default cycles),
B3D_SAMPLES (Cycles samples, default 24, adaptive, denoised at high quality), B3D_GUIDING (1: path guiding).
render() also writes <out_dir>/b3d-<first frame>.json: engine, device, seconds per frame, notes (s.note), extensions.
Assets: Poly Haven and ambientCG (both CC0, public APIs, no key), downloaded once and cached.
"""
import json
import math
import os
import random
import sys
import time
import urllib.request
import zipfile
from mathutils import Matrix, Vector

import bpy

ASSETS = os.environ.get('B3D_ASSETS', os.path.join(os.getcwd(), 'assets'))
_API = 'https://api.polyhaven.com'
_SOURCES = []   # meshes scatter() instances: hidden while Freestyle lines render
_PARTS = {}  # model name -> its prepared meshes (parts()), so a model used twice is merged once
_REPORT = {'notes': {}, 'extensions': {}}


# ---------------------------------------------------------------- assets (Poly Haven and ambientCG, CC0, cached)
def _get(url):
    # Poly Haven's API terms ask for a User-Agent naming the tool
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'b3d-scene-builder'}), timeout=120)


def _save(url, base, rel):
    dest = os.path.join(base, rel)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with _get(url) as r, open(dest, 'wb') as f:
        f.write(r.read())
    return rel


def _ambientcg(aid, base, res):
    """ambientCG material zip (<id>_2K-JPG.zip): Color, NormalGL, Roughness kept under Poly Haven's map names."""
    z = os.path.join(base, _save(f'https://ambientcg.com/get?file={aid}_{res.upper()}-JPG.zip', base, 'maps.zip'))
    rel = {}
    with zipfile.ZipFile(z) as zf:
        for name in zf.namelist():
            for suffix, carte in (('_Color.jpg', 'Diffuse'), ('_NormalGL.jpg', 'nor_gl'), ('_Roughness.jpg', 'Rough')):
                if name.endswith(suffix):
                    zf.extract(name, base)
                    rel[carte] = name
    os.remove(z)
    return rel


def asset(kind, ident, res='2k'):
    """Path of an asset, downloaded once into the cache (relative names kept, so the cache can move).
    kind: 'texture' -> dict of maps {Diffuse, nor_gl, Rough}; 'hdri' -> .hdr path; 'model' -> .gltf path.
    ident: a Poly Haven slug (oak_veneer_01), or 'acg:<id>' for an ambientCG material (acg:Wood049)."""
    base = os.path.join(ASSETS, ident.replace(':', '_'))
    marque = os.path.join(base, f'.{kind}-{res}.json')
    if not os.path.exists(marque):
        if ident.startswith('acg:'):
            rel = _ambientcg(ident[4:], base, res)
        else:
            files = json.load(_get(f'{_API}/files/{ident}'))
            if kind == 'hdri':
                rel = _save(files['hdri'][res]['hdr']['url'], base, f'{ident}_{res}.hdr')
            elif kind == 'model':
                e = files['gltf'][res]['gltf']
                rel = _save(e['url'], base, f'{ident}.gltf')
                for chemin, inc in e.get('include', {}).items():
                    _save(inc['url'], base, chemin)
            else:
                rel = {}
                for carte in ('Diffuse', 'nor_gl', 'Rough'):
                    if carte in files:
                        e = files[carte][res].get('jpg') or files[carte][res]['png']
                        rel[carte] = _save(e['url'], base, os.path.basename(e['url']))
        json.dump(rel, open(marque, 'w'))
    rel = json.load(open(marque))
    return {k: os.path.join(base, v) for k, v in rel.items()} if isinstance(rel, dict) else os.path.join(base, rel)


def download(url):
    """Any public file (an OFL font from github.com/google/fonts, a CC0 asset) cached under its name."""
    rel = os.path.join('_web', os.path.basename(url.split('?')[0]))
    if not os.path.exists(os.path.join(ASSETS, rel)):
        _save(url, ASSETS, rel)
    return os.path.join(ASSETS, rel)


def extension(ident):
    """Enables an extension from extensions.blender.org (all of outils/extensions.txt are installed on the machines).
    Its operators are then in bpy.ops; most need an active object: see references/capacites.md."""
    bpy.ops.preferences.addon_enable(module=f'bl_ext.user_default.{ident}')   # installed by outils/extensions.py
    _REPORT['extensions'][ident] = 'enabled'


# ---------------------------------------------------------------- scene
class Scene:
    """Clears the file, reads the command line, sets the timeline and the colour; render() writes f001.png..."""

    def __init__(self, frames=160, fps=24, seed=7, exposure=-0.4, look='Medium High Contrast'):
        a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
        self.out = a[0] if a else os.path.join(os.getcwd(), 'rendu')
        self.which = a[1] if len(a) > 1 else 'none'
        self.width = int(a[2]) if len(a) > 2 else 1600
        self.aspect = float(a[3]) if len(a) > 3 else 16 / 9
        self.frames = frames
        random.seed(seed)
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        self.sc = sc = bpy.context.scene
        sc.frame_start, sc.frame_end, sc.render.fps = 1, frames, fps
        sc.world = bpy.data.worlds.new('world')   # 5.x: comes with its node tree (use_nodes is deprecated)
        vs = sc.view_settings
        vs.view_transform, vs.exposure = 'AgX', exposure
        for name in (f'AgX - {look}', look):   # AgX looks: Punchy, High Contrast, Medium High/Low Contrast, Base Contrast...
            try:
                vs.look = name
                break
            except TypeError:
                continue

    def note(self, key, value):
        """Anything worth reading after the render (a measure, a check): lands in manifest.json."""
        _REPORT['notes'][key] = value

    def export_glb(self, name='model', objects=None, draco=True, image_format='WEBP'):
        """Writes <out>/<name>.glb for a page that shows the model live (three.js, <model-viewer>): Y up, modifiers
        applied, Draco-compressed geometry, WebP textures. objects: what to export (default: every visible object).
        glTF keeps only the Principled BSDF and image textures: procedural nodes must be baked first (b3d.bake)."""
        if objects is not None:
            for o in [x for x in objects if x.type in ('CURVE', 'FONT')]:
                to_mesh(o)                  # text and curves leave as meshes
            for o in bpy.context.view_layer.objects:
                o.select_set(o in objects or any(o in x.children_recursive for x in objects))
        os.makedirs(self.out, exist_ok=True)
        path = os.path.join(self.out, f'{name}.glb')
        bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_apply=True, export_yup=True,
                                  export_image_format=image_format, export_draco_mesh_compression_enable=draco,
                                  use_selection=objects is not None, export_cameras=False, export_lights=False)
        _REPORT['notes'][f'{name}.glb'] = f'{os.path.getsize(path) / 1e6:.2f} MB'
        return path

    def _post(self):
        """The compositor chain (5.x node group API): returns (tree, render layers node, output node); effects insert
        themselves before the output, so glow() and haze() stack in call order."""
        if not getattr(self, '_tree', None):
            tree = bpy.data.node_groups.new('b3d_post', 'CompositorNodeTree')
            self.sc.compositing_node_group = tree
            tree.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
            rl, out = tree.nodes.new('CompositorNodeRLayers'), tree.nodes.new('NodeGroupOutput')
            tree.links.new(rl.outputs['Image'], out.inputs['Image'])
            self._tree = (tree, rl, out)
        return self._tree

    def haze(self, color=(0.85, 0.75, 0.65), start=20.0, depth=200.0, amount=0.5):
        """Aerial perspective: far things fade towards `color` (mist pass, metres from the camera); the sky itself
        keeps its gradient (masked by depth). The cheap, controllable alternative to a volumetric world."""
        tree, rl, out = self._post()
        self.sc.view_layers[0].use_pass_mist = self.sc.view_layers[0].use_pass_z = True
        ms = self.sc.world.mist_settings
        ms.start, ms.depth, ms.falloff = start, depth, 'QUADRATIC'
        last = out.inputs['Image'].links[0].from_socket
        mul, mix = tree.nodes.new('ShaderNodeMath'), tree.nodes.new('ShaderNodeMix')
        mul.operation, mul.inputs[1].default_value = 'MULTIPLY', amount
        mix.data_type, mix.inputs[7].default_value = 'RGBA', (*color[:3], 1)
        solid, k = tree.nodes.new('ShaderNodeMath'), tree.nodes.new('ShaderNodeMath')
        solid.operation, solid.inputs[1].default_value = 'LESS_THAN', 1e6     # geometry yes, sky (infinite depth) no
        k.operation = 'MULTIPLY'
        tree.links.new(rl.outputs['Depth'], solid.inputs[0])
        tree.links.new(rl.outputs['Mist'], mul.inputs[0]); tree.links.new(mul.outputs[0], k.inputs[0])
        tree.links.new(solid.outputs[0], k.inputs[1]); tree.links.new(k.outputs[0], mix.inputs['Factor'])
        tree.links.new(last, mix.inputs[6]); tree.links.new(mix.outputs[2], out.inputs['Image'])
        return mul.inputs[1]   # the amount, keyable (no haze on a dark void, haze once the sky shows)

    def grade(self, warm=0.0, contrast=0.0, saturation=1.0):
        """The final grade, after glow and haze: warm > 0 warms the whites (< 0 cools), contrast = an S-curve that
        clips nothing (0.03 to 0.08), saturation around 1 (above 1.1 looks cheap). A product on black: leave it."""
        tree, rl, out = self._post()
        def insert(node):
            last = out.inputs['Image'].links[0].from_socket
            tree.links.new(last, node.inputs['Image']); tree.links.new(node.outputs['Image'], out.inputs['Image'])
        if warm:
            mix = tree.nodes.new('ShaderNodeMix')
            mix.data_type, mix.blend_type, mix.inputs['Factor'].default_value = 'RGBA', 'MULTIPLY', 1.0
            mix.inputs[7].default_value = (1 + 0.08 * warm, 1.0, 1 - 0.08 * warm, 1)
            last = out.inputs['Image'].links[0].from_socket
            tree.links.new(last, mix.inputs[6]); tree.links.new(mix.outputs[2], out.inputs['Image'])
        if contrast:
            cu = tree.nodes.new('CompositorNodeCurveRGB')
            c = cu.mapping.curves[3]                       # the combined curve
            c.points.new(0.25, 0.25 - contrast); c.points.new(0.75, 0.75 + contrast)
            cu.mapping.update()
            insert(cu)
        if saturation != 1.0:
            hs = tree.nodes.new('CompositorNodeHueSat')
            hs.inputs['Saturation'].default_value = saturation
            insert(hs)

    def glow(self, strength=0.4, threshold=1.0, size=0.5):
        """Bloom around the brightest parts (highlights on metal, lit windows), in the compositor (5.x node group API)."""
        tree, rl, out = self._post()
        g = tree.nodes.new('CompositorNodeGlare')
        last = out.inputs['Image'].links[0].from_socket
        for name, value in (('Type', 'Bloom'), ('Quality', 'High'), ('Strength', strength), ('Threshold', threshold), ('Size', size)):
            g.inputs[name].default_value = value   # 5.x: the options are input sockets
        tree.links.new(last, g.inputs['Image'])
        tree.links.new(g.outputs['Image'], out.inputs['Image'])

    def lines(self, color=(1, 1, 1), thickness=1.2, alpha=None, exclude=()):
        """Freestyle outlines (silhouettes, creases, borders): the architect's-model look. alpha: [(frame, 0..1)] to fade;
        exclude: objects that get no lines (a sea, a sky dome, a ground that would draw the horizon). Once faded to 0,
        Freestyle is switched off for those frames: it rebuilds every instance (grass, trees) and fills the memory."""
        self.sc.render.use_freestyle = True
        fs = self.sc.view_layers[0].freestyle_settings
        fs.use_culling = True                      # only what the camera sees enters Freestyle's memory
        lineset = fs.linesets[0] if len(fs.linesets) else fs.linesets.new('b3d')
        if exclude:
            col = bpy.data.collections.new('b3d_no_lines')
            self.sc.collection.children.link(col)
            for o in exclude:
                col.objects.link(o)
            lineset.select_by_collection, lineset.collection, lineset.collection_negation = True, col, 'EXCLUSIVE'
        ls = lineset.linestyle
        ls.color, ls.thickness = color[:3], thickness * self.width / 1920   # same weight at 640, 1080 or 1920 px
        if alpha:
            key(ls, 'alpha', alpha)
        self._lines = ls
        return ls

    def motion_blur(self, shutter=0.5):
        self.sc.render.use_motion_blur = True
        self.sc.render.motion_blur_shutter = shutter

    def render(self, bounces=None):
        """Renders the frames asked on the command line. bounces: Cycles light bounces to raise, e.g. {'transmission': 12,
        'glossy': 6} for crystal, glassware, a watch glass over metal (the defaults 6 and 3 turn layered glass milky)."""
        sc, r = self.sc, self.sc.render
        r.resolution_x, r.resolution_y, r.resolution_percentage = self.width, round(self.width / self.aspect), 100
        r.image_settings.media_type = 'IMAGE'   # 5.x: media_type before file_format
        r.image_settings.file_format = 'PNG'
        if os.environ.get('B3D_ENGINE', 'cycles') == 'eevee':
            r.engine = 'BLENDER_EEVEE'
            for k, v in (('taa_render_samples', 64), ('use_raytracing', True), ('use_shadows', True)):
                if hasattr(sc.eevee, k):
                    setattr(sc.eevee, k, v)
        else:
            r.engine = 'CYCLES'
            c = sc.cycles   # best denoiser at every sample count: rendre.py --qualite haute (24) or max (128 + guiding)
            c.samples, c.use_adaptive_sampling, c.adaptive_threshold = int(os.environ.get('B3D_SAMPLES', '24')), True, 0.01
            c.use_denoising, c.denoiser = True, 'OPENIMAGEDENOISE'
            c.denoising_input_passes, c.denoising_prefilter, c.denoising_quality = 'RGB_ALBEDO_NORMAL', 'ACCURATE', 'HIGH'
            c.use_animated_seed = True   # noise changes every frame: no fixed pattern for the denoiser to smear
            c.use_guiding = os.environ.get('B3D_GUIDING', '0') == '1'   # path guiding (CPU only), on with --qualite max
            c.sample_clamp_indirect, c.blur_glossy = 10.0, 0.5             # fireflies: clamp bright bounces, soften glossy paths
            c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = 8, 3, 3, 6   # manual: enough for animation
            for k, v in (bounces or {}).items():
                setattr(c, f'{k}_bounces', v)
            c.max_bounces = max(c.max_bounces, *(bounces or {0: 0}).values())
            c.caustics_reflective = c.caustics_refractive = False           # caustics: noise for little gain
            prefs, gpu = bpy.context.preferences.addons['cycles'].preferences, False
            for t in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI', 'METAL'):
                try:
                    prefs.compute_device_type = t
                except TypeError:
                    continue
                prefs.get_devices()
                gpu = any(d.type != 'CPU' for d in prefs.devices)
                if gpu:
                    break
            for d in prefs.devices:
                d.use = d.type != 'CPU'
            sc.cycles.device = 'GPU' if gpu else 'CPU'
        frames = range(1, self.frames + 1) if self.which == 'all' else [] if self.which == 'none' else [int(v) for v in self.which.split(',')]
        _REPORT.update(engine=r.engine, device=getattr(sc.cycles, 'device', ''), look=sc.view_settings.look,
                       size=f'{r.resolution_x}x{r.resolution_y}', samples=getattr(sc.cycles, 'samples', None), seconds={})
        print('b3d', json.dumps({k: v for k, v in _REPORT.items() if k != 'seconds'}), flush=True)
        os.makedirs(self.out, exist_ok=True)
        for fr in frames:
            t0 = time.time()
            sc.frame_set(fr)
            if getattr(self, '_lines', None):
                r.use_freestyle = self._lines.alpha > 0.001
                for src in _SOURCES:               # lines and scattered copies never share a frame: 16 GB is not enough
                    src.hide_render = r.use_freestyle
            r.filepath = os.path.join(self.out, f'f{fr:03d}.png')
            bpy.ops.render.render(write_still=True)
            _REPORT['seconds'][fr] = round(time.time() - t0, 1)
            print('rendu', fr, _REPORT['seconds'][fr], 's', flush=True)
        if frames:
            json.dump(_REPORT, open(os.path.join(self.out, f'b3d-{frames[0]:03d}.json'), 'w'))


# ---------------------------------------------------------------- animation
def key(target, path, values, interp=None):
    """values: [(frame, value), ...]; target is an object, a light, a material socket or any keyable property.
    Default Bezier keys ease in and out (still at both ends: loops close cleanly). interp='LINEAR': constant speed
    (turntables, a hand turning exactly one turn in a loop); 'CONSTANT': a cut."""
    for fr, v in values:
        setattr(target, path, v)
        target.keyframe_insert(path, frame=fr)
    if interp:                        # written on the keys themselves: the preference for new keys is ignored by scripts
        from bpy_extras.anim_utils import action_get_channelbag_for_slot
        anim, where = target.id_data.animation_data, target.path_from_id(path)
        for fc in action_get_channelbag_for_slot(anim.action, anim.action_slot).fcurves:
            if fc.data_path == where:
                for k in fc.keyframe_points:
                    k.interpolation = interp


def appear(obj, frame, length=10, mode='grow', lift=0.10, children=True, hide=True):
    """Arrives at `frame`: 'grow' (rises from the floor), 'stretch' (unrolls along its length, for planks and boards),
    'drop' (falls into place), 'pop' (scales up from nothing). hide=False keeps it visible in its start state before
    `frame` (a 'grow' then shows its flat footprint: with s.lines() that is the plan the building rises from)."""
    parts = [obj] + (list(obj.children_recursive) if children else [])
    for o in parts if hide else []:
        for fr, h in ((1, True), (max(1, frame - 1), True), (frame, False)):
            o.hide_render = h; o.keyframe_insert('hide_render', frame=fr)
    base_loc, base_scale = obj.location.copy(), obj.scale.copy()
    start_scale = {'grow': (base_scale.x, base_scale.y, 0.001), 'stretch': (base_scale.x * 0.05, base_scale.y, base_scale.z),
                   'drop': base_scale * 0.92, 'pop': base_scale * 0.001}[mode]
    start_loc = base_loc + Vector((0, 0, {'drop': lift, 'stretch': 0.03}.get(mode, 0)))
    if mode == 'grow':   # squashed onto its own bottom, so it rises from where it stands
        c, size = bounds([obj])
        start_loc.z += (c.z - size.z / 2) - obj.matrix_world.translation.z
    for fr, loc, scale in ((frame, start_loc, start_scale), (frame + length, base_loc, base_scale)):
        obj.location, obj.scale = loc, scale
        obj.keyframe_insert('location', frame=fr); obj.keyframe_insert('scale', frame=fr)


# ---------------------------------------------------------------- geometry
def box(name, center, size, mat=None):
    """A box of size (x, y, z) metres centred on `center`, faces pointing out: walls, frames, furniture blocks."""
    me = bpy.data.meshes.new(name)
    x, y, z = (s / 2 for s in size)
    me.from_pydata([(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z), (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)], [],
                   [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    ob = bpy.data.objects.new(name, me)
    ob.location = center
    bpy.context.scene.collection.objects.link(ob)
    if mat:
        me.materials.append(mat)
    return ob


def disc(name, center, radius, height, mat=None, segments=96):
    """A cylinder standing on z = center.z - height/2: round plinths, islands, tables, columns, coins."""
    import bmesh
    me, bm = bpy.data.meshes.new(name), bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=radius, radius2=radius, depth=height)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = len(p.vertices) == 4        # smooth sides, flat caps
    ob = bpy.data.objects.new(name, me)
    ob.location = center
    bpy.context.scene.collection.objects.link(ob)
    if mat:
        me.materials.append(mat)
    return ob


def sweep(mat, width=14.0, depth=8.0, height=7.0, radius=2.5, y=2.0):
    """Studio backdrop: a floor (z = 0) that curves up into a back wall at `y`, so no horizon line shows."""
    prof = [(-depth, 0.0), (0.0, 0.0)] + [(radius * math.sin(a), radius * (1 - math.cos(a))) for a in
                                          (math.pi / 2 * i / 16 for i in range(1, 17))] + [(radius, height)]
    me = bpy.data.meshes.new('sweep')
    me.from_pydata([(x, y + py, pz) for py, pz in prof for x in (-width / 2, width / 2)], [],
                   [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)])
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat)
    ob = bpy.data.objects.new('sweep', me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def empty(name, location=(0, 0, 0)):
    """An empty: a parent, a camera or light target."""
    o = bpy.data.objects.new(name, None)
    o.location = location
    bpy.context.scene.collection.objects.link(o)
    return o


def herringbone(xmin, xmax, ymin, ymax, mat, plank=(0.42, 0.07, 0.016), gap=0.0025, z=0.0):
    """Herringbone (bâtons rompus): the plank objects covering the rectangle at ±45°, sharing one mesh.
    Staircases of a horizontal plank H_k and a vertical one V_k in a frame turned 45°, repeated along (L, -L)."""
    L, W, ep = plank
    proto = bpy.data.meshes.new('plank')
    x, y, h = L / 2 - gap, W / 2 - gap, ep / 2
    proto.from_pydata([(-x, -y, -h), (x, -y, -h), (x, y, -h), (-x, y, -h), (-x, -y, h), (x, -y, h), (x, y, h), (-x, y, h)], [],
                      [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    proto.materials.append(mat)
    s2, reach = math.sqrt(0.5), 2 * max(abs(xmin), abs(xmax), abs(ymin), abs(ymax)) + 1
    out = []
    for m in range(-int(reach / L) - 2, int(reach / L) + 3):
        for k in range(-int(reach / W) - 2, int(reach / W) + 3):
            for u, v, ang in ((k * W + L / 2 + m * L, k * W + W / 2 - m * L, 45), (k * W + L + W / 2 + m * L, k * W + W - L / 2 - m * L, 135)):
                cx, cy = (u - v) * s2, (u + v) * s2
                if xmin - 0.35 < cx < xmax + 0.35 and ymin - 0.35 < cy < ymax:
                    ob = bpy.data.objects.new('plank', proto)
                    bpy.context.scene.collection.objects.link(ob)
                    ob.location = (cx, cy, z + h + 0.001)
                    ob.rotation_euler = (0, 0, math.radians(ang))
                    out.append(ob)
    return out


def model(ident, location, turn=0.0, res='1k'):
    """A Poly Haven model (real-world scale) under one empty, placed and turned about Z (degrees)."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=asset('model', ident, res))
    root = empty('model_' + ident, location)
    for o in set(bpy.data.objects) - before - {root}:
        if o.parent is None:
            o.parent = root
    root.rotation_euler.z = math.radians(turn)
    return root


def bevel(objs, width=0.01, segments=3):
    """Rounds every edge a little, as real edges are: highlights run along them and boxes stop looking like CG.
    Width in metres (1 cm walls and slabs, 2-3 mm furniture and objects); harden_normals keeps flat faces flat."""
    for o in objs:
        if o.type != 'MESH':
            continue
        m = o.modifiers.new('bevel', 'BEVEL')
        m.width, m.segments, m.limit_method, m.harden_normals = width, segments, 'ANGLE', True
        for p in o.data.polygons:
            p.use_smooth = True


def window(parent_center, width, height, facing='-y', frame=0.06, depth=0.1, cols=2, rows=1, mat=None, glass=None, sill=None):
    """A window or glazed door on a wall, centred on parent_center (on the wall's outer face): frame, mullions and
    transoms (cols x rows panes), a glass pane, an optional sill. facing: the wall's outside direction ('-y', '+y',
    '-x', '+x'). Returns the empty holding the parts (key or move it as one)."""
    root = empty('window', parent_center)
    root.rotation_euler.z = {'-y': 0, '+y': math.pi, '+x': math.pi / 2, '-x': -math.pi / 2}[facing]
    parts = []
    w, h, f = width, height, frame
    bars = [(0, (h - f) / 2, w, f), (0, -(h - f) / 2, w, f), (-(w - f) / 2, 0, f, h), ((w - f) / 2, 0, f, h)]
    bars += [(-w / 2 + k * w / cols, 0, f * 0.7, h - 2 * f) for k in range(1, cols)]
    bars += [(0, -h / 2 + k * h / rows, w - 2 * f, f * 0.7) for k in range(1, rows)]
    for x, z, sx, sz in bars:
        parts.append(box('frame', (x, -depth / 2, z), (sx, depth, sz), mat))
    parts.append(box('glass', (0, -depth / 2, 0), (w - 2 * f, 0.012, h - 2 * f), glass))
    if sill:
        parts.append(box('sill', (0, -depth - 0.03, -h / 2 - 0.02), (w + 0.1, 0.12, 0.04), sill))
    for o in parts:
        o.parent = root
    return root


def parts(source):
    """The separate things inside a model, each one mesh ready to copy: parts that overlap are merged (trunk + leaves =
    one tree), parts that stand apart stay apart (Poly Haven packs: rock_moss_set_02 = 7 rocks, searsia_lucida =
    3 shrubs). Each comes back with its origin at its own foot centre, parked out of shot (z = -500): place copies with
    instance(part, loc, turn, scale), or let scatter() pick among them. A mesh comes back as is. Hide the model itself."""
    if source.type == 'MESH':
        return [source]
    if source.name in _PARTS:                          # a model used twice (trees and shrubs) is merged once
        return _PARTS[source.name]
    meshes = [o for o in source.children_recursive if o.type == 'MESH']
    boxes = [bounds([o]) for o in meshes]
    groups = []
    def same(a, b):                                    # parts of one object: their plans overlap by more than half
        (ca, sa), (cb, sb) = a, b
        ix = min(ca.x + sa.x / 2, cb.x + sb.x / 2) - max(ca.x - sa.x / 2, cb.x - sb.x / 2)
        iy = min(ca.y + sa.y / 2, cb.y + sb.y / 2) - max(ca.y - sa.y / 2, cb.y - sb.y / 2)
        return ix > 0 and iy > 0 and ix * iy > 0.5 * min(sa.x * sa.y, sb.x * sb.y)
    for i, box in enumerate(boxes):                    # variants side by side touch at the edges only
        hit = [gr for gr in groups if any(same(box, boxes[j]) for j in gr)]
        merged_group = [i] + [j for gr in hit for j in gr]
        groups = [gr for gr in groups if gr not in hit] + [merged_group]
    out = []
    for k, gr in enumerate(groups):
        copies = []
        for j in gr:
            c = meshes[j].copy(); c.data = meshes[j].data.copy(); c.parent = None
            bpy.context.scene.collection.objects.link(c)
            c.matrix_world = meshes[j].matrix_world.copy()
            copies.append(c)
        if len(copies) > 1:
            with bpy.context.temp_override(active_object=copies[0], selected_editable_objects=copies, selected_objects=copies):
                bpy.ops.object.join()
        v = copies[0]
        v.data.transform(v.matrix_world)
        lo = [min(p.co[i] for p in v.data.vertices) for i in range(3)]
        hi = [max(p.co[i] for p in v.data.vertices) for i in range(3)]
        v.data.transform(Matrix.Translation(Vector(((lo[0] + hi[0]) / -2, (lo[1] + hi[1]) / -2, -lo[2]))))
        v.matrix_world = Matrix.Translation((0, 0, -500))    # instances ignore its place; out of every shot
        v.name = f'{source.name}_{k}'
        out.append(v)
    _PARTS[source.name] = out
    return out


def scatter(surface, source, density=50.0, scale=(0.7, 1.3), seed=0, align=False, within=None, avoid=(), margin=1.0, zmin=None):
    """Scatters copies of `source` over `surface`: a mesh, or a whole model() (overlapping parts merged, separate
    variants picked at random per point). Density per square metre on the faces that look up (not sides nor
    undersides), random turn and size. Copies share their geometry and take the surface's visibility; the report gives
    the seeded area (copies = area x density); past ~150 000 a 16 GB machine runs short. On frames where s.lines()
    shows, the copies are off (Freestyle cannot hold them): let the lines fade before the cover grows.
    within=((x, y), radius): only that far from a point; avoid=[objects]: nothing closer than `margin` metres to them
    (the house, a terrace, paths, a dock); zmin: only above that height (in the surface's own space: no trees on a sea
    bed). Returns the density socket (key it to grow)."""
    bpy.context.view_layer.update()              # fresh matrices whatever was moved before
    variants = parts(source)
    g = bpy.data.node_groups.new('b3d_scatter', 'GeometryNodeTree')
    g.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    g.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    n, l = g.nodes, g.links
    sock = lambda node, name, kind: next(i for i in node.inputs if i.name == name and i.type == kind)   # by name and type: 5.x reordered them
    out_of = lambda node, kind: next(o for o in node.outputs if o.type == kind and o.enabled)
    gi, go, join = n.new('NodeGroupInput'), n.new('NodeGroupOutput'), n.new('GeometryNodeJoinGeometry')
    amount, share = n.new('ShaderNodeValue'), n.new('ShaderNodeMath')
    amount.outputs[0].default_value = density
    share.operation, share.inputs[1].default_value = 'DIVIDE', len(variants)
    l.new(amount.outputs[0], share.inputs[0])
    rot, size = n.new('FunctionNodeRandomValue'), n.new('FunctionNodeRandomValue')
    rot.data_type, size.data_type = 'FLOAT_VECTOR', 'FLOAT'
    sock(rot, 'Max', 'VECTOR').default_value = (0, 0, 2 * math.pi)
    sock(size, 'Min', 'VALUE').default_value, sock(size, 'Max', 'VALUE').default_value = scale
    normal, xyz, up = n.new('GeometryNodeInputNormal'), n.new('ShaderNodeSeparateXYZ'), n.new('FunctionNodeCompare')
    up.data_type, up.operation = 'FLOAT', 'GREATER_THAN'
    sock(up, 'B', 'VALUE').default_value = 0.5
    l.new(normal.outputs['Normal'], xyz.inputs[0]); l.new(xyz.outputs['Z'], sock(up, 'A', 'VALUE'))
    sx, sy, sz = surface.scale
    area = sum(f.area for f in surface.data.polygons if f.normal.z > 0.5) * sx * sy
    keep = up.outputs[0]
    if zmin is not None:
        pz, high, both0 = n.new('ShaderNodeSeparateXYZ'), n.new('FunctionNodeCompare'), n.new('FunctionNodeBooleanMath')
        high.data_type, high.operation, both0.operation = 'FLOAT', 'GREATER_THAN', 'AND'
        sock(high, 'B', 'VALUE').default_value = zmin
        l.new(n.new('GeometryNodeInputPosition').outputs['Position'], pz.inputs[0]); l.new(pz.outputs['Z'], sock(high, 'A', 'VALUE'))
        l.new(keep, both0.inputs[0]); l.new(high.outputs[0], both0.inputs[1])
        keep = both0.outputs[0]
    if within:
        (cx, cy), radius = within
        c = surface.matrix_world.inverted() @ Vector((cx, cy, surface.matrix_world.translation.z))
        pos, flat, far, near, both = (n.new('GeometryNodeInputPosition'), n.new('ShaderNodeVectorMath'), n.new('ShaderNodeVectorMath'),
                                      n.new('FunctionNodeCompare'), n.new('FunctionNodeBooleanMath'))
        flat.operation, flat.inputs[1].default_value = 'MULTIPLY', (1, 1, 0)
        far.operation, far.inputs[1].default_value = 'DISTANCE', (c.x, c.y, 0)
        near.data_type, near.operation = 'FLOAT', 'LESS_THAN'
        sock(near, 'B', 'VALUE').default_value = radius / sx
        both.operation = 'AND'
        l.new(pos.outputs['Position'], flat.inputs[0]); l.new(flat.outputs[0], far.inputs[0])
        l.new(far.outputs['Value'], sock(near, 'A', 'VALUE')); l.new(keep, both.inputs[0]); l.new(near.outputs[0], both.inputs[1])
        keep, area = both.outputs[0], min(area, math.pi * radius ** 2)
    if avoid:
        join_av = n.new('GeometryNodeJoinGeometry')
        for o in avoid:
            oi = n.new('GeometryNodeObjectInfo'); oi.transform_space = 'RELATIVE'
            oi.inputs['Object'].default_value = o
            l.new(oi.outputs['Geometry'], join_av.inputs['Geometry'])
        prox, clear, both2 = n.new('GeometryNodeProximity'), n.new('FunctionNodeCompare'), n.new('FunctionNodeBooleanMath')
        prox.target_element = 'FACES'
        l.new(join_av.outputs['Geometry'], next(i for i in prox.inputs if i.type == 'GEOMETRY'))
        clear.data_type, clear.operation = 'FLOAT', 'GREATER_THAN'
        sock(clear, 'B', 'VALUE').default_value = margin
        l.new(prox.outputs['Distance'], sock(clear, 'A', 'VALUE'))
        both2.operation = 'AND'
        l.new(keep, both2.inputs[0]); l.new(clear.outputs[0], both2.inputs[1])
        keep = both2.outputs[0]
    l.new(gi.outputs['Geometry'], join.inputs['Geometry'])
    for k, v in enumerate(variants):             # one branch per variant, each its share of the density and its own seed
        dist, inst, info = n.new('GeometryNodeDistributePointsOnFaces'), n.new('GeometryNodeInstanceOnPoints'), n.new('GeometryNodeObjectInfo')
        dist.inputs['Seed'].default_value = seed + 97 * k
        info.inputs['Object'].default_value, info.inputs['As Instance'].default_value = v, False   # geometry: the surface's visibility
        l.new(gi.outputs['Geometry'], dist.inputs['Mesh']); l.new(keep, dist.inputs['Selection'])
        l.new(share.outputs[0], dist.inputs['Density'])
        l.new(dist.outputs['Points'], inst.inputs['Points']); l.new(info.outputs['Geometry'], inst.inputs['Instance'])
        l.new(dist.outputs['Rotation'] if align else out_of(rot, 'VECTOR'), inst.inputs['Rotation'])
        l.new(out_of(size, 'VALUE'), inst.inputs['Scale'])
        l.new(inst.outputs['Instances'], join.inputs['Geometry'])
        for ray in ('camera', 'diffuse', 'glossy', 'transmission', 'volume_scatter', 'shadow'):
            setattr(v, f'visible_{ray}', False)    # the source itself unseen (hide_render would drop it from the render)
        if v not in _SOURCES:
            _SOURCES.append(v)                     # render(): hidden on frames with lines (Freestyle loads every source mesh)
    l.new(join.outputs['Geometry'], go.inputs['Geometry'])
    _REPORT['notes'][f'scatter_{surface.name}_{source.name}'] = {'seeded_area_m2': round(area, 1), 'variants': len(variants),
                                                                  'copies_per_density_unit': round(area)}
    mod = surface.modifiers.new('scatter', 'NODES')
    mod.node_group = g
    return amount.outputs[0]   # key its default_value from 0 to make the cover grow in


def heightfield(name, fn, x=(-100.0, 100.0), y=(-100.0, 100.0), step=1.0, mat=None):
    """Ground of any shape: a grid over x and y (metres) whose height at each point is fn(x, y). fn is plain Python
    (noise from mathutils.noise, smoothstep, distance to a coast line, flat terraces...), so the same function also tells
    where to stand a tree (z = fn(x, y)). step: 1-2 m near the camera, 5-20 m for far land. Two fields that meet share
    their edge line exactly (same fn): no gap, no overlap. Returns the object."""
    nx, ny = int(round((x[1] - x[0]) / step)) + 1, int(round((y[1] - y[0]) / step)) + 1
    xs = [x[0] + (x[1] - x[0]) * i / (nx - 1) for i in range(nx)]
    ys = [y[0] + (y[1] - y[0]) * j / (ny - 1) for j in range(ny)]
    me = bpy.data.meshes.new(name)
    me.from_pydata([(a, b, fn(a, b)) for b in ys for a in xs], [],
                   [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1)])
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if mat:
        me.materials.append(mat)
    return ob


def terrain(name, center, size=(400.0, 200.0), height=25.0, mat=None, rise=60.0, seed=0, segments=(200, 100), feature=90.0):
    """Hills or a mountain range (a ready heightfield): fractal noise, flat along its front (-y), left and right edges
    and rising over `rise` metres inside them, so it sits behind a subject without a cut edge (turn the object for
    another side). feature: width of the bumps in metres (90 hills, 600 for a range kilometres away)."""
    from mathutils import noise
    sx, sy = size
    def fn(x, y):
        t = min(max(min(y + sy / 2, x + sx / 2, sx / 2 - x) / rise, 0.0), 1.0)
        n = noise.fractal(Vector((center[0] + x, center[1] + y, seed * 37.0)) / feature, 1.0, 2.0, 5)
        return height * t * t * (3 - 2 * t) * min(max(0.55 + 0.6 * n, 0.0), 1.4)
    ob = heightfield(name, fn, (-sx / 2, sx / 2), (-sy / 2, sy / 2), step=min(sx / segments[0], sy / segments[1]), mat=mat)
    ob.location = center
    return ob


def ocean(size=400.0, z=0.0, frames=160, waves=1.0, mat=None, resolution=12, step=2.0):
    """An animated sea: a grid `size` metres wide (vertices every `step` m) facing up, moved by the Ocean modifier in
    displace mode; waves = wave scale; its time runs at constant speed over the frames. Give it clear glass
    (preset('glass') with IOR 1.33) and colour the sea bed with seabed(): turquoise over the shallows, blue offshore.
    It casts no shadow (Cycles stops shadow rays at refracting surfaces: the bed would get no light). To reach the
    horizon, add a big flat plane a little lower with a dark glossy water."""
    n, h = int(round(size / step)) + 1, size / 2
    me = bpy.data.meshes.new('ocean')
    me.from_pydata([(-h + i * step, -h + j * step, 0.0) for j in range(n) for i in range(n)], [],
                   [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(n - 1) for i in range(n - 1)])
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new('ocean', me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location, ob.visible_shadow = (0, 0, z), False
    m = ob.modifiers.new('ocean', 'OCEAN')
    m.geometry_mode, m.spatial_size, m.resolution = 'DISPLACE', int(size), resolution
    m.wave_scale, m.choppiness, m.wind_velocity = waves, 1.2, 12.0
    key(m, 'time', [(1, 0.0), (frames + 1, frames / 24 * 1.5)], interp='LINEAR')
    if mat:
        me.materials.append(mat)
    return ob


def wall(pts, base, top, thick=0.5, mat=None, cap=None):
    """A free-standing or retaining wall along a line [(x, y), ...], straight or curved: base and top heights in metres,
    cap: the material of a coping 7 cm thick that overhangs by 4 cm. Returns the objects."""
    n = len(pts)
    sides = []
    for i, (x, y) in enumerate(pts):
        (xa, ya), (xb, yb) = pts[max(i - 1, 0)], pts[min(i + 1, n - 1)]
        ln = math.hypot(xb - xa, yb - ya) or 1.0
        sides.append((-(yb - ya) / ln, (xb - xa) / ln))
    def strip(name, half, z0, z1, m):
        v = [(x + s * half * nx, y + s * half * ny, z) for (x, y), (nx, ny) in zip(pts, sides) for s, z in ((-1, z0), (1, z0), (1, z1), (-1, z1))]
        f = [(4 * i + a, 4 * i + (a + 1) % 4, 4 * i + 4 + (a + 1) % 4, 4 * i + 4 + a) for i in range(n - 1) for a in range(4)]
        me = bpy.data.meshes.new(name)
        me.from_pydata(v, [], f + [(3, 2, 1, 0), tuple(4 * n - 4 + a for a in range(4))])
        me.materials.append(m)
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob
    out = [strip('wall', thick / 2, base, top, mat)]
    if cap:
        out.append(strip('coping', thick / 2 + 0.04, top, top + 0.07, cap))
    return out


def instance(root, location, turn=0.0, scale=1.0):
    """A linked copy of root and its children (the meshes are shared: memory and render cost of one): scatter trees,
    chairs, lamps, columns from one model() import."""
    def dup(o, parent):
        c = o.copy()
        bpy.context.scene.collection.objects.link(c)
        c.parent = parent
        for ch in o.children:
            dup(ch, c)
        return c
    r = dup(root, None)
    r.location, r.scale = location, (scale, scale, scale)
    r.rotation_euler.z = math.radians(turn)
    return r


_LEAVES = {}   # (name, colour) -> material, shared by every plant of that kind


def _leaf_material(name, rgb, dark=1.0):
    if (name, rgb, dark) in _LEAVES:
        return _LEAVES[(name, rgb, dark)]
    m, n, l, p = _material(name)
    co, nz = n.new('ShaderNodeTexCoord'), n.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 1.2                                                  # light patches
    l.new(co.outputs['Object'], nz.inputs['Vector'])
    mix, hs, span = n.new('ShaderNodeMix'), n.new('ShaderNodeHueSaturation'), n.new('ShaderNodeMapRange')
    mix.data_type = 'RGBA'
    mix.inputs[6].default_value = (*(c * 0.55 * dark for c in rgb), 1)
    mix.inputs[7].default_value = (*(c * 1.45 * dark for c in rgb), 1)
    l.new(nz.outputs['Fac'], mix.inputs['Factor'])
    span.inputs['To Min'].default_value, span.inputs['To Max'].default_value = 0.75, 1.25    # each copy its own green
    l.new(n.new('ShaderNodeObjectInfo').outputs['Random'], span.inputs['Value'])
    l.new(mix.outputs[2], hs.inputs['Color']); l.new(span.outputs[0], hs.inputs['Value']); l.new(hs.outputs['Color'], p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 0.6 if dark == 1.0 else 0.95
    if dark == 1.0:                                   # leaves let light through: lit from behind they glow, not blacken
        thin, both = n.new('ShaderNodeBsdfTranslucent'), n.new('ShaderNodeMixShader')
        both.inputs['Fac'].default_value = 0.3
        l.new(hs.outputs['Color'], thin.inputs['Color']); l.new(p.outputs[0], both.inputs[1]); l.new(thin.outputs[0], both.inputs[2])
        l.new(both.outputs[0], next(x for x in n if x.type == 'OUTPUT_MATERIAL').inputs['Surface'])
    _LEAVES[(name, rgb, dark)] = m
    return m


def plant(kind='cypress', height=10.0, width=None, seed=0, leaf=None, bloom=None):
    """A plant built from pointed leaf tufts, nothing to download (10 to 60 k triangles): 'cypress' (the Mediterranean
    column: sprays rising like flames round a tall spindle), 'bush' (box, laurel, a hedge when copies stand in a row:
    sprays facing out), 'spike' (lavender, rosemary, grasses: upright stems in a fan; bloom = (r, g, b) of their upper
    third), 'agave' (a rosette of broad blades). width: default height / 6.5, x 1.3, x 1.2, x 1.5. leaf: (r, g, b) of the foliage. A dark core stops light leaking
    through; colour varies inside a plant and per copy. Returns one mesh, foot at the origin, parked out of shot
    (z = -500): copies with instance() share it, so hundreds cost one. Near the camera prefer a scanned model().
    Round clumps instead of tufts read as stacked balls (blind jury, 09/12/2026)."""
    rnd = random.Random(seed)
    w = width or height * {'cypress': 1 / 6.5, 'bush': 1.3, 'spike': 1.2, 'agave': 1.5}[kind]
    verts, faces, slots = [], [], []

    def tuft(foot, way, length, thick, slot):
        """A long four-sided diamond: foot, belly at 40 %, tip."""
        way = way.normalized()
        side = way.cross(Vector((0.3, 0.9, 0.2))).normalized() * thick
        other, belly, k = way.cross(side), foot + way * length * 0.4, len(verts)
        verts.extend([foot, belly + side, belly + other, belly - side, belly - other, foot + way * length])
        for a in range(4):
            b = (a + 1) % 4
            faces.extend([(k, k + 1 + b, k + 1 + a), (k + 5, k + 1 + a, k + 1 + b)])
            slots.extend([slot, slot])

    jitter = lambda s: Vector((rnd.gauss(0, s), rnd.gauss(0, s), rnd.gauss(0, s)))
    if kind == 'agave':
        for i in range(34):
            a, up = i * 2.4 + rnd.gauss(0, 0.1), (i / 33) ** 0.8          # golden angle; outer blades lie, inner ones stand
            out = Vector((math.cos(a), math.sin(a), 0))
            tuft(out * 0.03 * w + Vector((0, 0, 0.03 * height)), out * (1.05 - 0.85 * up) + Vector((0, 0, 0.25 + 1.1 * up)),
                 height * rnd.uniform(0.85, 1.05) * (0.8 + 0.25 * up), height * 0.075, 0)
    elif kind == 'spike':
        for _ in range(170):
            a, d = rnd.uniform(0, 2 * math.pi), math.sqrt(rnd.random())
            out = Vector((math.cos(a), math.sin(a), 0))
            way = (Vector((0, 0, 1)) + out * 0.55 * d + jitter(0.06)).normalized()
            foot, ln = out * d * w * 0.22, height * rnd.uniform(0.75, 1.05)
            tuft(foot, way, ln * 0.72, height * 0.016, 0)
            tuft(foot + way * ln * 0.62, way, ln * 0.4, height * 0.03, 2)
    else:
        cyp = kind == 'cypress'
        foot = 0.04 * height if cyp else 0.0
        tall = height - foot
        wob = [rnd.uniform(0, 2 * math.pi) for _ in range(3)]

        def radius(t, a):                             # t: 0 = foot of the foliage, 1 = top; a: the lumps of a real crown
            lumps = 1 + 0.10 * math.sin(3 * a + 7 * t + wob[0]) + 0.07 * math.sin(5 * a - 13 * t + wob[1])
            if cyp:
                return w / 2 * lumps * math.sin(math.pi * min(max(t, 0.01), 0.995) ** 0.6) ** 0.65 * (1 - 0.35 * t)
            return w / 2 * lumps * math.sin(math.pi * (0.22 + 0.76 * t)) ** 0.6

        ring, rows = 12, 18                           # the core: a solid of revolution at 78 % of the radius
        for r_ in range(rows + 1):
            for c_ in range(ring):
                a = 2 * math.pi * c_ / ring
                r = 0.78 * radius(r_ / rows, a) if r_ < rows else 0.0
                verts.append(Vector((r * math.cos(a), r * math.sin(a), foot + tall * 0.96 * r_ / rows)))
        for r_ in range(rows):
            for c_ in range(ring):
                b = (c_ + 1) % ring
                faces.append((r_ * ring + c_, r_ * ring + b, (r_ + 1) * ring + b, (r_ + 1) * ring + c_))
                slots.append(1)
        n, made = 5200 if cyp else 1100, 0
        ln = 0.045 * height if cyp else 0.2 * height
        while made < n:
            t, a = rnd.random(), rnd.uniform(0, 2 * math.pi)
            r = radius(t, a)
            if rnd.random() > r / (w / 2) + 0.04:     # fewer where the outline is thin (top, foot)
                continue
            out = Vector((math.cos(a), math.sin(a), 0))
            way = Vector((0, 0, 1)) + out * 0.32 + jitter(0.13) if cyp else out + Vector((0, 0, 1.6 * t)) + jitter(0.35)
            tuft(out * r * rnd.uniform(0.7, 0.96) + Vector((0, 0, foot + t * tall * 0.95)), way, ln * rnd.uniform(0.6, 1.25),
                 ln * rnd.uniform(0.09, 0.16), 0)
            made += 1
        if cyp:
            tuft(Vector((0, 0, -0.12 * height)), Vector((0, 0, 1)), 0.45 * height, 0.12 * w, 3)      # the trunk, rooted
    me = bpy.data.meshes.new(kind)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.polygons.foreach_set('material_index', slots)
    rgb = tuple(leaf or {'cypress': (0.035, 0.07, 0.028), 'bush': (0.05, 0.09, 0.032), 'spike': (0.13, 0.16, 0.10),
                         'agave': (0.16, 0.22, 0.19)}[kind])
    for m in (_leaf_material(f'{kind}_leaves', rgb), _leaf_material(f'{kind}_core', rgb, dark=0.3),
              _leaf_material(f'{kind}_bloom', tuple(bloom or rgb)), color('bark', (0.07, 0.05, 0.035, 1), rough=0.9)):
        me.materials.append(m)
    ob = bpy.data.objects.new(kind, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = (0, 0, -500)
    _REPORT['notes'][f'plant_{kind}_{seed}'] = {'triangles': sum(len(p.vertices) - 2 for p in me.polygons), 'size_m': [round(w, 1), round(height, 1)]}
    return ob


def bounds(objs):
    """(centre, size) of the world bounding box of objs and their children (meshes, curves, text)."""
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for x in objs for o in [x, *x.children_recursive]
           if o.type in ('MESH', 'CURVE', 'FONT') for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    return (lo + hi) / 2, hi - lo


def ground(obj, z=0.0):
    """Moves obj (children included) up or down so that its lowest point touches z."""
    bpy.context.view_layer.update()
    low = min((o.matrix_world @ Vector(c)).z for o in [obj, *obj.children_recursive] if o.type in ('MESH', 'CURVE', 'FONT')
              for c in o.bound_box)
    obj.location.z += z - low
    return obj


def text3d(body, size=1.0, depth=0.08, bevel=0.01, mat=None, location=(0, 0, 0), font=None):
    """Extruded 3D text (figures, a short word), centred on its location."""
    cu = bpy.data.curves.new('text', 'FONT')
    cu.body, cu.size, cu.extrude, cu.bevel_depth = body, size, depth, bevel
    cu.align_x, cu.align_y = 'CENTER', 'CENTER'
    if font:
        cu.font = bpy.data.fonts.load(font, check_existing=True)
    ob = bpy.data.objects.new('text', cu)
    ob.location = location
    bpy.context.scene.collection.objects.link(ob)
    if mat:
        cu.materials.append(mat)
    return ob


# ---------------------------------------------------------------- materials
def _material(name):
    m = bpy.data.materials.new(name)   # 5.x: comes with Principled BSDF + output (use_nodes is deprecated)
    nt = m.node_tree
    return m, nt.nodes, nt.links, next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')


def color(name, rgba, rough=0.5, metallic=0.0):
    m, _, _, p = _material(name)
    p.inputs['Base Color'].default_value = rgba
    p.inputs['Roughness'].default_value, p.inputs['Metallic'].default_value = rough, metallic
    return m


_PRESETS = {   # base colour, roughness, metallic, extra Principled inputs
    'chrome': ((0.55, 0.556, 0.554, 1), 0.04, 1, {}),      # measured F0: 0.92 shone like silver
    'steel': ((0.62, 0.62, 0.64, 1), 0.25, 1, {'Anisotropic': 0.6}),
    'gold': ((1.0, 0.766, 0.336, 1), 0.14, 1, {}),       # linear F0, measured charts
    'brass': ((0.91, 0.778, 0.423, 1), 0.25, 1, {}),
    'copper': ((0.955, 0.638, 0.538, 1), 0.25, 1, {}),
    'silver': ((0.972, 0.96, 0.915, 1), 0.15, 1, {}),
    'aluminium': ((0.913, 0.922, 0.924, 1), 0.3, 1, {}),
    'black_metal': ((0.03, 0.03, 0.03, 1), 0.35, 1, {}),
    'glass': ((1, 1, 1, 1), 0.0, 0, {'Transmission Weight': 1.0, 'IOR': 1.5}),
    'window': ((1, 1, 1, 1), 0.0, 0, {'Transmission Weight': 1.0, 'IOR': 1.5, 'Thin Wall': True}),   # panes: cleaner, faster
    'frosted_glass': ((1, 1, 1, 1), 0.35, 0, {'Transmission Weight': 1.0, 'IOR': 1.5}),
    'gloss_plastic': ((0.8, 0.8, 0.8, 1), 0.15, 0, {}),
    'matte_plastic': ((0.8, 0.8, 0.8, 1), 0.6, 0, {}),
    'rubber': ((0.04, 0.04, 0.04, 1), 0.85, 0, {}),
    'ceramic': ((0.95, 0.94, 0.92, 1), 0.08, 0, {'Coat Weight': 0.5}),
    'clay': ((0.82, 0.81, 0.79, 1), 0.9, 0, {}),
    'lacquer': ((0.8, 0.1, 0.1, 1), 0.3, 0, {'Coat Weight': 1.0, 'Coat Roughness': 0.03}),
}


def preset(kind, rgba=None, name=None, emission=0.0):
    """A ready material: chrome, steel, gold, brass, copper, silver, aluminium, black_metal, glass, window (thin-wall
    panes), frosted_glass, gloss_plastic, matte_plastic, rubber, ceramic, clay, lacquer; rgba overrides the colour;
    emission > 0 makes it glow in that colour. Metal colours are measured F0 values."""
    base, rough, metal, extra = _PRESETS[kind]
    m = color(name or kind, rgba or base, rough=rough, metallic=metal)
    p = next(x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
    for k, v in extra.items():
        if k in p.inputs:
            p.inputs[k].default_value = v
    if emission:
        p.inputs['Emission Color'].default_value, p.inputs['Emission Strength'].default_value = rgba or base, emission
    return m


def wear(materials, breakup=0.25, grime=0.0, grime_color=(0.05, 0.04, 0.03), distance=0.3, scale=6.0, patches=0.0):
    """What makes surfaces stop looking CG: roughness broken up by noise (+-breakup, never a flat value) and optional
    grime darkening crevices (ambient occlusion within `distance` metres); patches: colour varied +-patches over tens of
    metres (lawns, hills, big walls: no visible repeat of the texture). Works on pbr(), preset() and model materials."""
    for m in materials:
        n, l = m.node_tree.nodes, m.node_tree.links
        p = next((x for x in n if x.type == 'BSDF_PRINCIPLED'), None)
        if not p:
            continue
        co, noise, rmul = n.new('ShaderNodeTexCoord'), n.new('ShaderNodeTexNoise'), n.new('ShaderNodeMath')
        noise.inputs['Scale'].default_value, noise.inputs['Detail'].default_value = scale, 6.0
        l.new(co.outputs['Object'], noise.inputs['Vector'])
        span = n.new('ShaderNodeMapRange')
        span.inputs['To Min'].default_value, span.inputs['To Max'].default_value = 1 - breakup, 1 + breakup
        l.new(noise.outputs['Fac'], span.inputs['Value'])
        rmul.operation, rmul.use_clamp = 'MULTIPLY', True
        rin = p.inputs['Roughness']
        if rin.links:
            l.new(rin.links[0].from_socket, rmul.inputs[0])
        else:
            rmul.inputs[0].default_value = rin.default_value
        l.new(span.outputs[0], rmul.inputs[1]); l.new(rmul.outputs[0], rin)
        if patches:
            big, vary = n.new('ShaderNodeTexNoise'), n.new('ShaderNodeMapRange')
            big.inputs['Scale'].default_value, big.inputs['Detail'].default_value = 0.03, 3.0
            co2 = n.new('ShaderNodeTexCoord'); l.new(co2.outputs['Object'], big.inputs['Vector'])
            vary.inputs['To Min'].default_value, vary.inputs['To Max'].default_value = 1 - patches, 1 + patches
            l.new(big.outputs['Fac'], vary.inputs['Value'])
            hsv = n.new('ShaderNodeHueSaturation')
            bc = p.inputs['Base Color']
            if bc.links:
                l.new(bc.links[0].from_socket, hsv.inputs['Color'])
            else:
                hsv.inputs['Color'].default_value = bc.default_value
            l.new(vary.outputs[0], hsv.inputs['Value']); l.new(hsv.outputs['Color'], bc)
        if grime:
            ao, inv, dirt = n.new('ShaderNodeAmbientOcclusion'), n.new('ShaderNodeMath'), n.new('ShaderNodeMix')
            ao.inputs['Distance'].default_value, ao.samples = distance, 8
            inv.operation, inv.inputs[0].default_value = 'SUBTRACT', 1.0
            l.new(ao.outputs['AO'], inv.inputs[1])
            k = n.new('ShaderNodeMath'); k.operation, k.inputs[1].default_value = 'MULTIPLY', grime
            l.new(inv.outputs[0], k.inputs[0])
            dirt.data_type, dirt.inputs[7].default_value = 'RGBA', (*grime_color[:3], 1)
            bc = p.inputs['Base Color']
            if bc.links:
                l.new(bc.links[0].from_socket, dirt.inputs[6])
            else:
                dirt.inputs[6].default_value = bc.default_value
            l.new(k.outputs[0], dirt.inputs['Factor']); l.new(dirt.outputs[2], bc)


def tint(objs, hue=0.0, saturation=1.0, value=1.0, vary=0.0, skip=()):
    """Recolours models and all their copies in place: hue shift (-0.5..0.5), saturation and value factors on every base
    colour, and `vary` (0.1-0.3): each copy a little lighter or darker (Object Info), so no two rocks or trees match.
    Pale limestone boulders from brown or mossy rocks, silver-green olive leaves from bright green ones. skip: words
    in the material names to leave alone ('branches'). Returns the materials changed."""
    mats = []
    for o in objs:
        for x in [o, *o.children_recursive]:
            for sl in x.material_slots if x.type == 'MESH' else ():
                if sl.material and sl.material not in mats and not any(w in sl.material.name for w in skip):
                    mats.append(sl.material)
    for m in mats:
        n, l = m.node_tree.nodes, m.node_tree.links
        p = next((x for x in n if x.type == 'BSDF_PRINCIPLED'), None)
        if not p:
            continue
        bc, hs = p.inputs['Base Color'], n.new('ShaderNodeHueSaturation')
        hs.inputs['Hue'].default_value, hs.inputs['Saturation'].default_value, hs.inputs['Value'].default_value = 0.5 + hue, saturation, value
        if bc.links:
            l.new(bc.links[0].from_socket, hs.inputs['Color'])
        else:
            hs.inputs['Color'].default_value = bc.default_value
        if vary:
            span = n.new('ShaderNodeMapRange')
            span.inputs['To Min'].default_value, span.inputs['To Max'].default_value = value * (1 - vary), value * (1 + vary)
            l.new(n.new('ShaderNodeObjectInfo').outputs['Random'], span.inputs['Value']); l.new(span.outputs[0], hs.inputs['Value'])
        l.new(hs.outputs['Color'], bc)
    return mats


def seabed(mat, deep=(0.02, 0.32, 0.36), depth=5.0, name='seabed'):
    """A copy of a ground material (sand) that turns `deep` with depth below sea level: light at the shore, turquoise,
    then deep blue-green at `depth` metres. Under clear glass water this reads as a real sea, clear and lit (the bed
    gives the colour, the surface the reflections), which a water volume over a whole sea did not (09/12/2026)."""
    m = mat.copy()
    m.name = name
    n, l = m.node_tree.nodes, m.node_tree.links
    p = next(x for x in n if x.type == 'BSDF_PRINCIPLED')
    sep, span, mix = n.new('ShaderNodeSeparateXYZ'), n.new('ShaderNodeMapRange'), n.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    span.inputs['From Min'].default_value, span.inputs['From Max'].default_value = 0.2, -depth
    l.new(n.new('ShaderNodeNewGeometry').outputs['Position'], sep.inputs[0]); l.new(sep.outputs['Z'], span.inputs['Value'])
    bc = p.inputs['Base Color']
    if bc.links:
        l.new(bc.links[0].from_socket, mix.inputs[6])
    else:
        mix.inputs[6].default_value = bc.default_value
    mix.inputs[7].default_value = (*deep[:3], 1)
    l.new(span.outputs[0], mix.inputs['Factor']); l.new(mix.outputs[2], bc)
    return m


def wet(mats, level=0.3, soft=0.2):
    """The dark shiny band the sea leaves on rocks and walls: below `level` metres (world height) a material turns
    darker and glossy, over `soft` metres. Works on any Principled material, scans included."""
    for m in mats:
        n, l = m.node_tree.nodes, m.node_tree.links
        p = next(x for x in n if x.type == 'BSDF_PRINCIPLED')
        sep, span = n.new('ShaderNodeSeparateXYZ'), n.new('ShaderNodeMapRange')
        span.inputs['From Min'].default_value, span.inputs['From Max'].default_value = level + soft, level
        l.new(n.new('ShaderNodeNewGeometry').outputs['Position'], sep.inputs[0]); l.new(sep.outputs['Z'], span.inputs['Value'])
        for name, kind, value in (('Base Color', 'RGBA', None), ('Roughness', 'FLOAT', 0.18)):
            sock, mix = p.inputs[name], n.new('ShaderNodeMix')
            mix.data_type = kind
            a, b, o = (6, 7, 2) if kind == 'RGBA' else (2, 3, 0)
            if sock.links:
                l.new(sock.links[0].from_socket, mix.inputs[a])
            else:
                mix.inputs[a].default_value = sock.default_value
            if value is None:                                    # water in the pores: the same colour, darker
                dark = n.new('ShaderNodeHueSaturation')
                dark.inputs['Value'].default_value = 0.42
                if sock.links:
                    l.new(sock.links[0].from_socket, dark.inputs['Color'])
                else:
                    dark.inputs['Color'].default_value = sock.default_value
                l.new(dark.outputs['Color'], mix.inputs[b])
            else:
                mix.inputs[b].default_value = value
            l.new(span.outputs[0], mix.inputs['Factor']); l.new(mix.outputs[o], sock)


def ripples(mats, frames, waves=((3.0, 0.07), (0.35, 0.012)), speed=0.5):
    """Wind on water: moving bumps at several scales, (length, height) in metres, added to a water material. A mirror
    with geometry waves alone reads as a matte sheet; ripples break lamps and the sun into long glints (jury, 09/12)."""
    for m in mats:
        n, l = m.node_tree.nodes, m.node_tree.links
        geo, last = n.new('ShaderNodeNewGeometry'), None
        for length, height in waves:
            nz, bump = n.new('ShaderNodeTexNoise'), n.new('ShaderNodeBump')
            nz.noise_dimensions = '4D'
            nz.inputs['Scale'].default_value, nz.inputs['Detail'].default_value = 1 / length, 2.0
            bump.inputs['Distance'].default_value = height
            key(nz.inputs['W'], 'default_value', [(1, 0.0), (frames + 1, frames / 24 * speed)], interp='LINEAR')
            l.new(geo.outputs['Position'], nz.inputs['Vector']); l.new(nz.outputs['Fac'], bump.inputs['Height'])
            if last:
                l.new(last, bump.inputs['Normal'])
            last = bump.outputs['Normal']
        l.new(last, next(x for x in n if x.type == 'BSDF_PRINCIPLED').inputs['Normal'])


def water(color=(0.35, 0.85, 0.85), density=0.15, name='water', rough=0.02):
    """Clear water for a closed volume (a pool, a basin, a fountain: boxes): a glass surface (IOR 1.33) and absorption inside, as
    real water: shallow over a light floor reads turquoise, deep turns dark blue, with no colour painted on. color: the
    colour that passes; density: absorption per metre (0.15-0.3 a pool). Give the water object visible_shadow = False:
    Cycles stops shadow rays at refracting surfaces, so the floor under the water gets no direct light and reads black
    (villa, 09/12). For a sea, use ocean() + seabed() instead."""
    m, n, l, p = _material(name)
    p.inputs['Base Color'].default_value, p.inputs['Roughness'].default_value = (1, 1, 1, 1), rough
    p.inputs['Transmission Weight'].default_value, p.inputs['IOR'].default_value = 1.0, 1.33
    vol = n.new('ShaderNodeVolumeAbsorption')
    vol.inputs['Color'].default_value, vol.inputs['Density'].default_value = (*color[:3], 1), density
    l.new(vol.outputs[0], next(x for x in n if x.type == 'OUTPUT_MATERIAL').inputs['Volume'])
    return m


def reveal(materials, front, axis=(1, 0, 0), soft=0.5, clay=(0.85, 0.84, 0.82, 1)):
    """Look transform: each material shows a plain clay model where the world position along `axis` is beyond the
    animated `front`, its own look behind it: key the returned socket ([(frame, position)]) to sweep model -> real
    (or the reverse). soft = width of the blend in metres. Works with any material made of nodes."""
    grp = bpy.data.node_groups.new('b3d_reveal', 'ShaderNodeTree')
    grp.interface.new_socket(name='Fac', in_out='OUTPUT', socket_type='NodeSocketFloat')
    n, l = grp.nodes, grp.links
    geo, dot, val, sub, div, out = (n.new('ShaderNodeNewGeometry'), n.new('ShaderNodeVectorMath'), n.new('ShaderNodeValue'),
                                    n.new('ShaderNodeMath'), n.new('ShaderNodeMath'), n.new('NodeGroupOutput'))
    dot.operation, dot.inputs[1].default_value = 'DOT_PRODUCT', axis
    sub.operation, div.operation, div.use_clamp, div.inputs[1].default_value = 'SUBTRACT', 'DIVIDE', True, soft
    val.name, val.outputs[0].default_value = 'front', front
    l.new(geo.outputs['Position'], dot.inputs[0])
    l.new(val.outputs[0], sub.inputs[0]); l.new(dot.outputs['Value'], sub.inputs[1])
    l.new(sub.outputs[0], div.inputs[0]); l.new(div.outputs[0], out.inputs['Fac'])
    for m in materials:
        mn, ml = m.node_tree.nodes, m.node_tree.links
        o = next(x for x in mn if x.type == 'OUTPUT_MATERIAL')
        own = o.inputs['Surface'].links[0].from_socket
        c = mn.new('ShaderNodeBsdfPrincipled')
        c.inputs['Base Color'].default_value, c.inputs['Roughness'].default_value = clay, 0.9
        g, mix = mn.new('ShaderNodeGroup'), mn.new('ShaderNodeMixShader')
        g.node_tree = grp
        ml.new(g.outputs['Fac'], mix.inputs['Fac'])
        ml.new(c.outputs[0], mix.inputs[1]); ml.new(own, mix.inputs[2]); ml.new(mix.outputs[0], o.inputs['Surface'])
    return val.outputs[0]


def pbr(ident, scale=1.0, box_projection=True, per_object=False, rough=(0.2, 0.6), normal=1.0, res='2k', tint=None):
    """A Poly Haven texture as a full material. per_object: each object shows another part of the sheet with a
    slightly different value (planks, tiles). Returns (material, mix_socket) where mix_socket can blend to a paint."""
    maps = asset('texture', ident, res)
    m, n, l, p = _material(ident)
    co, mp = n.new('ShaderNodeTexCoord'), n.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (scale, scale, scale)
    l.new(co.outputs['Object'], mp.inputs['Vector'])
    if per_object:
        info, off = n.new('ShaderNodeObjectInfo'), n.new('ShaderNodeCombineXYZ')
        for i, f in ((0, 7.31), (1, 3.17)):
            mul = n.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = f
            l.new(info.outputs['Random'], mul.inputs[0]); l.new(mul.outputs[0], off.inputs[i])
        l.new(off.outputs[0], mp.inputs['Location'])
        mp.inputs['Rotation'].default_value = (0, 0, math.radians(90))
    def tex(path, data=False):
        t = n.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(path, check_existing=True)
        if data:
            t.image.colorspace_settings.interop_id = 'data'   # 5.3 id of Non-Color
        if box_projection and not per_object:
            t.projection, t.projection_blend = 'BOX', 0.25
        l.new(mp.outputs[0], t.inputs['Vector'])
        return t
    base = tex(maps['Diffuse']).outputs['Color']
    if per_object or tint:
        hs = n.new('ShaderNodeHueSaturation'); l.new(base, hs.inputs['Color']); base = hs.outputs['Color']
        if tint:
            hs.inputs['Saturation'].default_value, hs.inputs['Value'].default_value = tint
        if per_object:
            vr = n.new('ShaderNodeMapRange'); vr.inputs['To Min'].default_value, vr.inputs['To Max'].default_value = 0.72, 1.12
            l.new(n.new('ShaderNodeObjectInfo').outputs['Random'], vr.inputs['Value']); l.new(vr.outputs[0], hs.inputs['Value'])
    mix = n.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.inputs['Factor'].default_value = 0.0
    l.new(base, mix.inputs[6]); l.new(mix.outputs[2], p.inputs['Base Color'])
    if 'Rough' in maps:
        rr = n.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value, rr.inputs['To Max'].default_value = rough
        l.new(tex(maps['Rough'], True).outputs['Color'], rr.inputs['Value']); l.new(rr.outputs[0], p.inputs['Roughness'])
    if 'nor_gl' in maps:
        nm = n.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = normal
        l.new(tex(maps['nor_gl'], True).outputs['Color'], nm.inputs['Color']); l.new(nm.outputs['Normal'], p.inputs['Normal'])
    return m, mix.inputs['Factor'], mix.inputs[7]   # material, blend factor (0 = texture), colour it blends to


# ---------------------------------------------------------------- baking (for GLB models shown live in a page)
def to_mesh(obj):
    """Makes obj the only selected and active object and turns a text or curve into a mesh (same object, same name)."""
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(o == obj)
    vl.objects.active = obj
    if obj.type != 'MESH':
        bpy.ops.object.convert(target='MESH')
    return obj


def bake(obj, size=1024, kind='COMBINED', samples=128, margin=8):
    """Bakes what Cycles sees on obj into one image on a new UV map, then gives obj a single material showing it.
    kind 'COMBINED': light, shadows, bounces and materials; the material becomes shadeless (KHR_materials_unlit), so the
    page shows Blender's light without computing any (matte surfaces: rooms, floors, plinths; not mirrors or metal).
    kind 'DIFFUSE': colour only (procedural materials made exportable); the material stays a Principled BSDF."""
    sc, vl = bpy.context.scene, bpy.context.view_layer
    sc.render.engine, sc.cycles.samples = 'CYCLES', samples
    to_mesh(obj)
    if obj.data.users > 1:
        obj.data = obj.data.copy()          # shared meshes get their own UVs
    uv = obj.data.uv_layers.new(name='bake')
    obj.data.uv_layers.active, uv.active_render = uv, True
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(island_margin=0.02)
    bpy.ops.object.mode_set(mode='OBJECT')
    img = bpy.data.images.new(f'{obj.name}_bake', size, size)
    for m in obj.data.materials:
        t = m.node_tree.nodes.new('ShaderNodeTexImage')
        t.image = img
        m.node_tree.nodes.active = t
    if kind == 'DIFFUSE':
        bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'}, margin=margin, use_clear=True)
    else:
        bpy.ops.object.bake(type=kind, margin=margin, use_clear=True)
    img.pack()                              # travels inside the .glb
    m = bpy.data.materials.new(f'{obj.name}_baked')
    n, l = m.node_tree.nodes, m.node_tree.links
    tex = n.new('ShaderNodeTexImage')
    tex.image = img
    if kind == 'COMBINED':                  # glTF unlit pattern: camera ray mixes a transparent BSDF and an emission
        for x in [x for x in n if x.type == 'BSDF_PRINCIPLED']:
            n.remove(x)
        out = next(x for x in n if x.type == 'OUTPUT_MATERIAL')
        path, mix, tr, em = n.new('ShaderNodeLightPath'), n.new('ShaderNodeMixShader'), n.new('ShaderNodeBsdfTransparent'), n.new('ShaderNodeEmission')
        l.new(tex.outputs['Color'], em.inputs['Color'])
        l.new(path.outputs['Is Camera Ray'], mix.inputs['Fac'])
        l.new(tr.outputs[0], mix.inputs[1]); l.new(em.outputs[0], mix.inputs[2]); l.new(mix.outputs[0], out.inputs['Surface'])
    else:
        l.new(tex.outputs['Color'], next(x for x in n if x.type == 'BSDF_PRINCIPLED').inputs['Base Color'])
    obj.data.materials.clear()
    obj.data.materials.append(m)
    return img


# ---------------------------------------------------------------- light and camera
def hdri(ident, strength=1.0, turn=0.0, res='2k', background=None, sun_toward=None, seen=None):
    """Real sky and surroundings (Poly Haven HDRI); returns (background strength socket, tint socket) to animate.
    background=(r, g, b): the camera sees that flat colour (a black void for products) while reflections and light
    still come from the HDRI. sun_toward=(x, y): finds the sun (brightest point of the upper half) and turns the HDRI
    so it sits in that direction (e.g. in frame, behind the subject); the report gives its elevation and the turn.
    seen: how bright the sky looks, to the camera and in reflections (water, glass), as a share of `strength` (0.3: a
    dusk sky lights the land enough without burning where it shows; reflections at full strength turned the sea into a
    grey mirror, 09/12)."""
    w = bpy.context.scene.world
    n, l = w.node_tree.nodes, w.node_tree.links
    bg = next(x for x in n if x.type == 'BACKGROUND')
    env = n.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load(asset('hdri', ident, res))
    if sun_toward:
        import numpy as np
        img = env.image
        wd, ht = img.size
        px = np.empty(wd * ht * 4, dtype=np.float32); img.pixels.foreach_get(px)
        lum = (px.reshape(ht, wd, 4)[:, :, :3] @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))[ht // 2:]
        y, x = np.unravel_index(int(lum.argmax()), lum.shape)
        u, t = (x + 0.5) / wd, (y + ht // 2 + 0.5) / ht            # rows start at the bottom
        azimuth = math.pi - 2 * math.pi * u                          # Cycles' equirectangular mapping
        turn = math.degrees(azimuth - math.atan2(sun_toward[1], sun_toward[0]))
        _REPORT['notes']['hdri_sun'] = {'elevation_deg': round((t - 0.5) * 180, 1), 'turn_deg': round(turn % 360, 1)}
    co, mp = n.new('ShaderNodeTexCoord'), n.new('ShaderNodeMapping')
    mp.inputs['Rotation'].default_value = (0, 0, math.radians(turn))
    l.new(co.outputs['Generated'], mp.inputs['Vector']); l.new(mp.outputs[0], env.inputs['Vector'])
    tint = n.new('ShaderNodeMix'); tint.data_type = 'RGBA'; tint.blend_type = 'MULTIPLY'; tint.inputs['Factor'].default_value = 1.0
    tint.inputs[7].default_value = (1, 1, 1, 1)
    l.new(env.outputs['Color'], tint.inputs[6]); l.new(tint.outputs[2], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = strength
    out = bg.inputs['Strength']
    if seen is not None:                                    # strength x (seen for camera and glossy rays, 1 for light)
        span, mul, ray, either = n.new('ShaderNodeMapRange'), n.new('ShaderNodeMath'), n.new('ShaderNodeLightPath'), n.new('ShaderNodeMath')
        span.inputs['To Min'].default_value, span.inputs['To Max'].default_value = 1.0, seen
        mul.operation, mul.inputs[0].default_value, either.operation = 'MULTIPLY', strength, 'MAXIMUM'
        l.new(ray.outputs['Is Camera Ray'], either.inputs[0]); l.new(ray.outputs['Is Glossy Ray'], either.inputs[1])
        l.new(either.outputs[0], span.inputs['Value'])
        l.new(span.outputs[0], mul.inputs[1]); l.new(mul.outputs[0], bg.inputs['Strength'])
        out = mul.inputs[0]
    if background is not None:
        void(background)
    return out, tint.inputs[7]


def sun(toward=(0.0, 1.0), elevation=3.0, size=0.6, strength=40.0, color=(1.0, 0.6, 0.3), lamp=3.0, distance=9000.0):
    """A setting sun the camera sees: a glowing disc `size` degrees wide (the real sun: 0.53) on the horizon toward
    (x, y), `elevation` degrees up, that blooms with s.glow() and draws its glitter path on water, plus a SUN lamp from
    the same direction (lamp = its strength) for warm rim light and long shadows. Keep it over open sea or low land:
    mountains in front hide it. Returns (disc, lamp): key the disc's hide_render and lamp.data.energy."""
    d = Vector((toward[0], toward[1], 0.0)).normalized()
    e = math.radians(elevation)
    v = Vector((d.x * math.cos(e), d.y * math.cos(e), math.sin(e)))
    m = bpy.data.materials.new('sun')
    em = m.node_tree.nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value, em.inputs['Strength'].default_value = (*color[:3], 1), strength
    m.node_tree.links.new(em.outputs[0], next(x for x in m.node_tree.nodes if x.type == 'OUTPUT_MATERIAL').inputs['Surface'])
    r = distance * math.tan(math.radians(size / 2))
    ob = disc('sun', tuple(v * distance), r, r * 0.01, m, segments=64)
    ob.rotation_euler = (-v).to_track_quat('Z', 'Y').to_euler()     # its flat face towards the scene
    ob.visible_shadow = False
    lp = light('SUN', energy=lamp, color=color)
    lp.rotation_euler = (-v).to_track_quat('-Z', 'Y').to_euler()     # a sun lamp shines along its -Z
    lp.data.angle, lp.visible_glossy = math.radians(size), False     # the disc makes the reflection: both drew a white bar on the sea
    return ob, lp


_PLAN_INK = r'''
import json, sys
from PIL import Image, ImageChops, ImageDraw, ImageFont
spec = json.load(open(sys.argv[1], encoding='utf-8'))
W, H = spec['size']
S = 2                                                   # drawn at twice the size, then reduced: smooth lines
layers = {k: Image.new('L', (W * S, H * S), 0) for k in 'LFT'}   # lines, ink fills, paper tone
draw = {k: ImageDraw.Draw(v) for k, v in layers.items()}
fonts = {}
for op in spec['ops']:
    kind, d = op[0], draw[op[1]]
    if kind == 'line':
        d.line([(x * S, y * S) for x, y in op[2]], fill=op[4], width=max(1, round(op[3] * S)), joint='curve')
    elif kind == 'poly':
        d.polygon([(x * S, y * S) for x, y in op[2]], fill=op[3])
    else:
        size = round(op[4] * S)
        if size not in fonts:
            fonts[size] = ImageFont.truetype(spec['font'], size) if spec.get('font') else ImageFont.load_default(size)
        d.text((op[2][0] * S, op[2][1] * S), op[3], fill=op[5], font=fonts[size], anchor='mm')
small = {k: v.resize((W, H), Image.LANCZOS) for k, v in layers.items()}
ink = ImageChops.lighter(small['L'], small['F'])
Image.merge('RGB', (ink, small['T'], Image.new('L', (W, H), 0))).save(spec['out'])
'''


class Plan:
    """An architect's site plan in white ink on night blue, drawn in the scene's own metres, laid on the ground as a
    glowing sheet that the white model rises from and that fades into the real place (GoMore's opening film).
    Draw: line (dashes too), shape (outline, ink fill, paper tone), circle, canopy (a tree from above), stone (a boulder),
    hatch, waves (water), grid, label; then sheet() inks it with Pillow (on the render machines) and lays it down.
    Paper tone: 0 = night blue (sea, outside the site), about 0.35 = land, 1 = the light blue of a pool.
    x, y: the drawn area in metres; px: pixels a metre (36 = sharp from a drone view at 1920 px)."""

    def __init__(self, x=(-50.0, 50.0), y=(-50.0, 50.0), px=36, seed=0):
        self.x, self.y, self.k, self.ops = x, y, px, []
        self.rnd = random.Random(seed)

    def _px(self, pts):
        return [[round((a - self.x[0]) * self.k, 2), round((self.y[1] - b) * self.k, 2)] for a, b in pts]

    def line(self, pts, width=0.06, alpha=1.0, dash=None, closed=False):
        """A polyline [(x, y), ...]; width in metres; dash=(on, off) in metres (property lines, things overhead)."""
        pts = list(pts) + ([pts[0]] if closed else [])
        runs = [pts]
        if dash:
            runs, cur, on, left = [], [pts[0]], True, dash[0]
            for a, b in zip(pts, pts[1:]):
                seg, pos = math.dist(a, b), 0.0
                while seg - pos > left:
                    pos += left
                    p = (a[0] + (b[0] - a[0]) * pos / seg, a[1] + (b[1] - a[1]) * pos / seg)
                    if on:
                        runs.append(cur + [p])
                    cur, on = [p], not on
                    left = dash[0] if on else dash[1]
                left -= seg - pos
                if on:
                    cur.append(b)
            if on and len(cur) > 1:
                runs.append(cur)
        for r in runs:
            self.ops.append(['line', 'L', self._px(r), width * self.k, round(255 * alpha)])

    def shape(self, pts, line=0.05, alpha=1.0, fill=0.0, tone=None):
        """A closed outline; fill: ink inside (0-1, 0.1-0.2 for a soft wash); tone: the paper colour inside (0-1)."""
        if tone is not None:
            self.ops.append(['poly', 'T', self._px(pts), round(255 * tone)])
        if fill:
            self.ops.append(['poly', 'F', self._px(pts), round(255 * fill)])
        if line:
            self.line(pts, line, alpha, closed=True)

    def circle(self, c, r, line=0.04, alpha=1.0, fill=0.0, tone=None):
        self.shape([(c[0] + r * math.cos(2 * math.pi * i / 48), c[1] + r * math.sin(2 * math.pi * i / 48)) for i in range(48)],
                   line, alpha, fill, tone)

    def canopy(self, c, r, alpha=0.9, fill=0.13):
        """A tree crown seen from above, as landscape architects draw it: a scalloped outline and leaf curls inside."""
        rnd, n = self.rnd, max(7, int(r * 3.2))
        phase, bumps = rnd.uniform(0, 2 * math.pi), [rnd.uniform(0.84, 1.0) for _ in range(n)]
        pts = [(c[0] + r * b * (0.86 + 0.14 * math.sin(math.pi * (i % 10) / 10) ** 0.6) * math.cos(a),
                c[1] + r * b * (0.86 + 0.14 * math.sin(math.pi * (i % 10) / 10) ** 0.6) * math.sin(a))
               for i in range(n * 10) for a, b in [(phase + 2 * math.pi * i / (n * 10), bumps[i // 10])]]
        self.shape(pts, line=0.03 + r * 0.025, alpha=alpha, fill=fill)
        for _ in range(int(3 + r * 2)):
            a, d, cr, a0 = rnd.uniform(0, 2 * math.pi), rnd.uniform(0, 0.68 * r), r * rnd.uniform(0.12, 0.24), rnd.uniform(0, 2 * math.pi)
            self.line([(c[0] + d * math.cos(a) + cr * math.cos(a0 + 0.4 * j), c[1] + d * math.sin(a) + cr * math.sin(a0 + 0.4 * j))
                       for j in range(9)], 0.02 + r * 0.015, alpha * 0.65)

    def stone(self, c, r, alpha=0.85, fill=0.18):
        """A boulder or a stepping stone: an irregular oval, washed inside."""
        rnd = self.rnd
        turn, sq = rnd.uniform(0, math.pi), rnd.uniform(0.55, 0.95)
        pts = []
        for i in range(14):
            a, k = 2 * math.pi * i / 14, rnd.uniform(0.85, 1.08)
            x, y = r * k * math.cos(a), r * k * sq * math.sin(a)
            pts.append((c[0] + x * math.cos(turn) - y * math.sin(turn), c[1] + x * math.sin(turn) + y * math.cos(turn)))
        self.shape(pts, line=0.025 + r * 0.03, alpha=alpha, fill=fill)

    def hatch(self, pts, step=0.4, angle=45.0, width=0.02, alpha=0.5):
        """Parallel lines clipped to a polygon: cut walls, paving joints (two calls at 0 and 90 degrees), roofs."""
        a = math.radians(angle)
        u, v = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        proj = [p[0] * v[0] + p[1] * v[1] for p in pts]
        k = math.floor(min(proj) / step) + 1
        while k * step < max(proj):
            off, hits = k * step, []
            for (p, q), (s, t) in zip(zip(pts, pts[1:] + pts[:1]), zip(proj, proj[1:] + proj[:1])):
                if (s - off) * (t - off) < 0:
                    f = (off - s) / (t - s)
                    hits.append((p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f))
            hits.sort(key=lambda h: h[0] * u[0] + h[1] * u[1])
            for h0, h1 in zip(hits[::2], hits[1::2]):
                self.line([h0, h1], width, alpha)
            k += 1

    def waves(self, inside, n=400, length=(1.5, 4.0), alpha=0.3, width=0.03):
        """Water drawn as short ripples where inside(x, y) is true (the sea below a coast line)."""
        rnd, drawn, tries = self.rnd, 0, 0
        while drawn < n and tries < n * 20:
            tries += 1
            x, y = rnd.uniform(*self.x), rnd.uniform(*self.y)
            ln = rnd.uniform(*length)
            if inside(x, y) and inside(x + ln, y):
                self.line([(x + ln * j / 8, y + 0.12 * ln * math.sin(math.pi * j / 4)) for j in range(9)], width, alpha * rnd.uniform(0.5, 1))
                drawn += 1

    def grid(self, step=5.0, alpha=0.08, width=0.03):
        for gx in range(math.ceil(self.x[0] / step), math.floor(self.x[1] / step) + 1):
            self.line([(gx * step, self.y[0]), (gx * step, self.y[1])], width, alpha)
        for gy in range(math.ceil(self.y[0] / step), math.floor(self.y[1] / step) + 1):
            self.line([(self.x[0], gy * step), (self.x[1], gy * step)], width, alpha)

    def label(self, c, text, size=1.0, ring=True, alpha=0.9):
        """A number or a short word centred on c (size = letter height in metres), in a small circle by default."""
        if ring:
            self.circle(c, size * 0.95, line=0.03 + size * 0.03, alpha=alpha)
        self.ops.append(['text', 'L', self._px([c])[0], text, size * self.k, round(255 * alpha)])

    def image(self, path, font=None):
        """Inks the drawing into an RGB image (R ink, G paper tone) with Pillow, in the first Python that can import it
        (Blender's own Python may see a Pillow built for another version: 09/12/2026)."""
        import subprocess
        os.makedirs(os.path.dirname(path), exist_ok=True)
        spec = {'size': [round((self.x[1] - self.x[0]) * self.k), round((self.y[1] - self.y[0]) * self.k)],
                'ops': self.ops, 'font': font, 'out': path}
        with open(path + '.json', 'w', encoding='utf-8') as f:
            json.dump(spec, f)
        for exe in (sys.executable, 'python3', 'python'):
            try:
                if subprocess.run([exe, '-c', 'import PIL.ImageDraw'], capture_output=True).returncode == 0:
                    break
            except OSError:
                continue
        subprocess.run([exe, '-c', _PLAN_INK, path + '.json'], check=True)
        return path

    def sheet(self, z=0.0, ink=(0.85, 0.93, 1.0), paper=(0.008, 0.03, 0.08), light=(0.09, 0.24, 0.42), glow=1.0,
              reach=800.0, fade=None, font=None):
        """Inks the plan and lays it on the ground at height z, in the middle of a plain paper sheet `reach` metres wide
        (the camera never sees an edge). It glows (emission `glow`), so it also lights the white model in blue.
        fade=(start, end): the sheet turns transparent over those frames and is gone after. Returns (object, fade socket)."""
        import hashlib
        path = self.image(os.path.join(ASSETS, '_plans', f'plan-{hashlib.sha1(json.dumps(self.ops).encode()).hexdigest()[:10]}.png'), font)
        cx, cy, h = (self.x[0] + self.x[1]) / 2, (self.y[0] + self.y[1]) / 2, reach / 2
        me = bpy.data.meshes.new('plan')
        corners = [(cx - h, cy - h), (cx + h, cy - h), (cx + h, cy + h), (cx - h, cy + h)]
        me.from_pydata([(a, b, z) for a, b in corners], [], [(0, 1, 2, 3)])
        uv = me.uv_layers.new(name='plan')
        for loop in me.loops:
            a, b = corners[loop.vertex_index]
            uv.data[loop.index].uv = ((a - self.x[0]) / (self.x[1] - self.x[0]), (b - self.y[0]) / (self.y[1] - self.y[0]))
        m = bpy.data.materials.new('plan')
        n, l = m.node_tree.nodes, m.node_tree.links
        for x in [x for x in n if x.type == 'BSDF_PRINCIPLED']:
            n.remove(x)
        tex, sep = n.new('ShaderNodeTexImage'), n.new('ShaderNodeSeparateColor')
        tex.image, tex.extension = bpy.data.images.load(path), 'CLIP'   # outside the drawing: plain paper
        tex.image.colorspace_settings.interop_id = 'data'
        l.new(n.new('ShaderNodeUVMap').outputs['UV'], tex.inputs['Vector']); l.new(tex.outputs['Color'], sep.inputs['Color'])
        tone, inked = n.new('ShaderNodeMix'), n.new('ShaderNodeMix')
        for mx, fac, a, b in ((tone, sep.outputs['Green'], paper, light), (inked, sep.outputs['Red'], None, ink)):
            mx.data_type = 'RGBA'
            l.new(fac, mx.inputs['Factor'])
            if a:
                mx.inputs[6].default_value = (*a, 1)
            mx.inputs[7].default_value = (*b, 1)
        l.new(tone.outputs[2], inked.inputs[6])
        em, see, val = n.new('ShaderNodeEmission'), n.new('ShaderNodeMixShader'), n.new('ShaderNodeValue')
        em.inputs['Strength'].default_value, val.outputs[0].default_value = glow, 1.0
        l.new(inked.outputs[2], em.inputs['Color'])
        l.new(val.outputs[0], see.inputs['Fac']); l.new(n.new('ShaderNodeBsdfTransparent').outputs[0], see.inputs[1])
        l.new(em.outputs[0], see.inputs[2]); l.new(see.outputs[0], next(x for x in n if x.type == 'OUTPUT_MATERIAL').inputs['Surface'])
        me.materials.append(m)
        ob = bpy.data.objects.new('plan', me)
        bpy.context.scene.collection.objects.link(ob)
        ob.visible_shadow = False
        if fade:
            key(val.outputs[0], 'default_value', [(1, 1.0), (fade[0], 1.0), (fade[1], 0.0)])
            key(ob, 'hide_render', [(1, False), (fade[1], False), (fade[1] + 1, True)], interp='CONSTANT')
        _REPORT['notes']['plan'] = {'image': os.path.basename(path), 'strokes': len(self.ops)}
        return ob, val.outputs[0]


def void(color=(0, 0, 0), amount=1.0):
    """The camera sees a flat colour instead of the sky, while light and reflections still come from the world (HDRI).
    Returns the `amount` socket (1 = flat colour, 0 = the sky): key it to open a dark void onto the real sky."""
    w = bpy.context.scene.world
    n, l = w.node_tree.nodes, w.node_tree.links
    out = next(x for x in n if x.type == 'OUTPUT_WORLD')
    sky = out.inputs['Surface'].links[0].from_socket
    flat, path, mul, mix = n.new('ShaderNodeBackground'), n.new('ShaderNodeLightPath'), n.new('ShaderNodeMath'), n.new('ShaderNodeMixShader')
    flat.inputs['Color'].default_value = (*color[:3], 1)
    mul.operation, mul.inputs[1].default_value = 'MULTIPLY', amount
    l.new(path.outputs['Is Camera Ray'], mul.inputs[0]); l.new(mul.outputs[0], mix.inputs['Fac'])
    l.new(sky, mix.inputs[1]); l.new(flat.outputs['Background'], mix.inputs[2])
    l.new(mix.outputs[0], out.inputs['Surface'])
    return mul.inputs[1]


def rig(kind, objs, power=1.0, warm=(1.0, 0.85, 0.7)):
    """Studio lights placed and sized from the subject's bounding box, so the same call works on a watch or a car:
    'studio' (key, fill, rim softboxes), 'strips' (two tall rim strips + a top strip: long highlights on metal and
    glass). Area powers grow with distance squared, so the light on the subject stays the same at any scale.
    Outdoors the sun comes with the HDRI (hdri(..., sun_toward=)). Returns the lights."""
    c, size = bounds(objs)
    r = max(size.length / 2, 0.01)
    d = 3 * r
    P = lambda w: w * power * d * d   # watts for a given strength at the subject
    at = tuple(c)
    if kind == 'studio':
        return [light('AREA', c + Vector((-0.8, -0.9, 0.9)) * d, energy=P(25), size=2 * r, color=warm, target=at),
                light('AREA', c + Vector((1.0, -0.8, 0.2)) * d, energy=P(7), size=3 * r, target=at),
                light('AREA', c + Vector((0.6, 1.0, 0.8)) * d, energy=P(30), size=r, target=at)]
    return [light('AREA', c + Vector((-1.0, 0.6, 0.1)) * d, energy=P(40), size=0.15 * r, size_y=3 * r, target=at),
            light('AREA', c + Vector((1.0, 0.6, 0.1)) * d, energy=P(40), size=0.15 * r, size_y=3 * r, target=at),
            light('AREA', c + Vector((0, 0.2, 1.1)) * d, energy=P(20), size=3 * r, size_y=0.15 * r, target=at),
            light('AREA', c + Vector((0, -1.2, 0.3)) * d, energy=P(4), size=2 * r, target=at)]


def light(kind, location=(0, 0, 3), rotation=(0, 0, 0), energy=100.0, color=(1, 1, 1), size=0.5, camera_visible=False, target=None,
          portal=False, size_y=None, kelvin=None):
    """kind: SUN, AREA, POINT, SPOT; rotation in degrees, or `target` (x, y, z) to aim at.
    portal=True (AREA only): emits nothing, tells Cycles where the sky (HDRI) comes in: put one over each window or
    door of an interior, as big as the opening, facing in; less noise for the same samples (no effect outdoors)."""
    d = bpy.data.lights.new(kind.lower(), kind)
    if kelvin:   # real sources: candle 1850, tungsten 2700, warm LED 3000, neutral 4000, noon sun 5600, overcast 7000
        d.use_temperature, d.temperature = True, kelvin
    if kind == 'AREA' and size_y:
        d.shape, d.size_y = 'RECTANGLE', size_y
    if portal:
        d.cycles.is_portal = True
    d.energy, d.color = energy, color
    if kind == 'SUN':
        d.angle = math.radians(2.5)
    elif kind == 'AREA':
        d.size = size
    else:
        d.shadow_soft_size = size
    o = bpy.data.objects.new(d.name, d)
    o.location, o.rotation_euler = location, tuple(math.radians(a) for a in rotation)
    o.visible_camera = camera_visible
    bpy.context.scene.collection.objects.link(o)
    if target:
        o.constraints.new('TRACK_TO').target = empty('aim_' + d.name, target)
    return o


def link_lights(lights, objects):
    """Light linking (Cycles): these lights light, and show in the reflections of, these objects only (children
    included). Keeps glass clean while the metal around it takes strong strips, gives a glint only to the crystal,
    a rim light only to the product."""
    col = bpy.data.collections.new('b3d_lit')
    for o in {x for o in objects for x in (o, *o.children_recursive) if x.type == 'MESH'}:
        col.objects.link(o)
    for lp in lights:
        lp.light_linking.receiver_collection = col
    return col


def frame(objs, direction=(0, -1, 0.25), lens=50.0, fill=0.8, aspect=16 / 9):
    """(location, target) of a camera that sees objs from `direction` (from the subject towards the camera) and makes
    their bounding box fill `fill` of the frame width or height, whichever is reached first, for any size and shape;
    feed it to camera(path=[(1, location)], target=[(1, target)], lens=lens)."""
    c, size = bounds(objs)
    back = Vector(direction).normalized()
    right = (-back).cross(Vector((0, 0, 1)))
    right = right.normalized() if right.length > 1e-6 else Vector((1, 0, 0))
    up = right.cross(-back)
    corners = [c + Vector((sx * size.x, sy * size.y, sz * size.z)) / 2 for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    w = max(abs((p - c).dot(right)) for p in corners)
    h = max(abs((p - c).dot(up)) for p in corners)
    near = max((p - c).dot(back) for p in corners)   # the part of the box nearest the camera
    tan_w = 18 / lens                                  # 36 mm sensor, horizontal
    dist = near + max(w / (fill * tan_w), h / (fill * tan_w / aspect))
    return tuple(c + back * dist), tuple(c)


def camera(path, target, lens=24.0, shift_y=0.0, focus=None, fstop=4.0):
    """A camera that travels along `path` [(frame, (x,y,z)), ...] looking at `target` [(frame, (x,y,z)), ...], eased.
    focus: a distance in metres, or an object the focus follows while the camera moves (depth of field at `fstop`)."""
    cam = bpy.data.cameras.new('cam'); cam.lens, cam.shift_y = lens, shift_y
    cam.clip_end = 10000.0   # default 1 km: far mountains and the sea to the horizon would vanish
    if focus:
        cam.dof.use_dof, cam.dof.aperture_fstop = True, fstop
        if isinstance(focus, bpy.types.Object):
            cam.dof.focus_object = focus
        else:
            cam.dof.focus_distance = focus
    co = bpy.data.objects.new('cam', cam); bpy.context.scene.collection.objects.link(co)
    aim = empty('aim')
    co.constraints.new('TRACK_TO').target = aim
    key(co, 'location', [(f, Vector(p)) for f, p in path])
    key(aim, 'location', [(f, Vector(p)) for f, p in target])
    bpy.context.scene.camera = co
    return co
