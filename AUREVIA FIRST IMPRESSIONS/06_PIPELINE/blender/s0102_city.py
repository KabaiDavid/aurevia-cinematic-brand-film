"""S01 THE OPENING + S02 THE EMOTION: one world, path traced in Cycles.

A city at golden hour. The low sun stands behind the S01 camera, so every
facade that faces the lens is lit gold and its glass mirrors the sunset, while
the sky ahead turns to the rose and blue of the Earth's shadow. The camera
cranes up an avenue toward its terminating tower, AUREVIA's "first
impression": a slender bronze-finned tower whose double-height glass floor
holds a restaurant.

S02 is inside that floor, in the same world: the sun now stands in the
windows, low over the city the viewer has just flown over, and pours across
linen, crystal and brass. The camera tracks along the window tables; a walnut
edit cuts from it to the first website on the 9.0 s downbeat.

usage (from 06_PIPELINE):
  python3 blender/s0102_city.py -- shot=S01 [frames=a-b] [w=1080 h=1920 spp=..]
  python3 blender/s0102_city.py -- shot=S02 ...
  python3 blender/s0102_city.py -- shot=S01 test=12   (one test frame)
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import common as C  # noqa: E402

A = C.args()
SHOT = A.get('shot', 'S01')
W, H = int(A.get('w', 1080)), int(A.get('h', 1920))
FPS = C.FPS

# ─────────────────────────── sun & haze ───────────────────────────
SUN_ELEV = math.radians(float(A.get('elev', 6.5)))
SUN_AZ = math.radians(float(A.get('az', 9.0)))   # sun direction: due -Y, turned slightly toward +X
SUN_DIR = Vector((math.sin(SUN_AZ) * math.cos(SUN_ELEV), -math.cos(SUN_AZ) * math.cos(SUN_ELEV), math.sin(SUN_ELEV)))  # toward the sun
SUN_COL = (1.0, 0.58, 0.30)
HAZE_COL = (0.80, 0.64, 0.60)
SUN_HAZE = (1.0, 0.60, 0.30)
REST_Z = 108.0                          # restaurant floor level in tower T0
REST_H = 6.0                            # double-height room
T0_HALF = 22.0                          # T0 footprint half-width

random.seed(7)
sc = C.reset()


# ─────────────────────────── node helpers ───────────────────────────
class NB:
    """Tiny node-building helper for shader trees."""

    def __init__(self, nt):
        self.nt = nt

    def n(self, kind, **inputs):
        node = self.nt.nodes.new(kind)
        for k, v in inputs.items():
            if k.startswith('_'):
                setattr(node, k[1:], v)
                continue
            self.set(node.inputs[k], v)
        return node

    def set(self, sock, v):
        if hasattr(v, 'is_linked') or hasattr(v, 'links'):
            self.nt.links.new(v, sock)
        elif isinstance(v, (int, float)):
            if hasattr(sock, 'default_value'):
                try:
                    sock.default_value = v
                except TypeError:
                    sock.default_value = (v,) * len(sock.default_value)
        else:
            sock.default_value = v

    def math(self, op, a, b=None, c=None):
        m = self.nt.nodes.new('ShaderNodeMath')
        m.operation = op
        self.set(m.inputs[0], a)
        if b is not None:
            self.set(m.inputs[1], b)
        if c is not None:
            self.set(m.inputs[2], c)
        return m.outputs[0]

    def vmath(self, op, a, b=None, out=0):
        m = self.nt.nodes.new('ShaderNodeVectorMath')
        m.operation = op
        self.set(m.inputs[0], a)
        if b is not None:
            self.set(m.inputs[1], b)
        return m.outputs[out]

    def link(self, a, b):
        self.nt.links.new(a, b)


def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    return m, nt, p, NB(nt)


def add_haze(m, nt, b, shader_out, L=2200.0, strength=0.85, start=80.0):
    """Aerial perspective on camera rays only: mix toward the haze colour with
    distance (exp falloff). Reflections are left untouched."""
    out = nt.nodes['Material Output']
    cam = b.n('ShaderNodeCameraData')
    lp = b.n('ShaderNodeLightPath')
    d = b.math('MAXIMUM', b.math('SUBTRACT', cam.outputs['View Distance'], start), 0.0)
    f = b.math('MULTIPLY', b.math('SUBTRACT', 1.0, b.math('EXPONENT', b.math('DIVIDE', b.math('MULTIPLY', d, -1.0), L))), strength)
    f = b.math('MULTIPLY', f, lp.outputs['Is Camera Ray'])
    # the haze glows gold toward the sun and stays a cooler rose elsewhere
    geo = b.n('ShaderNodeNewGeometry')
    cosang = b.vmath('DOT_PRODUCT', b.vmath('SCALE', geo.outputs['Incoming']) if False else geo.outputs['Incoming'], (-SUN_DIR.x, -SUN_DIR.y, -SUN_DIR.z), out=1)
    w = b.math('POWER', b.math('MAXIMUM', cosang, 0.0), 5.0)
    hc = b.n('ShaderNodeMix', _data_type='RGBA', Factor=w, A=(*HAZE_COL, 1),
             B=(SUN_HAZE[0] * SUN_HAZE_GAIN, SUN_HAZE[1] * SUN_HAZE_GAIN, SUN_HAZE[2] * SUN_HAZE_GAIN, 1))
    em = b.n('ShaderNodeEmission', Color=hc.outputs[2], Strength=HAZE_GAIN)
    mix = b.n('ShaderNodeMixShader')
    b.link(f, mix.inputs[0])
    b.link(shader_out, mix.inputs[1])
    b.link(em.outputs[0], mix.inputs[2])
    b.link(mix.outputs[0], out.inputs['Surface'])


HAZE_GAIN = float(A.get('haze', 0.55))
SUN_HAZE_GAIN = float(A.get('sunhaze', 3.2))


def facade_coords(b):
    geo = b.n('ShaderNodeNewGeometry')
    sep_p = b.n('ShaderNodeSeparateXYZ', Vector=geo.outputs['Position'])
    sep_n = b.n('ShaderNodeSeparateXYZ', Vector=geo.outputs['Normal'])
    h = b.math('ADD', b.math('MULTIPLY', sep_p.outputs['X'], b.math('ABSOLUTE', sep_n.outputs['Y'])),
               b.math('MULTIPLY', sep_p.outputs['Y'], b.math('ABSOLUTE', sep_n.outputs['X'])))
    upish = b.math('GREATER_THAN', b.math('ABSOLUTE', sep_n.outputs['Z']), 0.7)
    return geo, h, sep_p.outputs['Z'], upish


def cell_random(b, u, v, seed_sock, k=0.0):
    fu = b.math('FLOOR', u)
    fv = b.math('FLOOR', v)
    comb = b.n('ShaderNodeCombineXYZ')
    b.link(fu, comb.inputs[0]); b.link(fv, comb.inputs[1])
    b.link(b.math('ADD', b.math('MULTIPLY', seed_sock, 97.0), k), comb.inputs[2])
    wn = b.n('ShaderNodeTexWhiteNoise', _noise_dimensions='3D', Vector=comb.outputs[0])
    return wn.outputs['Value'], wn.outputs['Color']


def mat_glass_tower(name, tint=(0.16, 0.175, 0.19), frame=(0.42, 0.41, 0.40), frame_metal=1.0, frame_rough=0.32,
                    panel_w=1.5, floor_h=4.0, mull=0.07, band=0.16, lit=0.035, roof=(0.05, 0.05, 0.055)):
    m, nt, p, b = new_mat(name)
    geo, h, z, upish = facade_coords(b)
    oi = b.n('ShaderNodeObjectInfo')
    u = b.math('DIVIDE', h, panel_w)
    v = b.math('DIVIDE', z, floor_h)
    rnd, rcol = cell_random(b, u, v, oi.outputs['Random'])
    rnd2, _ = cell_random(b, u, v, oi.outputs['Random'], 13.0)
    fu = b.math('FRACT', u)
    fv = b.math('FRACT', v)
    is_m = b.math('MAXIMUM', b.math('LESS_THAN', fu, mull), b.math('LESS_THAN', fv, band))
    is_m = b.math('MAXIMUM', is_m, upish)
    # glass: per-panel tint, roughness and a tiny tilt (no curtain wall is perfectly flat)
    tint_v = b.n('ShaderNodeMix', _data_type='RGBA', Factor=b.math('MULTIPLY', rnd, 0.35),
                 A=(*tint, 1), B=(tint[0] * 1.25, tint[1] * 1.2, tint[2] * 1.12, 1))
    col = b.n('ShaderNodeMix', _data_type='RGBA', Factor=is_m, A=tint_v.outputs[2], B=(*frame, 1))
    roofmix = b.n('ShaderNodeMix', _data_type='RGBA', Factor=upish, A=col.outputs[2], B=(*roof, 1))
    b.link(roofmix.outputs[2], p.inputs['Base Color'])
    b.link(b.n('ShaderNodeMix', _data_type='FLOAT', Factor=is_m, A=1.0, B=frame_metal).outputs[0], p.inputs['Metallic'])
    gr = b.math('ADD', 0.012, b.math('MULTIPLY', rnd2, 0.05))
    b.link(b.n('ShaderNodeMix', _data_type='FLOAT', Factor=is_m, A=gr, B=frame_rough).outputs[0], p.inputs['Roughness'])
    # tilt the normal of each panel by up to ~1°
    off = b.vmath('SUBTRACT', rcol, (0.5, 0.5, 0.5))
    off = b.vmath('MULTIPLY', off, (0.016, 0.016, 0.016))
    nrm = b.vmath('NORMALIZE', b.vmath('ADD', geo.outputs['Normal'], off))
    nmix = b.n('ShaderNodeMix', _data_type='VECTOR', Factor=is_m, A=nrm, B=geo.outputs['Normal'])
    b.link(nmix.outputs[1], p.inputs['Normal'])
    # a few offices already lit for the evening
    on = b.math('GREATER_THAN', rnd2, 1.0 - lit)
    on = b.math('MULTIPLY', on, b.math('SUBTRACT', 1.0, is_m))
    b.set(p.inputs['Emission Color'], (1.0, 0.66, 0.38, 1))
    b.link(b.math('MULTIPLY', on, b.math('ADD', 0.08, b.math('MULTIPLY', rnd, 0.22))), p.inputs['Emission Strength'])
    add_haze(m, nt, b, p.outputs[0])
    return m


def mat_stone_tower(name, stone=(0.52, 0.43, 0.33), panel_w=3.0, floor_h=3.8, win=(0.22, 0.78, 0.28, 0.86), lit=0.04):
    m, nt, p, b = new_mat(name)
    geo, h, z, upish = facade_coords(b)
    oi = b.n('ShaderNodeObjectInfo')
    u = b.math('DIVIDE', h, panel_w)
    v = b.math('DIVIDE', z, floor_h)
    rnd, rcol = cell_random(b, u, v, oi.outputs['Random'])
    fu = b.math('FRACT', u)
    fv = b.math('FRACT', v)
    inx = b.math('MULTIPLY', b.math('GREATER_THAN', fu, win[0]), b.math('LESS_THAN', fu, win[1]))
    iny = b.math('MULTIPLY', b.math('GREATER_THAN', fv, win[2]), b.math('LESS_THAN', fv, win[3]))
    isw = b.math('MULTIPLY', b.math('MULTIPLY', inx, iny), b.math('SUBTRACT', 1.0, upish))
    nz = b.n('ShaderNodeTexNoise', Scale=0.6, Detail=3.0, Vector=geo.outputs['Position'])
    st = b.n('ShaderNodeMix', _data_type='RGBA', Factor=b.math('MULTIPLY', nz.outputs['Fac'], 0.5),
             A=(*stone, 1), B=(stone[0] * 0.8, stone[1] * 0.78, stone[2] * 0.75, 1))
    col = b.n('ShaderNodeMix', _data_type='RGBA', Factor=isw, A=st.outputs[2], B=(0.11, 0.115, 0.12, 1))
    b.link(col.outputs[2], p.inputs['Base Color'])
    b.link(b.n('ShaderNodeMix', _data_type='FLOAT', Factor=isw, A=0.0, B=1.0).outputs[0], p.inputs['Metallic'])
    b.link(b.n('ShaderNodeMix', _data_type='FLOAT', Factor=isw, A=0.62, B=0.03).outputs[0], p.inputs['Roughness'])
    # reveal: recessed windows read through a bump at the window edges
    bump = b.n('ShaderNodeBump', Strength=0.6, Distance=0.15, Height=isw)
    b.link(bump.outputs[0], p.inputs['Normal'])
    on = b.math('MULTIPLY', b.math('GREATER_THAN', rnd, 1.0 - lit), isw)
    b.set(p.inputs['Emission Color'], (1.0, 0.70, 0.42, 1))
    b.link(b.math('MULTIPLY', on, 0.2), p.inputs['Emission Strength'])
    add_haze(m, nt, b, p.outputs[0])
    return m


def mat_simple(name, color, rough=0.5, metal=0.0, haze=True, coat=0.0, emission=None, sheen=0.0, alpha=None):
    m, nt, p, b = new_mat(name)
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    if coat:
        p.inputs['Coat Weight'].default_value = coat
        p.inputs['Coat Roughness'].default_value = 0.03
    if sheen:
        p.inputs['Sheen Weight'].default_value = sheen
        p.inputs['Sheen Roughness'].default_value = 0.35
        p.inputs['Sheen Tint'].default_value = (1.0, 0.85, 0.65, 1)
    if emission:
        p.inputs['Emission Color'].default_value = (*emission[0], 1)
        p.inputs['Emission Strength'].default_value = emission[1]
    if haze:
        add_haze(m, nt, b, p.outputs[0])
    return m


def mat_window_glass(name='WindowGlass'):
    """Architectural glazing for the restaurant: a thin reflective sheet that
    shadow rays pass straight through (sunlight enters without caustic noise)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != 'OUTPUT_MATERIAL':
            nt.nodes.remove(n)
    b = NB(nt)
    lp = b.n('ShaderNodeLightPath')
    gl = b.n('ShaderNodeBsdfGlossy', Roughness=0.0, Color=(0.85, 0.85, 0.85, 1))
    tr = b.n('ShaderNodeBsdfTransparent', Color=(0.93, 0.92, 0.89, 1))
    fr = b.n('ShaderNodeFresnel', IOR=1.52)
    mixg = b.n('ShaderNodeMixShader')
    b.link(b.math('ADD', b.math('MULTIPLY', fr.outputs[0], 0.45), 0.01), mixg.inputs[0])
    b.link(tr.outputs[0], mixg.inputs[1]); b.link(gl.outputs[0], mixg.inputs[2])
    mixs = b.n('ShaderNodeMixShader')
    b.link(b.math('MAXIMUM', lp.outputs['Is Shadow Ray'], lp.outputs['Is Diffuse Ray']), mixs.inputs[0])
    b.link(mixg.outputs[0], mixs.inputs[1])
    tr2 = b.n('ShaderNodeBsdfTransparent', Color=(0.95, 0.94, 0.91, 1))
    b.link(tr2.outputs[0], mixs.inputs[2])
    b.link(mixs.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
    m.use_transparent_shadow = True if hasattr(m, 'use_transparent_shadow') else None
    return m


def mat_crystal(name='Crystal'):
    m, nt, p, b = new_mat(name)
    p.inputs['Base Color'].default_value = (1, 1, 1, 1)
    p.inputs['Roughness'].default_value = 0.0
    p.inputs['IOR'].default_value = 1.5
    p.inputs['Transmission Weight'].default_value = 1.0
    return m


def mat_emit(name, color, strength):
    m, e = C.mat_emission(name, color, strength)
    return m


# ─────────────────────────── geometry helpers ───────────────────────────
_UNIT = [None]


def _unit_cube():
    if _UNIT[0] is None:
        me = bpy.data.meshes.new('UnitCube')
        v = [(x, y, z) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)]
        f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        me.from_pydata(v, [], f)
        me.update()
        me.materials.append(None)
        _UNIT[0] = me
    return _UNIT[0]


def box(name, cx, cy, z0, sx, sy, sz, mat, bevel=0.0):
    """A box. Unbevelled boxes share one unit-cube mesh (scaled per object, material
    per object), which keeps building a 2000-object city to seconds."""
    if bevel:
        o = C.box(name, (sx, sy, sz), loc=(cx, cy, z0 + sz / 2), bevel=bevel, segments=2)
        o.data.materials.append(mat)
        return o
    o = bpy.data.objects.new(name, _unit_cube())
    bpy.context.collection.objects.link(o)
    o.location = (cx, cy, z0 + sz / 2)
    o.scale = (sx, sy, sz)
    o.material_slots[0].link = 'OBJECT'
    o.material_slots[0].material = mat
    return o


def cyl(name, cx, cy, z0, r, hgt, mat, verts=48, bevel=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=hgt, location=(cx, cy, z0 + hgt / 2))
    o = bpy.context.object
    o.name = name
    o.data.materials.append(mat)
    if bevel:
        bv = o.modifiers.new('Bevel', 'BEVEL'); bv.width = bevel; bv.segments = 3; bv.limit_method = 'ANGLE'
    for f in o.data.polygons:
        f.use_smooth = True
    return o


def lathe(name, profile, mat, verts=48, loc=(0, 0, 0)):
    """Surface of revolution from a (r, z) profile (open polyline)."""
    me = bpy.data.meshes.new(name)
    vs, fs = [], []
    n = len(profile)
    for i in range(verts):
        a = 2 * math.pi * i / verts
        for r, z in profile:
            vs.append((r * math.cos(a), r * math.sin(a), z))
    for i in range(verts):
        j = (i + 1) % verts
        for k in range(n - 1):
            fs.append((i * n + k, j * n + k, j * n + k + 1, i * n + k + 1))
    me.from_pydata(vs, [], fs)
    me.update()
    for f in me.polygons:
        f.use_smooth = True
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.data.materials.append(mat)
    return o


def instance(src, name, loc, rot=(0, 0, 0)):
    o = src.copy()
    o.name = name
    o.location = loc
    o.rotation_euler = rot
    bpy.context.collection.objects.link(o)
    return o


# ─────────────────────────── world ───────────────────────────
def build_world():
    w = bpy.data.worlds.new('Sky')
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    b = NB(nt)
    bg = nt.nodes['Background']
    # sky without its disc lights the scene; the disc is shown to camera rays only
    sky = b.n('ShaderNodeTexSky', _sky_type='MULTIPLE_SCATTERING', _sun_disc=False,
              _sun_elevation=SUN_ELEV, _sun_rotation=SUN_ROT, _altitude=120.0, _air_density=1.4, _aerosol_density=2.2)
    skyd = b.n('ShaderNodeTexSky', _sky_type='MULTIPLE_SCATTERING', _sun_disc=True, _sun_size=math.radians(1.6),
               _sun_intensity=0.35, _sun_elevation=SUN_ELEV, _sun_rotation=SUN_ROT, _altitude=120.0,
               _air_density=1.4, _aerosol_density=2.2)
    lp = b.n('ShaderNodeLightPath')
    mix = b.n('ShaderNodeMix', _data_type='RGBA', Factor=lp.outputs['Is Camera Ray'], A=sky.outputs[0], B=skyd.outputs[0])
    # warm the low sky a touch (golden-hour aerosols), keep the zenith clean
    tc = b.n('ShaderNodeTexCoord')
    sep = b.n('ShaderNodeSeparateXYZ', Vector=tc.outputs['Generated'])
    low = b.math('POWER', b.math('SUBTRACT', 1.0, b.math('MINIMUM', b.math('MAXIMUM', b.math('MULTIPLY', sep.outputs['Z'], 3.0), 0.0), 1.0)), 2.0)
    warm = b.n('ShaderNodeMix', _data_type='RGBA', _blend_type='MULTIPLY', Factor=b.math('MULTIPLY', low, 0.35),
               A=mix.outputs[2], B=(1.0, 0.72, 0.55, 1))
    # an altocumulus deck: projected onto a plane overhead, streaked along X,
    # lit rose-gold by the sun behind the camera, fading out toward the horizon
    nd = b.vmath('NORMALIZE', tc.outputs['Generated'])
    sepd = b.n('ShaderNodeSeparateXYZ', Vector=nd)
    dz = b.math('MAXIMUM', sepd.outputs['Z'], 0.015)
    cu = b.math('DIVIDE', sepd.outputs['X'], dz)
    cv = b.math('DIVIDE', sepd.outputs['Y'], dz)
    cvec = b.n('ShaderNodeCombineXYZ')
    b.link(b.math('MULTIPLY', cu, 0.55), cvec.inputs[0]); b.link(b.math('MULTIPLY', cv, 1.6), cvec.inputs[1])
    cvec.inputs[2].default_value = 3.1
    n1 = b.n('ShaderNodeTexNoise', _noise_dimensions='3D', Scale=1.15, Detail=8.0, Roughness=0.62, Distortion=0.25, Vector=cvec.outputs[0])
    n2 = b.n('ShaderNodeTexNoise', _noise_dimensions='3D', Scale=5.0, Detail=4.0, Roughness=0.5, Vector=cvec.outputs[0])
    dens = b.n('ShaderNodeMapRange', Value=n1.outputs['Fac'], **{'From Min': 0.50, 'From Max': 0.70})
    fadeh = b.n('ShaderNodeMapRange', Value=sepd.outputs['Z'], **{'From Min': 0.02, 'From Max': 0.16})
    fadez = b.n('ShaderNodeMapRange', Value=sepd.outputs['Z'], **{'From Min': 0.85, 'From Max': 0.55})
    d = b.math('MULTIPLY', b.math('MULTIPLY', dens.outputs[0], fadeh.outputs[0]), fadez.outputs[0])
    d = b.math('MULTIPLY', d, CLOUDS)
    shade = b.math('ADD', 0.45, b.math('MULTIPLY', n2.outputs['Fac'], 0.85))
    ccol = b.n('ShaderNodeMix', _data_type='RGBA', Factor=b.math('POWER', fadeh.outputs[0], 0.6),
               A=(1.0, 0.50, 0.34, 1), B=(0.82, 0.48, 0.52, 1))
    cc = b.n('ShaderNodeMix', _data_type='RGBA', _blend_type='MULTIPLY', Factor=1.0, A=ccol.outputs[2], B=(1, 1, 1, 1))
    b.link(b.math('MULTIPLY', shade, CLOUD_GAIN), cc.inputs['B'])
    fin = b.n('ShaderNodeMix', _data_type='RGBA', Factor=d, A=warm.outputs[2], B=cc.outputs[2])
    b.link(fin.outputs[2], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = SKY_GAIN
    return w


SKY_GAIN = float(A.get('sky', 0.32))
CLOUDS = float(A.get('clouds', 0.85))
CLOUD_GAIN = float(A.get('cgain', 1.7))
SUN_ROT = 0.0  # set after calibration below


def calibrate_sun_rotation():
    """The sky texture's sun azimuth: verified by rendering the disc with a camera
    aimed along SUN_DIR (it lands in the centre of frame for atan2(x, y))."""
    global SUN_ROT
    SUN_ROT = math.atan2(SUN_DIR.x, SUN_DIR.y)





def build_sun():
    ld = bpy.data.lights.new('Sun', 'SUN')
    ld.energy = SUN_ENERGY
    ld.color = SUN_COL
    ld.angle = math.radians(0.6)
    o = bpy.data.objects.new('Sun', ld)
    bpy.context.collection.objects.link(o)
    o.rotation_euler = (-SUN_DIR).to_track_quat('-Z', 'Y').to_euler()
    return o


SUN_ENERGY = float(A.get('sun', 7.0))


# ─────────────────────────── city ───────────────────────────
def ray_height_limit(x, y, half):
    """Max building height that keeps T0's restaurant in the sun: buildings inside
    the sun corridor are kept below the ray from the restaurant toward the sun."""
    p = Vector((x, y, 0))
    o = Vector((0, -T0_HALF, 0))
    d2 = Vector((SUN_DIR.x, SUN_DIR.y, 0)).normalized()
    rel = p - o
    along = rel.dot(d2)
    if along < 0:
        return 1e9
    across = abs(rel.x * d2.y - rel.y * d2.x)
    if across > 70 + half:
        return 1e9
    zray = REST_Z + 1.0 + along * math.tan(SUN_ELEV)
    return max(8.0, zray - 18.0)


def build_city():
    mats_glass = [
        mat_glass_tower('GlassA', tint=(0.26, 0.28, 0.31), frame=(0.40, 0.40, 0.40)),
        mat_glass_tower('GlassB', tint=(0.30, 0.25, 0.19), frame=(0.20, 0.14, 0.09), frame_rough=0.4, panel_w=1.8, floor_h=4.2),
        mat_glass_tower('GlassC', tint=(0.22, 0.25, 0.28), frame=(0.55, 0.55, 0.56), panel_w=3.0, floor_h=3.6, mull=0.04, band=0.30),
        mat_glass_tower('GlassD', tint=(0.32, 0.32, 0.32), frame=(0.06, 0.06, 0.065), frame_metal=0.0, frame_rough=0.5, panel_w=1.2),
    ]
    mats_stone = [
        mat_stone_tower('StoneA', stone=(0.55, 0.45, 0.34), panel_w=1.6, floor_h=3.8, win=(0.16, 0.84, 0.10, 0.92)),
        mat_stone_tower('StoneB', stone=(0.42, 0.34, 0.27), panel_w=2.4, floor_h=3.5, win=(0.15, 0.85, 0.2, 0.85)),
        mat_stone_tower('StoneC', stone=(0.60, 0.55, 0.47), panel_w=2.0, floor_h=4.0, win=(0.12, 0.88, 0.08, 0.94)),
    ]
    roofm = mat_simple('Roof', (0.07, 0.07, 0.075), 0.7)
    ground = mat_simple('Street', (0.035, 0.035, 0.04), 0.55)
    C.plane('Ground', 6000, 6000, loc=(0, 0, 0)).data.materials.append(ground)

    blocks = []
    pitch = 78.0
    for ix in range(-7, 8):
        for iy in range(-12, 12):
            cx, cy = ix * pitch, iy * pitch
            if abs(cx) < 60 and cy > -40:         # the avenue (north of T0): keep clear for the camera
                continue
            if abs(cx) < 60 and abs(cy) < 60:     # T0's plaza
                continue
            if cy > 900 or cy < -900:
                continue
            blocks.append((cx, cy))
    n = 0
    for cx, cy in blocks:
        d = math.hypot(cx, cy)
        # 1–4 buildings per block
        parts = random.choice([1, 1, 2, 2, 4])
        offs = [(0, 0)] if parts == 1 else ([(-15, 0), (15, 0)] if parts == 2 else [(-15, -15), (15, -15), (-15, 15), (15, 15)])
        for ox, oy in offs:
            fx = (52 if parts == 1 else 26) * random.uniform(0.72, 0.98)
            fy = (52 if parts < 4 else 26) * random.uniform(0.72, 0.98)
            x, y = cx + ox, cy + oy
            near = math.exp(-((d / 420.0) ** 2))
            tall = random.random()
            hgt = 25 + 60 * random.random() + near * (140 * tall ** 1.6) + (90 * tall ** 6)
            if abs(cx) < 140 and cy > 0:            # buildings lining the avenue: a canyon
                hgt = max(hgt, random.uniform(80, 190))
            hgt = min(hgt, ray_height_limit(x, y, max(fx, fy) / 2))
            if hgt < 10:
                continue
            use_glass = random.random() < 0.74
            mat = random.choice(mats_glass) if use_glass else random.choice(mats_stone)
            n += 1
            tiers = 1 if hgt < 90 else random.choice([1, 2, 3])
            z = 0.0
            sx, sy = fx, fy
            left = hgt
            for t in range(tiers):
                hseg = left if t == tiers - 1 else left * random.uniform(0.45, 0.7)
                o = box(f'B{n}_{t}', x, y, z, sx, sy, hseg, mat)
                z += hseg
                left -= hseg
                sx *= random.uniform(0.72, 0.88)
                sy *= random.uniform(0.72, 0.88)
            # rooftop plant
            if random.random() < 0.7:
                box(f'B{n}_r', x + random.uniform(-3, 3), y + random.uniform(-3, 3), z, sx * 0.45, sy * 0.4, random.uniform(2.5, 6), roofm)
    # the avenue: a stone median and two rows of warm street lamps converging on T0
    lampm = mat_emit('Lamp', (1.0, 0.58, 0.28), 9.0)
    box('Median', 0, 470, 0, 10, 860, 0.4, mat_simple('MedianStone', (0.10, 0.09, 0.085), 0.6))
    for k in range(40):
        y = 60 + k * 22.0
        for x in (-14.0, 14.0):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.45, location=(x, y, 8.5 if abs(x) > 10 else 6.0))
            bpy.context.object.data.materials.append(lampm)
    # water beyond the city to the horizon (mirrors the rose sky ahead)
    water = mat_water()
    C.plane('Water', 9000, 6000, loc=(0, -4100, 0.3)).data.materials.append(water)
    # distant far shore: low silhouettes
    far = mat_simple('FarShore', (0.10, 0.08, 0.08), 0.8)
    for i in range(70):
        x = random.uniform(-3500, 3500)
        box(f'Far{i}', x, -random.uniform(5200, 5600), 0, random.uniform(40, 160), 60, random.uniform(10, 70), far)
    print('city buildings:', n)


def mat_water():
    m, nt, p, b = new_mat('Water')
    p.inputs['Base Color'].default_value = (0.02, 0.025, 0.03, 1)
    p.inputs['Roughness'].default_value = 0.06
    p.inputs['IOR'].default_value = 1.33
    geo = b.n('ShaderNodeNewGeometry')
    mp = b.n('ShaderNodeMapping', Vector=geo.outputs['Position'])
    mp.inputs['Scale'].default_value = (0.02, 0.08, 1)
    nz = b.n('ShaderNodeTexNoise', Scale=6.0, Detail=6.0, Vector=mp.outputs[0])
    bump = b.n('ShaderNodeBump', Strength=0.25, Height=nz.outputs['Fac'])
    b.link(bump.outputs[0], p.inputs['Normal'])
    add_haze(m, nt, b, p.outputs[0], L=2600)
    return m


# ─────────────────────────── T0: the restaurant tower ───────────────────────────
def build_t0():
    hw = T0_HALF
    top = 236.0
    glass = mat_glass_tower('T0Glass', tint=(0.24, 0.22, 0.20), frame=(0.36, 0.27, 0.17), frame_metal=1.0, frame_rough=0.28,
                            panel_w=1.5, floor_h=4.0, mull=0.05, band=0.14, lit=0.0)
    bronze = mat_simple('T0Bronze', (0.42, 0.29, 0.17), 0.26, 1.0)
    dark = mat_simple('T0Dark', (0.03, 0.03, 0.032), 0.4)
    # shaft below and above the restaurant
    box('T0_low', 0, 0, 0, hw * 2, hw * 2, REST_Z - 0.95, glass)
    box('T0_slab', 0, 0, REST_Z - 0.95, hw * 2 + 1.2, hw * 2 + 1.2, 0.6, bronze)        # floor slab edge, read from outside
    box('T0_slab2', 0, 0, REST_Z + REST_H, hw * 2 + 1.2, hw * 2 + 1.2, 0.9, bronze)
    box('T0_high', 0, 0, REST_Z + REST_H + 0.9, hw * 2, hw * 2, top - (REST_Z + REST_H + 0.9), glass)
    # crown
    box('T0_crown', 0, 0, top, hw * 1.6, hw * 1.6, 14, glass)
    box('T0_crown2', 0, 0, top + 14, hw * 1.0, hw * 1.0, 10, bronze)
    # vertical bronze fins on every face (the tower's signature), interrupted at the restaurant
    for side in range(4):
        for k in range(-7, 8):
            t = k * (hw * 2 / 15.0)
            for z0, z1 in ((0, REST_Z - 0.95), (REST_Z + REST_H + 0.9, top)):
                if side == 0:
                    box(f'T0_fin{side}_{k}_{z0:.0f}', t, -hw - 0.45, z0, 0.22, 0.9, z1 - z0, bronze)
                elif side == 1:
                    box(f'T0_fin{side}_{k}_{z0:.0f}', t, hw + 0.45, z0, 0.22, 0.9, z1 - z0, bronze)
                elif side == 2:
                    box(f'T0_fin{side}_{k}_{z0:.0f}', -hw - 0.45, t, z0, 0.9, 0.22, z1 - z0, bronze)
                else:
                    box(f'T0_fin{side}_{k}_{z0:.0f}', hw + 0.45, t, z0, 0.9, 0.22, z1 - z0, bronze)
    # plaza
    box('Plaza', 0, -40, 0, 120, 60, 0.4, mat_simple('PlazaStone', (0.30, 0.27, 0.24), 0.35))
    build_restaurant(dark, bronze)


def build_restaurant(dark, bronze):
    hw = T0_HALF
    z0 = REST_Z
    floor_m = mat_simple('RestFloor', (0.035, 0.03, 0.027), 0.36, coat=0.2)
    ceil_m = mat_simple('RestCeil', (0.05, 0.04, 0.032), 0.6)
    walnut = mat_walnut()
    linen = mat_simple('Linen', (0.80, 0.77, 0.71), 0.75, sheen=0.4)
    velvet = mat_simple('Velvet', (0.11, 0.17, 0.12), 0.8, sheen=1.0)       # deep emerald velvet
    leather = mat_simple('Leather', (0.25, 0.11, 0.05), 0.45, coat=0.3)
    brass = mat_simple('Brass', (0.80, 0.62, 0.36), 0.18, 1.0)
    porcelain = mat_simple('Porcelain', (0.86, 0.85, 0.82), 0.12, coat=1.0)
    crystal = mat_crystal()
    flame = mat_emit('Flame', (1.0, 0.55, 0.20), 60.0)
    globe = mat_emit('Globe', (1.0, 0.62, 0.32), 14.0)
    wglass = mat_window_glass()
    MULL[0] = mat_simple('Mullion', (0.10, 0.075, 0.05), 0.45, 1.0, haze=False)

    # room shell (inside T0, which is hollow at this level: the shaft boxes stop at the slabs)
    box('R_floor', 0, 0, z0 - 0.35, hw * 2, hw * 2, 0.35, floor_m)
    box('R_ceil', 0, 0, z0 + REST_H - 0.05, hw * 2, hw * 2, 0.05, ceil_m)
    gn = C.plane('R_glass_n', hw * 2, REST_H, loc=(0, hw, z0 + REST_H / 2), rot=(math.pi / 2, 0, 0))
    gn.data.materials.append(wglass)
    for k in range(-7, 8):
        box(f'R_mulln{k}', k * 3.0, hw - 0.12, z0, 0.09, 0.28, REST_H, bronze)
    box('R_left', -hw + 0.2, 0, z0, 0.4, hw * 2, REST_H, walnut)
    box('R_right', hw - 0.2, 0, z0, 0.4, hw * 2, REST_H, walnut)
    # glazing on the south face, with slim bronze mullions every 3 m and a transom
    g = C.plane('R_glass', hw * 2, REST_H, loc=(0, -hw, z0 + REST_H / 2), rot=(math.pi / 2, 0, 0))
    g.data.materials.append(wglass)
    for k in range(-7, 8):
        box(f'R_mull{k}', k * 3.0, -hw + 0.12, z0, 0.06, 0.28, REST_H, MULL[0])
    box('R_transom', 0, -hw + 0.12, z0 + 4.2, hw * 2, 0.28, 0.08, bronze)
    # glazing on the other sides too (the room is a glass box seen from the avenue)
    for sx in (-1, 1):
        g2 = C.plane(f'R_glass_s{sx}', hw * 2, REST_H, loc=(sx * hw, 0, z0 + REST_H / 2), rot=(math.pi / 2, 0, math.pi / 2))
        g2.data.materials.append(wglass)

    # tables along the window, a second row behind
    random.seed(11)
    plate_src = lathe('PlateSrc', [(0.0, 0.0), (0.10, 0.0), (0.125, 0.012), (0.14, 0.018), (0.139, 0.02), (0.12, 0.014), (0.0, 0.01)], porcelain)
    wine_src = lathe('WineSrc', [(0.0, 0.0), (0.038, 0.0), (0.040, 0.003), (0.006, 0.008), (0.004, 0.09), (0.012, 0.1), (0.040, 0.14),
                                  (0.045, 0.18), (0.037, 0.225), (0.035, 0.226)], crystal, verts=40)
    flute_src = lathe('FluteSrc', [(0.0, 0.0), (0.033, 0.0), (0.034, 0.003), (0.005, 0.008), (0.004, 0.10), (0.012, 0.11), (0.026, 0.16),
                                    (0.029, 0.24), (0.028, 0.245)], crystal, verts=40)
    holder_src = lathe('HolderSrc', [(0.0, 0.0), (0.03, 0.0), (0.034, 0.05), (0.03, 0.08), (0.028, 0.081)], crystal, verts=32)
    for s in (plate_src, wine_src, flute_src, holder_src):
        s.location = (0, 0, -1000)
    TABLES.clear()
    for row, (y, xs) in enumerate(((-hw + 2.5, [-17.5 + 4.6 * i for i in range(9)]), (-hw + 6.3, [-15.2 + 4.6 * i for i in range(8)]))):
        for i, x in enumerate(xs):
            TABLES.append((x, y))
            ttop = z0 + 0.76
            cyl(f'T{row}{i}_cloth', x, y, ttop - 0.28, 0.56, 0.28, linen, bevel=0.03)
            cyl(f'T{row}{i}_base', x, y, z0, 0.22, 0.04, brass)
            cyl(f'T{row}{i}_leg', x, y, z0, 0.04, ttop - 0.28, brass)
            # two covers per table, facing each other across the window axis
            for s in (-1, 1):
                ang = math.radians(90 + random.uniform(-8, 8)) if s > 0 else math.radians(-90 + random.uniform(-8, 8))
                px, py = x + 0.30 * math.cos(ang) * 0, y + 0.30 * s
                instance(plate_src, f'T{row}{i}_plate{s}', (px, py, ttop))
                instance(wine_src, f'T{row}{i}_wine{s}', (px + 0.17, py - 0.12 * s, ttop))
                if random.random() < 0.6:
                    instance(flute_src, f'T{row}{i}_flute{s}', (px + 0.26, py - 0.02 * s, ttop))
                chair(f'T{row}{i}_ch{s}', x, y + s * 0.78, z0, 0 if s > 0 else math.pi, velvet if row == 0 else leather, brass)
            # candle in a crystal holder
            instance(holder_src, f'T{row}{i}_holder', (x - 0.08, y, ttop))
            cyl(f'T{row}{i}_wax', x - 0.08, y, ttop + 0.004, 0.022, 0.05, mat_simple('Wax', (0.9, 0.85, 0.75), 0.4, haze=False) if i == 0 and row == 0 else WAX[0])
            fl = bpy.data.objects.new(f'T{row}{i}_flame', None)
            sph = cyl(f'T{row}{i}_fl', x - 0.08, y, ttop + 0.058, 0.004, 0.018, flame, verts=12)
            pl = bpy.data.lights.new(f'T{row}{i}_cl', 'POINT'); pl.energy = 2.2; pl.color = (1.0, 0.55, 0.25); pl.shadow_soft_size = 0.01
            po = bpy.data.objects.new(f'T{row}{i}_cl', pl); bpy.context.collection.objects.link(po); po.location = (x - 0.08, y, ttop + 0.075)
            # pendant over each table
            pendant(f'T{row}{i}_pend', x, y, z0 + REST_H, z0 + 2.15, brass, globe)
    # a backlit wine wall closes the far end of the room
    shelf_glow = mat_emit('ShelfGlow', (1.0, 0.66, 0.36), 3.5)
    bottle = mat_simple('Bottle', (0.03, 0.05, 0.03), 0.08, coat=1.0, haze=False)
    for j in range(5):
        zz = z0 + 0.9 + j * 0.9
        box(f'Shelf{j}', hw - 0.55, -6, zz, 0.5, 26, 0.04, brass)
        box(f'ShelfL{j}', hw - 0.42, -6, zz + 0.05, 0.03, 26, 0.03, shelf_glow)
        for q in range(70):
            yq = -18.6 + q * 0.37 + random.uniform(-0.05, 0.05)
            if random.random() < 0.85:
                cyl(f'Bt{j}_{q}', hw - 0.6 + random.uniform(-0.06, 0.06), yq, zz + 0.04, 0.038, random.uniform(0.30, 0.34), bottle, verts=10)
    # columns (walnut-clad) on the window grid, set in from the glass
    for k in (-3, 0, 3):
        box(f'Col{k}', k * 6.0 - 1.5 + 0.0, -hw + 8.6, z0, 0.9, 0.9, REST_H, walnut, bevel=0.02)


TABLES = []
MULL = [None]
WAX = [None]
WIPE = [None]


def mat_walnut():
    m, nt, p, b = new_mat('Walnut')
    geo = b.n('ShaderNodeNewGeometry')
    mp = b.n('ShaderNodeMapping', Vector=geo.outputs['Position'])
    mp.inputs['Scale'].default_value = (1.0, 1.0, 0.08)
    wave = b.n('ShaderNodeTexWave', Scale=1.4, Distortion=6.0, Detail=3.0, Vector=mp.outputs[0])
    ramp = b.n('ShaderNodeMix', _data_type='RGBA', Factor=wave.outputs['Fac'], A=(0.055, 0.03, 0.017, 1), B=(0.13, 0.075, 0.042, 1))
    b.link(ramp.outputs[2], p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 0.32
    p.inputs['Coat Weight'].default_value = 0.6
    p.inputs['Coat Roughness'].default_value = 0.08
    return m


def chair(name, x, y, z0, rot, upholstery, brass):
    seat = C.box(name + '_seat', (0.5, 0.48, 0.1), loc=(0, 0, 0.47), bevel=0.04, segments=3)
    back = C.box(name + '_back', (0.5, 0.09, 0.42), loc=(0, 0.22, 0.74), bevel=0.04, segments=3)
    for o in (seat, back):
        o.data.materials.append(upholstery)
    legs = []
    for lx in (-0.21, 0.21):
        for ly in (-0.19, 0.19):
            legs.append(C.box(name + f'_leg{lx}{ly}', (0.025, 0.025, 0.43), loc=(lx, ly, 0.215)))
            legs[-1].data.materials.append(brass)
    e = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(e)
    for o in [seat, back] + legs:
        o.parent = e
    e.location = (x, y, z0)
    e.rotation_euler = (0, 0, rot)


def pendant(name, x, y, zc, zb, brass, globe):
    cyl(name + '_rod', x, y, zb + 0.25, 0.006, zc - zb - 0.25, brass, verts=8)
    shade = lathe(name + '_shade', [(0.0, 0.32), (0.05, 0.31), (0.16, 0.24), (0.22, 0.12), (0.24, 0.02), (0.238, 0.0)], brass, loc=(x, y, zb))
    g = cyl(name + '_globe', x, y, zb + 0.02, 0.06, 0.06, globe, verts=24)
    pl = bpy.data.lights.new(name + '_l', 'POINT')
    pl.energy = 40.0
    pl.color = (1.0, 0.60, 0.30)
    pl.shadow_soft_size = 0.05
    po = bpy.data.objects.new(name + '_l', pl)
    bpy.context.collection.objects.link(po)
    po.location = (x, y, zb + 0.02)


# ─────────────────────────── cameras ───────────────────────────
def cam_s01():
    """A crane up the avenue: the camera stays level (verticals parallel, as in
    architectural photography) and frames upward with lens shift."""
    cam = C.camera(sc, 'CamS01', lens=24.0)
    cam.data.clip_end = 12000
    f0, f1 = 0, 123
    p0, p1 = Vector((15.0, 380.0, 70.0)), Vector((4.0, 250.0, 101.0))
    for f in range(f0, f1 + 1):
        t = (f / FPS) / 4.0
        s = 0.55 * t + 0.45 * (C.ease_in_out_cubic(t) if t < 1 else 1 + (t - 1) * 1.6)
        pos = p0.lerp(p1, s) if s <= 1 else p1 + (p1 - p0).normalized() * (s - 1) * 60
        cam.location = pos
        tgt = Vector((0.0, 0.0, pos.z))
        C.look_at(cam, tgt)
        cam.data.shift_y = 0.24 + (0.13 - 0.24) * C.ease_in_out_cubic(min(t, 1.0))
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        cam.data.keyframe_insert('shift_y', frame=f)
    C.key_all_linear([cam, cam.data])
    return cam


def cam_s02():
    """One-point perspective along the window tables: the glass wall on the left,
    the sun just out of frame to the left raking across linen and crystal, the
    brass pendants receding over each table. A slow lateral dolly with a rack
    focus from the nearest glassware to the room."""
    cam = C.camera(sc, 'CamS02', lens=30.0)
    cam.data.clip_start = 0.02
    cam.data.clip_end = 12000
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = 2.2
    cam.data.dof.aperture_blades = 9
    hw = T0_HALF
    z = REST_Z + 1.24
    ys = -hw + 3.62
    x0, x1 = -14.4, -13.1           # a slow push: the set table stays the subject while focus racks out to the city
    yaw0, yaw1 = math.radians(52.0), math.radians(45.0)
    fs = list(C.frames(4.0, 9.0))
    last = fs[-1] + 3
    for f in range(fs[0], last + 1):
        t = (f / FPS - 4.0) / 5.0
        k = 0.45 * t + 0.55 * C.ease_in_out_cubic(min(t, 1.0)) if t <= 1 else 1 + (t - 1) * 0.9
        x = x0 + (x1 - x0) * k
        cam.location = (x, ys - 0.25 * k, z - 0.05 * k)
        yaw = yaw0 + (yaw1 - yaw0) * min(k, 1.05)
        look = Vector((math.sin(yaw), -math.cos(yaw), -0.16)).normalized()
        C.look_at(cam, cam.location + look * 10.0)
        fd = 1.75 + (5.6 - 1.75) * C.smoothstep(0.10, 0.50, t)
        cam.data.dof.focus_distance = fd
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        cam.data.keyframe_insert('dof.focus_distance', frame=f)
    C.key_all_linear([cam, cam.data])
    return cam


# ─────────────────────────── build & render ───────────────────────────
def main():
    calibrate_sun_rotation()
    build_world()
    build_sun()
    WAX[0] = mat_simple('Wax', (0.9, 0.85, 0.75), 0.4, haze=False)
    build_city()
    build_t0()
    C.setup_render(sc, W, H, spp=int(A.get('spp', 40)), threshold=float(A.get('thr', 0.02)), motion_blur=True, look='Medium High Contrast')
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 3
    sc.cycles.transmission_bounces = 6
    sc.cycles.transparent_max_bounces = 12
    sc.cycles.max_bounces = 8
    sc.view_settings.exposure = float(A.get('ev', 0.0 if SHOT == 'S01' else 1.3))

    if SHOT == 'S01':
        cam = cam_s01()
        fl = list(range(0, 124))
        out = 'S01'
    else:
        cam = cam_s02()
        fl = list(C.frames(4.0, 9.0))
        out = 'S02'
    sc.camera = cam
    if 'noglass' in A:
        for o in bpy.data.objects:
            if o.name.startswith('R_glass'):
                o.hide_render = True
    if 'frames' in A:
        a, b = A['frames'].split('-')
        fl = [f for f in fl if int(a) <= f <= int(b)]
    outdir = os.path.join(C.PIPE, 'work', 'render', out + A.get('suffix', ''))
    if 'test' in A:
        fl = [int(A['test'])]
        outdir = os.path.join(C.PIPE, 'work', 'test')
        os.makedirs(outdir, exist_ok=True)
        sc.frame_set(fl[0])
        sc.render.filepath = os.path.join(outdir, f'{out}_f{fl[0]:04d}{A.get("tag", "")}.png')
        import time
        if 'probe' in A:
            dg = bpy.context.evaluated_depsgraph_get()
            cm = cam.matrix_world
            for (u, v) in ((0.5, 0.2), (0.5, 0.35), (0.2, 0.3), (0.8, 0.3), (0.5, 0.6)):
                fr = cam.data.view_frame(scene=sc)
                pt = fr[2].lerp(fr[1], u) if False else None
                # frame corners: 0 top-right, 1 bottom-right, 2 bottom-left, 3 top-left
                bl, br, tl = fr[2], fr[1], fr[3]
                local = bl + (br - bl) * u + (tl - bl) * v
                d = (cm.to_quaternion() @ local).normalized()
                hit, loc, nrm, idx, ob, _ = sc.ray_cast(dg, cm.translation, d)
                print('PROBE', u, v, hit, ob.name if ob else None, tuple(round(c, 2) for c in loc))
            print('CAM', tuple(round(c, 2) for c in cm.translation))
            for start in ((-12.9, -19.5, 108.9), (-8.3, -19.5, 108.9), (0, -21.0, 108.5)):
                o = Vector(start)
                while True:
                    hit, loc, nrm, idx, ob, _ = sc.ray_cast(dg, o, SUN_DIR)
                    print('SUNRAY', start, hit, ob.name if ob else None, tuple(round(c, 1) for c in loc) if hit else None)
                    if not hit or not ob.name.startswith('R_glass'):
                        break
                    o = loc + SUN_DIR * 0.01
            return
        t = time.time()
        bpy.ops.render.render(write_still=True)
        print(f'TEST {out} frame {fl[0]} {time.time() - t:.1f}s -> {sc.render.filepath}')
        if 'save' in A:
            bpy.ops.wm.save_as_mainfile(filepath=os.path.join(outdir, f'{out}.blend'))
        return
    C.render_frames(sc, outdir, fl, tag=out)


main()
