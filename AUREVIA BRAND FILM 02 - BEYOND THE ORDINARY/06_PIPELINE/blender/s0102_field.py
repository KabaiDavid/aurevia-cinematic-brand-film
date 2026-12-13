"""S01 THE CROWD + S02 THE DIFFERENCE (00:00–00:08). One scene, three cameras.

An endless field of identical graphite columns, the digital world at its most
crowded. A silver horizon rises behind it and a line of light sweeps across
thousands of identical tops. Nothing answers it.

One column was made differently: machined in mirror-polished steel. In the dark
it only reflects the dark, so for four seconds it hides in the crowd. On the
4.0 s hit it rises out of the field, and a line of light finds only it
(S02-A, eye level with the crowd). S02-B is a macro along its machined edge: the
field is reflected in its faces, and a line of light runs across the face into
the next scene.

Cameras (cut on the beat, from timeline.json):  wide 0–4 s · low 4–6 s · macro 6–8 s

Run:  python3 s0102_field.py -- out=<dir> [res=1080] [spp=40] [frames=0-191 | frames=0,96,150]
"""
import math
import os
import sys

import bpy
import bmesh  # noqa: E402  (bmesh needs bpy loaded first)
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

A = C.args()
RES = int(A.get('res', '1080'))
SPP = int(A.get('spp', '40'))
OUT = A.get('out', os.path.join(C.PIPE, 'work', 'render', 'FIELD'))
FR = A.get('frames', '0-191')
KG = float(A.get('keygain', '1'))      # look-dev overrides
CG = float(A.get('cardgain', '1'))
KLEN = float(A.get('keylen', '40'))
ANISO = float(A.get('aniso', '0.25'))
KSPREAD = float(A.get('kspread', '180'))
KILL = set(filter(None, A.get('kill', '').split(',')))
if '-' in FR and ',' not in FR:
    a, b = FR.split('-'); FRAMES = list(range(int(a), int(b) + 1))
else:
    FRAMES = [int(x) for x in FR.split(',')]
FPS = C.FPS
N = 192

sc = C.reset()
W, H = RES, RES * 16 // 9
C.setup_render(sc, W, H, spp=SPP, threshold=0.025)
sc.cycles.glossy_bounces = 3
sc.frame_start, sc.frame_end = 0, N - 1
WORLD, WORLD_G = C.world_horizon(sc, (0.52, 0.565, 0.64), sharpness=34.0)

# ───────────────────────── materials ─────────────────────────
def mat_graphite(name='Graphite'):
    """Satin graphite, like honed basalt: identical everywhere, faintly varied."""
    m = bpy.data.materials.new(name)
    p, nt = C._principled(m)
    p.inputs['Base Color'].default_value = (0.030, 0.031, 0.034, 1)
    p.inputs['Specular IOR Level'].default_value = 0.45
    C.roughness_variation(nt, p, 0.42, 0.55, scale=0.35)
    return m


GRAPHITE = mat_graphite()
def mat_machined_steel(name='MachinedSteel'):
    """Polished steel with fine horizontal machining lines: a perfect mirror would
    vanish into its own reflections; the lines let the surface read as an object."""
    m = bpy.data.materials.new(name)
    p, nt = C._principled(m)
    p.inputs['Base Color'].default_value = (0.70, 0.72, 0.75, 1)
    p.inputs['Metallic'].default_value = 1.0
    p.inputs['Anisotropic'].default_value = ANISO
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (3.0, 3.0, 420.0)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 1.0
    nz.inputs['Detail'].default_value = 4.0
    nt.links.new(mp.outputs['Vector'], nz.inputs['Vector'])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['To Min'].default_value = 0.012
    mr.inputs['To Max'].default_value = 0.034
    nt.links.new(nz.outputs['Fac'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], p.inputs['Roughness'])
    bp = nt.nodes.new('ShaderNodeBump')
    bp.inputs['Strength'].default_value = 0.018
    bp.inputs['Distance'].default_value = 0.002
    nt.links.new(nz.outputs['Fac'], bp.inputs['Height'])
    nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    return m


STEEL = mat_machined_steel()
FLOOR = bpy.data.materials.new('WetStone')
p, nt = C._principled(FLOOR)
p.inputs['Base Color'].default_value = (0.006, 0.0063, 0.007, 1)
p.inputs['Specular IOR Level'].default_value = 0.5
C.roughness_variation(nt, p, 0.14, 0.24, scale=0.08)

# ───────────────────────── the field ─────────────────────────
PITCH, FOOT, HGT = 1.5, 0.9, 2.4
HERO_IJ = (0, 20)
HERO_XY = (HERO_IJ[0] * PITCH, HERO_IJ[1] * PITCH)          # (0, 30)

bm = bmesh.new()
half = FOOT / 2
for i in range(-30, 31):
    for j in range(-6, 104):
        if (i, j) == HERO_IJ:
            continue
        x, y = i * PITCH, j * PITCH
        vs = [bm.verts.new((x + sx * half, y + sy * half, z)) for z in (0.0, HGT) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        bm.faces.new((vs[0], vs[3], vs[2], vs[1]))       # bottom
        bm.faces.new((vs[4], vs[5], vs[6], vs[7]))       # top
        for k in range(4):
            a0, a1 = vs[k], vs[(k + 1) % 4]
            bm.faces.new((a0, a1, vs[4 + (k + 1) % 4], vs[4 + k]))
me = bpy.data.meshes.new('Field')
bm.to_mesh(me)
bm.free()
field = bpy.data.objects.new('Field', me)
sc.collection.objects.link(field)
field.data.materials.append(GRAPHITE)
bv = field.modifiers.new('Bevel', 'BEVEL')
bv.width, bv.segments, bv.limit_method = 0.022, 2, 'ANGLE'

floor = C.plane('Floor', 600, 600, loc=(0, 120, 0))
floor.data.materials.append(FLOOR)

# the one that was made differently
HERO_LEN = 7.6
hero = C.box('Hero', (FOOT, FOOT, HERO_LEN), bevel=0.055, segments=5)
hero.data.materials.append(STEEL)
for poly in hero.data.polygons:
    poly.use_smooth = True
hero.modifiers['Bevel'].harden_normals = True
Z_LOW = HGT - HERO_LEN / 2                 # flush with the crowd
Z_HIGH = Z_LOW + 4.9                        # rises to ~3x their height

# ───────────────────────── light ─────────────────────────
# A long line of light high above the field, travelling away from the camera.
SWEEP = C.area_light('Sweep', size=(140, 0.35), energy=0.0, color=(0.86, 0.9, 1.0),
                     loc=(0, -4, 15), rot=(0, 0, 0), spread=24.0)
SWEEP.visible_glossy = False
# Key strip for the hero: tall, narrow, behind the camera, sliding sideways. On
# graphite it is a faint wash; in the steel it is a sharp line of light.
STRIP = C.area_light('Strip', size=(0.45, 16), energy=0.0, color=(0.9, 0.93, 1.0),
                     loc=(-8, 22.5, 3.5), rot=(math.radians(90), 0, 0), spread=60.0)
# Large soft card that brightens the steel face at the end of S02-B (seen only in reflection).
CARD = C.area_light('Card', size=(5.0, 8.0), energy=0.0, color=(0.92, 0.94, 1.0),
                    loc=(2.6, 25.2, 4.9), rot=(math.radians(90), 0, math.radians(-25)), spread=120.0)
# Rim from far behind the hero, gives its edges a silver outline against the sky.
RIM = C.area_light('Rim', size=(0.3, 10), energy=0.0, color=(0.82, 0.87, 0.98),
                   loc=(3.0, 40.0, 5.0), rot=(math.radians(90), 0, math.radians(180)), spread=50.0)
# Key strips that only the steel can see (diffuse-invisible): the light finds only it.
KEY_L = C.area_light('KeyL', size=(0.16, KLEN), energy=0.0, color=(0.9, 0.93, 1.0),
                     loc=(-3.2, 18.5, 4.0), rot=(math.radians(90), 0, 0), spread=KSPREAD)
KEY_R = C.area_light('KeyR', size=(0.3, KLEN), energy=0.0, color=(0.9, 0.93, 1.0),
                     loc=(9.0, 24.0, 4.0), rot=(math.radians(90), 0, math.radians(58)), spread=KSPREAD)
for L in (KEY_L, KEY_R, STRIP):
    L.visible_diffuse = False
FILL = C.area_light('Fill', size=(80, 80), energy=0.0, color=(0.8, 0.85, 0.95), loc=(0, 40, 30), spread=180.0)
FILL.visible_glossy = False
for L in (CARD, RIM):
    L.visible_diffuse = True


# ───────────────────────── cameras ─────────────────────────
def cam(name, lens):
    c = C.camera(sc, name, lens=lens)
    c.data.dof.use_dof = False
    return c


CAM_WIDE = cam('Wide', 33.0)
CAM_LOW = cam('Low', 42.0)
CAM_MACRO = cam('Macro', 55.0)
CAM_MACRO.data.dof.use_dof = True
CAM_MACRO.data.dof.aperture_fstop = 4.0

E = C.EASE_CINE
S = C.smoothstep


def place(c, pos, target, roll=0.0):
    c.location = Vector(pos)
    C.look_at(c, target, roll)


def state(t):
    # wide: slow forward dolly with a slight descent, horizon in the upper third
    u = C.clamp01(t / 4.2)
    place(CAM_WIDE, (0.0, C.lerp(-7.5, -3.8, u), C.lerp(5.2, 4.7, u)), (0.0, 44.0, C.lerp(0.9, 1.0, u)))
    # low: eye level with the crowd, pushing in as the steel column rises
    u = C.clamp01((t - 3.8) / 2.4)
    uu = C.ease_in_out_cubic(u) * 0.35 + u * 0.65
    place(CAM_LOW, (C.lerp(1.9, 1.2, uu), C.lerp(22.0, 24.0, uu), C.lerp(2.62, 2.85, uu)),
          (0.0, 30.0, C.lerp(3.0, 5.0, uu)))
    # macro: along the machined edge, arcing toward the face until it fills the frame
    u = C.clamp01((t - 5.8) / 2.4)
    ue = C.ease_in_out_cubic(u) * 0.55 + u * 0.45
    ang = math.radians(C.lerp(-152.0, -112.0, ue))           # around the column, from its left side toward its face
    rad = C.lerp(2.3, 1.25, ue)
    cx, cy = HERO_XY[0] + rad * math.cos(ang), HERO_XY[1] + rad * math.sin(ang)
    tgt = Vector((C.lerp(-0.47, -0.05, ue), HERO_XY[1] - 0.47, C.lerp(4.55, 4.9, ue)))
    place(CAM_MACRO, (cx, cy, C.lerp(4.35, 4.95, ue)), tgt)
    CAM_MACRO.data.dof.focus_distance = (CAM_MACRO.location - tgt).length
    # hero column: flush with the crowd until the hit, then rises (website's cinematic ease)
    hz = C.lerp(Z_LOW, Z_HIGH, E(C.clamp01((t - 4.0) / 3.0)))
    hero.location = (HERO_XY[0], HERO_XY[1], hz)
    # horizon: emerges from black
    WORLD_G.inputs[1].default_value = 2.6 * C.ease_out_cubic(C.clamp01((t - 0.25) / 2.6)) ** 1.6
    FILL.data.energy = 9000.0 * C.smoothstep(0.4, 2.8, t) * (1 - 0.8 * C.smoothstep(3.9, 4.1, t))
    # sweep 1: across the crowd, 0.6–3.9 s; sweep 2 (S02-A) passes over the hero at ~4.8 s
    if t < 4.0:
        v = C.clamp01((t - 0.6) / 3.3)
        SWEEP.location = (0, C.lerp(3.0, 70.0, C.ease_in_out_cubic(v) * 0.6 + v * 0.4), 15.0)
        SWEEP.data.energy = 18000.0 * S(0.6, 1.2, t) * (1 - 0.6 * S(3.0, 3.9, t))
    else:
        v = C.clamp01((t - 4.0) / 2.0)
        SWEEP.location = (0, C.lerp(18.0, 42.0, v), 15.0)
        SWEEP.data.energy = 5000.0 * S(4.0, 4.3, t)
    # strip: slides across behind the low camera, then across the face in the macro
    if t < 6.0:
        v = C.clamp01((t - 4.25) / 1.7)
        STRIP.location = (C.lerp(-9.0, 7.0, C.ease_in_out_cubic(v)), 20.0, 3.6)
        STRIP.data.energy = KG * 39.0 * S(4.2, 4.5, t)
    else:
        v = C.clamp01((t - 6.0) / 1.9)
        STRIP.location = (C.lerp(-5.5, 3.5, C.ease_in_out_cubic(v)), 26.2, 3.6)
        STRIP.data.energy = KG * 23.0
    CARD.data.energy = CG * 520.0 * S(7.45, 7.95, t) ** 1.5
    RIM.data.energy = 900.0 * S(4.0, 5.0, t)
    KEY_L.data.energy = KG * 25.0 * S(4.15, 4.9, t)
    KEY_R.data.energy = KG * 39.0 * S(4.4, 5.4, t)
    KEY_L.location = (C.lerp(-3.4, -2.2, C.clamp01((t - 4.0) / 4.0)), 18.5, 4.0)
    for L in (SWEEP, STRIP, CARD, RIM, FILL, KEY_L, KEY_R):     # look-dev: kill=Rim,Card,...
        if L.name in KILL:
            L.data.energy = 0.0


def camera_for(t):
    return CAM_WIDE if t < 4.0 else CAM_LOW if t < 6.0 else CAM_MACRO


animated = [CAM_WIDE, CAM_LOW, CAM_MACRO, hero, SWEEP, STRIP]
for f in range(-1, N + 1):
    t = f / FPS
    state(t)
    for c in (CAM_WIDE, CAM_LOW, CAM_MACRO):
        c.keyframe_insert('location', frame=f)
        c.keyframe_insert('rotation_euler', frame=f)
    CAM_MACRO.data.keyframe_insert('dof.focus_distance', frame=f)
    hero.keyframe_insert('location', frame=f)
    for L in (SWEEP, STRIP):
        L.keyframe_insert('location', frame=f)
    KEY_L.keyframe_insert('location', frame=f)
    for L in (SWEEP, STRIP, CARD, RIM, FILL, KEY_L, KEY_R):
        L.data.keyframe_insert('energy', frame=f)
    WORLD_G.inputs[1].keyframe_insert('default_value', frame=f)
C.key_all_linear([CAM_WIDE, CAM_LOW, CAM_MACRO, CAM_MACRO.data, hero, SWEEP, STRIP,
                  SWEEP.data, STRIP.data, CARD.data, RIM.data, FILL.data, KEY_L, KEY_L.data, KEY_R.data, WORLD.node_tree])

if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    import time
    log = open(os.path.join(OUT, '_render.log'), 'a')
    t_all = time.time()
    for i, f in enumerate(FRAMES):
        path = os.path.join(OUT, f'f{f:04d}.png')
        if os.path.exists(path) and os.path.getsize(path) > 0:
            continue
        sc.camera = camera_for(f / FPS)
        sc.frame_set(f)
        sc.render.filepath = path + '.tmp.png'
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        os.replace(path + '.tmp.png', path)
        msg = f'FIELD frame {f} ({i + 1}/{len(FRAMES)}) {time.time() - t0:.1f}s total {time.time() - t_all:.0f}s'
        print(msg, flush=True)
        log.write(msg + '\n'); log.flush()
