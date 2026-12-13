"""S05 THE BRAND REVEAL, CG part (00:22.0–00:26.0).

Complete black. The AUREVIA mark, built from the exact SVG paths of the website's
Logo.tsx (viewBox 0 0 32 32) and machined in the same steel as the column of S02,
is drawn out of the dark by a moving line of silver light: first its bevelled
edges, then its faces. At 24.0 s its own line of light ignites (#3b7bff, the
logo's colour). The mark turns to face the camera and holds, frontal and still,
so the edit can resolve it into the flat logo at exactly the same place and size
(the projected viewBox is written to <out>/mark_screen.json).

Run:  python3 s05_mark.py -- out=<dir> [res=1080] [spp=48] [frames=0-96]
      (local frame 0 = master 22.0 s)
"""
import json
import math
import os
import sys

import bpy
import bmesh  # noqa: E402
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

A = C.args()
RES = int(A.get('res', '1080'))
SPP = int(A.get('spp', '48'))
OUT = A.get('out', os.path.join(C.PIPE, 'work', 'render', 'MARK'))
FR = A.get('frames', '0-96')
if '-' in FR and ',' not in FR:
    a, b = FR.split('-'); FRAMES = list(range(int(a), int(b) + 1))
else:
    FRAMES = [int(x) for x in FR.split(',')]
FPS = C.FPS
T0 = 22.0
N = 97

sc = C.reset()
W, H = RES, RES * 16 // 9
C.setup_render(sc, W, H, spp=SPP, threshold=0.02)
sc.frame_start, sc.frame_end = 0, N - 1
C.world(sc, (0, 0, 0), 0.0)

# ───────────────────────── the mark (exact SVG geometry) ─────────────────────────
S = 2.0 / 32.0            # metres per viewBox unit: the 32-unit box is 2 m
DEPTH = 0.20              # machined thickness


def svg(x, y):
    return ((x - 16.0) * S, (16.0 - y) * S)


BLADE1 = [(2.5, 30), (13.2, 2), (18, 2), (7.3, 30)]
BLADE2 = [(19.4, 9.2), (27.6, 30), (22.8, 30), (17, 15.3)]
LINE = (8.2, 20.6, 16.8, 1.6)             # x, y, w, h


def mat_steel(name, base):
    m = bpy.data.materials.new(name)
    p, nt = C._principled(m)
    p.inputs['Base Color'].default_value = (*base, 1)
    p.inputs['Metallic'].default_value = 1.0
    p.inputs['Anisotropic'].default_value = 0.25
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (420.0, 3.0, 3.0)        # machining lines run vertically
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 1.0
    nz.inputs['Detail'].default_value = 4.0
    nt.links.new(mp.outputs['Vector'], nz.inputs['Vector'])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['To Min'].default_value = 0.03
    mr.inputs['To Max'].default_value = 0.075
    nt.links.new(nz.outputs['Fac'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], p.inputs['Roughness'])
    bp = nt.nodes.new('ShaderNodeBump')
    bp.inputs['Strength'].default_value = 0.015
    bp.inputs['Distance'].default_value = 0.001
    nt.links.new(nz.outputs['Fac'], bp.inputs['Height'])
    nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    return m


STEEL1 = mat_steel('Blade1Steel', (0.78, 0.80, 0.83))
STEEL2 = mat_steel('Blade2Steel', (0.46, 0.48, 0.51))       # the second blade is the lockup's 62 % one


def prism(name, pts, mat):
    bm = bmesh.new()
    front = [bm.verts.new((*svg(x, y)[:1], -DEPTH / 2, svg(x, y)[1])) for x, y in pts]
    back = [bm.verts.new((*svg(x, y)[:1], DEPTH / 2, svg(x, y)[1])) for x, y in pts]
    n = len(pts)
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    for i in range(n):
        bm.faces.new((front[i], back[i], back[(i + 1) % n], front[(i + 1) % n]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    o.data.materials.append(mat)
    b = o.modifiers.new('Bevel', 'BEVEL')
    b.width, b.segments, b.limit_method, b.harden_normals = 0.016, 4, 'ANGLE', True
    for p in me.polygons:
        p.use_smooth = True
    return o


ROOT = bpy.data.objects.new('Mark', None)
sc.collection.objects.link(ROOT)
b1 = prism('Blade1', BLADE1, STEEL1)
b2 = prism('Blade2', BLADE2, STEEL2)
x, y, w, h = LINE
(lx0, lz0), (lx1, lz1) = svg(x, y + h), svg(x + w, y)
LINE_EM, LINE_E = C.mat_emission('LineOfLight', color=(0.0452, 0.198, 1.0), strength=0.0)   # #3b7bff, linear
bar = C.box('Line', (lx1 - lx0, 0.03, lz1 - lz0), loc=((lx0 + lx1) / 2, -DEPTH / 2 - 0.02, (lz0 + lz1) / 2))
bar.data.materials.append(LINE_EM)
for o in (b1, b2, bar):
    o.parent = ROOT

# ───────────────────────── light ─────────────────────────
SWEEP = C.area_light('Sweep', size=(0.22, 9.0), energy=0.0, color=(0.9, 0.93, 1.0),
                     loc=(-14, -10, 0.3), rot=(math.radians(90), 0, 0), spread=50.0)
SWEEP.visible_diffuse = False
RIM = C.area_light('Rim', size=(6.0, 0.25), energy=0.0, color=(0.85, 0.89, 1.0),
                   loc=(0, 2.5, 4.0), rot=(math.radians(-32), 0, 0), spread=70.0)
# Graded softbox in front of the mark, seen only in its faces: brighter at the top,
# so the frontal steel reads as a graded silver, not a flat white.
CARD = C.plane('Card', 8.0, 8.0, loc=(0, -14, 0.6), rot=(math.radians(90), 0, 0))
CARD_M, CARD_G = C.mat_gradient_emitter('CardEm', color=(0.92, 0.94, 0.98), strength=0.0, z0=-4.0, z1=4.0, power=1.8)
CARD.data.materials.append(CARD_M)
CARD.visible_camera = False
CARD.visible_diffuse = False
CARD.visible_shadow = False

# ───────────────────────── camera ─────────────────────────
CAM = C.camera(sc, 'Cam', lens=135.0)
D_END = 34.0
Z_CAM = -0.06          # mark sits slightly above frame centre


def state(lt):
    E = C.EASE_CINE
    u = E(C.clamp01((lt - 0.3) / 3.15))
    ROOT.rotation_euler = (0.0, 0.0, math.radians(C.lerp(-36.0, 0.0, u)))
    CAM.location = (0.0, -C.lerp(39.0, D_END, u), Z_CAM)
    CAM.rotation_euler = (math.radians(90), 0, 0)
    # the sweep travels on a circle round the mark, timed to cross the faces' mirror
    # direction (twice the mark's yaw) halfway through: a line of light crosses the faces
    v = C.clamp01((lt - 0.55) / 2.1)
    yaw = C.lerp(-36.0, 0.0, u)
    psi = math.radians(2 * yaw + C.lerp(-15.0, 15.0, C.ease_in_out_cubic(v) * 0.7 + v * 0.3))
    SWEEP.location = (10.0 * math.sin(psi), -10.0 * math.cos(psi), 0.3)
    SWEEP.rotation_euler = (math.radians(90), 0, psi)
    SWEEP.data.energy = 420.0 * C.smoothstep(0.5, 0.9, lt) * (1 - 0.65 * C.smoothstep(2.6, 3.1, lt))
    RIM.data.energy = 260.0 * C.smoothstep(1.0, 2.2, lt)
    CARD_G.inputs[1].default_value = 1.1 * C.smoothstep(2.8, 3.7, lt) ** 1.4
    # the line of light: ignites on the 24.0 s hit with a flash, then settles
    ig = C.clamp01((lt - 2.0) / 0.22)
    flash = math.exp(-max(0.0, lt - 2.22) * 4.0) if lt >= 2.0 else 0.0
    LINE_E.inputs['Strength'].default_value = ig ** 2 * (1.35 + 4.5 * flash)
    # ... and draws itself left to right as it ignites (hidden before, so it never shadows the faces)
    pd = max(1e-4, C.EASE_OUT(C.clamp01((lt - 1.98) / 0.34)))
    bar.scale = (pd, 1.0, 1.0)
    bar.location = (lx0 + pd * (lx1 - lx0) / 2, -DEPTH / 2 - 0.02, (lz0 + lz1) / 2)


for f in range(-1, N + 1):
    state(f / FPS)
    ROOT.keyframe_insert('rotation_euler', frame=f)
    CAM.keyframe_insert('location', frame=f)
    SWEEP.keyframe_insert('location', frame=f)
    SWEEP.keyframe_insert('rotation_euler', frame=f)
    CARD_G.inputs[1].keyframe_insert('default_value', frame=f)
    for L in (SWEEP, RIM):
        L.data.keyframe_insert('energy', frame=f)
    LINE_E.inputs['Strength'].keyframe_insert('default_value', frame=f)
    bar.keyframe_insert('scale', frame=f)
    bar.keyframe_insert('location', frame=f)
C.key_all_linear([bar, ROOT, CAM, SWEEP, SWEEP.data, RIM.data, CARD_M.node_tree, LINE_EM.node_tree])


def export_screen():
    """Projected viewBox (0,0)-(32,32) of the mark's front face at the held frame, in output px."""
    sc.frame_set(N - 1)
    bpy.context.view_layer.update()
    out = {}
    for key, (vx, vy) in {'tl': (0, 0), 'br': (32, 32)}.items():
        x_, z_ = svg(vx, vy)
        p = world_to_camera_view(sc, CAM, Vector((x_, -DEPTH / 2, z_)))
        out[key] = [p.x * W, (1 - p.y) * H]
    out['res'] = [W, H]
    out['note'] = 'Screen rect of the logo viewBox (front face of the CG mark) from local frame 82 on, when the mark is frontal and still.'
    return out


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    json.dump(export_screen(), open(os.path.join(OUT, 'mark_screen.json'), 'w'), indent=1)
    C.render_frames(sc, OUT, FRAMES, tag='MARK')
