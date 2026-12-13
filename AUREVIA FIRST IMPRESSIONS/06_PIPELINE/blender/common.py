"""Shared Blender (bpy 5.x) helpers for the AUREVIA brand film.

Everything is deterministic: animation is baked as one LINEAR key per frame from
Python easing functions, so every renderer reads the same curves as timeline.json.
"""
import json
import math
import os
import sys
import time

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
PIPE = os.path.dirname(HERE)
TIMELINE = json.load(open(os.path.join(PIPE, 'timeline.json')))
FPS = TIMELINE['fps']


# ───────────────────────────── args ─────────────────────────────
def args():
    """Parse `-- key=value` pairs after the `--` separator."""
    out = {}
    if '--' in sys.argv:
        for a in sys.argv[sys.argv.index('--') + 1:]:
            if '=' in a:
                k, v = a.split('=', 1)
                out[k] = v
            else:
                out[a] = '1'
    return out


# ───────────────────────────── easing ─────────────────────────────
def clamp01(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def smoothstep(e0, e1, x):
    t = clamp01((x - e0) / (e1 - e0)) if e1 != e0 else (1.0 if x >= e1 else 0.0)
    return t * t * (3 - 2 * t)


def ease_in_out_cubic(t):
    t = clamp01(t)
    return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def ease_out_cubic(t):
    t = clamp01(t)
    return 1 - (1 - t) ** 3


def ease_in_cubic(t):
    t = clamp01(t)
    return t ** 3


def ease_out_expo(t):
    t = clamp01(t)
    return 1.0 if t >= 1 else 1 - 2 ** (-10 * t)


def cubic_bezier(p1x, p1y, p2x, p2y):
    """CSS-style cubic-bezier easing (same curves as the website tokens)."""
    def bez(t, a, b):
        return 3 * a * (1 - t) ** 2 * t + 3 * b * (1 - t) * t ** 2 + t ** 3

    def f(x):
        x = clamp01(x)
        lo, hi = 0.0, 1.0
        for _ in range(40):
            mid = (lo + hi) / 2
            if bez(mid, p1x, p2x) < x:
                lo = mid
            else:
                hi = mid
        return bez((lo + hi) / 2, p1y, p2y)
    return f


EASE_CINE = cubic_bezier(0.65, 0, 0.15, 1)
EASE_OUT = cubic_bezier(0.16, 1, 0.3, 1)
EASE_IN_OUT = cubic_bezier(0.76, 0, 0.24, 1)


def lerp(a, b, t):
    return a + (b - a) * t


def vlerp(a, b, t):
    return Vector(a).lerp(Vector(b), t)


# ───────────────────────────── scene ─────────────────────────────
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def setup_render(sc, w=1080, h=1920, spp=24, threshold=0.03, motion_blur=True, look='Medium High Contrast'):
    sc.render.engine = 'CYCLES'
    cy = sc.cycles
    cy.device = 'CPU'
    cy.samples = spp
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = threshold
    cy.adaptive_min_samples = max(4, spp // 4)
    cy.use_denoising = True
    cy.denoiser = 'OPENIMAGEDENOISE'
    try:
        cy.denoising_prefilter = 'ACCURATE'
        cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    except Exception:
        pass
    cy.max_bounces = 5
    cy.diffuse_bounces = 1
    cy.glossy_bounces = 4
    cy.transmission_bounces = 2
    cy.volume_bounces = 0
    cy.transparent_max_bounces = 8
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.blur_glossy = 0.5
    cy.sample_clamp_indirect = 6.0
    cy.light_sampling_threshold = 0.01
    sc.render.use_persistent_data = True
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.resolution_percentage = 100
    sc.render.fps = FPS
    sc.render.use_motion_blur = motion_blur
    sc.render.motion_blur_shutter = 0.5          # 180° shutter
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.image_settings.color_depth = '16'
    sc.view_settings.view_transform = 'AgX'
    looks = [i.identifier for i in sc.view_settings.bl_rna.properties['look'].enum_items_static] if False else None
    for candidate in (look, 'AgX - ' + look, 'None'):
        try:
            sc.view_settings.look = candidate
            break
        except Exception:
            continue
    sc.view_settings.exposure = 0.0
    sc.view_settings.gamma = 1.0


def world(sc, color=(0.0, 0.0, 0.0), strength=1.0):
    w = bpy.data.worlds.new('World')
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    bg.inputs[0].default_value = (*color, 1)
    bg.inputs[1].default_value = strength
    return w


# ───────────────────────────── materials ─────────────────────────────
def _principled(m):
    m.use_nodes = True
    return m.node_tree.nodes['Principled BSDF'], m.node_tree


def roughness_variation(nt, p, lo, hi, scale=0.12, detail=2.0):
    """Subtle large-scale roughness variation: real polished stone is never uniform."""
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = scale
    nz.inputs['Detail'].default_value = detail
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = 0.35
    mr.inputs['From Max'].default_value = 0.65
    mr.inputs['To Min'].default_value = lo
    mr.inputs['To Max'].default_value = hi
    nt.links.new(nz.outputs['Fac'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], p.inputs['Roughness'])


def mat_obsidian(name='Obsidian', base=(0.0055, 0.006, 0.007), rough=(0.025, 0.06)):
    m = bpy.data.materials.new(name)
    p, nt = _principled(m)
    p.inputs['Base Color'].default_value = (*base, 1)
    p.inputs['Metallic'].default_value = 0.0
    p.inputs['IOR'].default_value = 1.5
    roughness_variation(nt, p, rough[0], rough[1])
    return m


def mat_obsidian_coat(name='ObsidianCoat', base=(0.006, 0.0065, 0.0075), base_rough=0.16, coat_rough=0.012, variation=True):
    """Polished black stone under a lacquer: a crisp mirror coat over a softer
    sheen, so a passing light reads as a sharp line with a soft glow around it."""
    m = bpy.data.materials.new(name)
    p, nt = _principled(m)
    p.inputs['Base Color'].default_value = (*base, 1)
    p.inputs['Metallic'].default_value = 0.0
    p.inputs['IOR'].default_value = 1.55
    if variation:
        roughness_variation(nt, p, base_rough * 0.9, base_rough * 1.1)
    else:
        p.inputs['Roughness'].default_value = base_rough
    p.inputs['Coat Weight'].default_value = 1.0
    p.inputs['Coat Roughness'].default_value = coat_rough
    p.inputs['Coat IOR'].default_value = 1.5
    return m


def mat_gradient_emitter(name='Softbox', color=(0.8, 0.85, 0.95), strength=1.0, z0=-0.5, z1=0.5, power=1.6):
    """Emission that ramps from 0 (at object z0) to full (at z1): a graded softbox
    seen only in reflections."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != 'OUTPUT_MATERIAL':
            nt.nodes.remove(n)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sep.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = z0
    mr.inputs['From Max'].default_value = z1
    nt.links.new(sep.outputs['Y'], mr.inputs['Value'])
    pw = nt.nodes.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = power
    nt.links.new(mr.outputs['Result'], pw.inputs[0])
    g = nt.nodes.new('ShaderNodeMath'); g.operation = 'MULTIPLY'; g.inputs[1].default_value = strength
    g.name = 'Gain'
    nt.links.new(pw.outputs[0], g.inputs[0])
    e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (*color, 1)
    nt.links.new(g.outputs[0], e.inputs['Strength'])
    nt.links.new(e.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
    return m, g


def mat_soft_emitter(name='SoftPanel', color=(0.8, 0.85, 0.95), strength=1.0, px=1.2, py=1.2, bias_top=1.0):
    """Feathered emitter: sin(pi*u)^px * sin(pi*v)^py (no hard edges in reflections).
    bias_top > 1 makes the top brighter than the bottom (graded softbox)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != 'OUTPUT_MATERIAL':
            nt.nodes.remove(n)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['UV'], sep.inputs[0])

    def m_(op, a=None, b=None, va=None, vb=None):
        n = nt.nodes.new('ShaderNodeMath'); n.operation = op
        if a is not None: nt.links.new(a, n.inputs[0])
        if va is not None: n.inputs[0].default_value = va
        if b is not None: nt.links.new(b, n.inputs[1])
        if vb is not None: n.inputs[1].default_value = vb
        return n.outputs[0]
    fu = m_('POWER', m_('SINE', m_('MULTIPLY', sep.outputs['X'], vb=math.pi)), vb=px)
    fv = m_('POWER', m_('SINE', m_('MULTIPLY', sep.outputs['Y'], vb=math.pi)), vb=py)
    grade = m_('POWER', m_('ADD', m_('MULTIPLY', sep.outputs['Y'], vb=0.8), vb=0.2), vb=bias_top)
    g = nt.nodes.new('ShaderNodeMath'); g.operation = 'MULTIPLY'; g.inputs[1].default_value = strength; g.name = 'Gain'
    nt.links.new(m_('MULTIPLY', m_('MULTIPLY', fu, fv), grade), g.inputs[0])
    e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (*color, 1)
    nt.links.new(g.outputs[0], e.inputs['Strength'])
    nt.links.new(e.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
    return m, g


def world_horizon(sc, color=(0.50, 0.55, 0.64), sharpness=9.0):
    """Black sky with a soft glow at the horizon (at infinity, so it never shows edges).
    Returns the node whose input[1] is the glow gain (keyframe it)."""
    w = bpy.data.worlds.new('World')
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes['Background']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    ab = nt.nodes.new('ShaderNodeMath'); ab.operation = 'ABSOLUTE'
    nt.links.new(sep.outputs['Z'], ab.inputs[0])
    mu = nt.nodes.new('ShaderNodeMath'); mu.operation = 'MULTIPLY'; mu.inputs[1].default_value = -sharpness
    nt.links.new(ab.outputs[0], mu.inputs[0])
    ex = nt.nodes.new('ShaderNodeMath'); ex.operation = 'EXPONENT'
    nt.links.new(mu.outputs[0], ex.inputs[0])
    g = nt.nodes.new('ShaderNodeMath'); g.operation = 'MULTIPLY'; g.inputs[1].default_value = 0.0; g.name = 'Gain'
    nt.links.new(ex.outputs[0], g.inputs[0])
    bg.inputs[0].default_value = (*color, 1)
    nt.links.new(g.outputs[0], bg.inputs[1])
    return w, g


def mat_chrome(name='Chrome', base=(0.90, 0.91, 0.93), rough=0.035, aniso=0.0):
    m = bpy.data.materials.new(name)
    p, nt = _principled(m)
    p.inputs['Base Color'].default_value = (*base, 1)
    p.inputs['Metallic'].default_value = 1.0
    p.inputs['Roughness'].default_value = rough
    if aniso:
        p.inputs['Anisotropic'].default_value = aniso
    return m


def mat_matte(name='MatteBlack', base=(0.004, 0.004, 0.005), rough=0.85):
    m = bpy.data.materials.new(name)
    p, nt = _principled(m)
    p.inputs['Base Color'].default_value = (*base, 1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Specular IOR Level'].default_value = 0.2
    return m


def mat_emission(name='Emit', color=(0.84, 0.89, 1.0), strength=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != 'OUTPUT_MATERIAL':
            nt.nodes.remove(n)
    e = nt.nodes.new('ShaderNodeEmission')
    e.inputs['Color'].default_value = (*color, 1)
    e.inputs['Strength'].default_value = strength
    nt.links.new(e.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
    return m, e


def mat_beam(name='Beam', color=(0.80, 0.86, 1.0), strength=1.0, axis='Z', falloff=2.0):
    """A soft additive light-shaft card: bright along its centre line, fading to
    nothing at its edges and ends. Rendered as emission over transparency, so it
    adds light without noise (no volume scattering needed)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != 'OUTPUT_MATERIAL':
            nt.nodes.remove(n)
    out = nt.nodes['Material Output']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['UV'], sep.inputs[0])
    # across = |u-0.5|*2 → 0 centre, 1 edge
    sub = nt.nodes.new('ShaderNodeMath'); sub.operation = 'SUBTRACT'; sub.inputs[1].default_value = 0.5
    nt.links.new(sep.outputs['X'], sub.inputs[0])
    ab = nt.nodes.new('ShaderNodeMath'); ab.operation = 'ABSOLUTE'
    nt.links.new(sub.outputs[0], ab.inputs[0])
    mul2 = nt.nodes.new('ShaderNodeMath'); mul2.operation = 'MULTIPLY'; mul2.inputs[1].default_value = 2.0
    nt.links.new(ab.outputs[0], mul2.inputs[0])
    inv = nt.nodes.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    nt.links.new(mul2.outputs[0], inv.inputs[1])
    pw = nt.nodes.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = falloff
    nt.links.new(inv.outputs[0], pw.inputs[0])
    # along = sin(pi*v) → soft ends
    mulpi = nt.nodes.new('ShaderNodeMath'); mulpi.operation = 'MULTIPLY'; mulpi.inputs[1].default_value = math.pi
    nt.links.new(sep.outputs['Y'], mulpi.inputs[0])
    sn = nt.nodes.new('ShaderNodeMath'); sn.operation = 'SINE'
    nt.links.new(mulpi.outputs[0], sn.inputs[0])
    prod = nt.nodes.new('ShaderNodeMath'); prod.operation = 'MULTIPLY'
    nt.links.new(pw.outputs[0], prod.inputs[0]); nt.links.new(sn.outputs[0], prod.inputs[1])
    gain = nt.nodes.new('ShaderNodeMath'); gain.operation = 'MULTIPLY'; gain.inputs[1].default_value = strength
    gain.name = 'BeamGain'
    nt.links.new(prod.outputs[0], gain.inputs[0])
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*color, 1)
    nt.links.new(gain.outputs[0], em.inputs['Strength'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    add = nt.nodes.new('ShaderNodeAddShader')
    nt.links.new(tr.outputs[0], add.inputs[0]); nt.links.new(em.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs['Surface'])
    return m, gain


# ───────────────────────────── objects ─────────────────────────────
def box(name, size, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.0, segments=3, bevel_mat_index=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        b = o.modifiers.new('Bevel', 'BEVEL')
        b.width = bevel
        b.segments = segments
        b.limit_method = 'ANGLE'
        b.harden_normals = False
        if bevel_mat_index is not None:
            b.material = bevel_mat_index
    return o


def plane(name, size_x, size_y, loc=(0, 0, 0), rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.scale = (size_x, size_y, 1)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return o


def assign_by_normal(o, rules, default=0):
    """rules: list of (axis_vector, min_dot, material_index) evaluated in order."""
    for poly in o.data.polygons:
        idx = default
        for axis, mind, mi in rules:
            if poly.normal.dot(Vector(axis)) >= mind:
                idx = mi
                break
        poly.material_index = idx


def area_light(name, size=(1, 1), energy=100.0, color=(1, 1, 1), loc=(0, 0, 0), rot=(0, 0, 0),
               spread=180.0, camera=False, shape='RECTANGLE'):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.shape = shape
    ld.size = size[0]
    ld.size_y = size[1]
    ld.energy = energy
    ld.color = color
    ld.spread = math.radians(spread)
    o = bpy.data.objects.new(name, ld)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = rot
    o.visible_camera = camera
    return o


def camera(sc, name='Cam', lens=30.0, sensor=36.0):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_fit = 'VERTICAL'
    cd.sensor_height = sensor
    cd.sensor_width = sensor
    cd.clip_start = 0.05
    cd.clip_end = 2000
    o = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(o)
    sc.camera = o
    return o


def look_at(obj, target, roll=0.0):
    d = Vector(target) - obj.location
    q = d.to_track_quat('-Z', 'Y')
    obj.rotation_euler = q.to_euler()
    if roll:
        obj.rotation_euler.rotate_axis('Z', roll)


# ───────────────────────────── animation baking ─────────────────────────────
def key_all_linear(objs_or_ids):
    for idb in objs_or_ids:
        ad = getattr(idb, 'animation_data', None)
        if not ad or not ad.action:
            continue
        act = ad.action
        curves = []
        if hasattr(act, 'fcurves'):
            curves = list(act.fcurves)
        else:  # Blender 5 layered actions
            for layer in getattr(act, 'layers', []):
                for strip in layer.strips:
                    for cb in strip.channelbags:
                        curves.extend(cb.fcurves)
        for fc in curves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'


def frames(t0, t1):
    return range(int(round(t0 * FPS)), int(round(t1 * FPS)))


# ───────────────────────────── rendering ─────────────────────────────
def render_frames(sc, outdir, frame_list, tag=''):
    os.makedirs(outdir, exist_ok=True)
    log = open(os.path.join(outdir, '_render.log'), 'a')
    t_all = time.time()
    for i, f in enumerate(frame_list):
        path = os.path.join(outdir, f'f{f:04d}.png')
        if os.path.exists(path) and os.path.getsize(path) > 0:
            continue
        sc.frame_set(f)
        sc.render.filepath = path + '.tmp.png'
        t = time.time()
        bpy.ops.render.render(write_still=True)
        os.replace(path + '.tmp.png', path)
        msg = f'{tag} frame {f} ({i + 1}/{len(frame_list)}) {time.time() - t:.1f}s total {time.time() - t_all:.0f}s'
        print(msg, flush=True)
        log.write(msg + '\n'); log.flush()
    log.close()
