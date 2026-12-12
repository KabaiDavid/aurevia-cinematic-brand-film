"""S04-A THE IMPACT · THE NAVE (00:16–00:20, 96 frames).

A nave of A-shaped arches. Each arch is two obsidian blades that lean together at
the mark's own angle (20.9°) and never touch: the gap at the apex is a skylight,
and a narrow silver beam falls through every one of them. The floor is a black
liquid mirror; the end of the nave glows. The camera glides fast and low.

Run:  python3 s04a_nave.py -- out=<dir> [res=1080] [spp=24] [frames=0-95 | frames=0,48,95]
"""
import math
import os
import sys

import bpy
import bmesh  # noqa: E402  (bmesh is importable only after bpy)
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

A = C.args()
RES = int(A.get('res', '1080'))
SPP = int(A.get('spp', '24'))
OUT = A.get('out', os.path.join(C.PIPE, 'work', 'render', 'S04A'))
FR = A.get('frames', '0-95')
if '-' in FR and ',' not in FR:
    a, b = FR.split('-'); FRAMES = list(range(int(a), int(b) + 1))
else:
    FRAMES = [int(x) for x in FR.split(',')]
NF = 96

sc = C.reset()
W, H = (RES, RES * 16 // 9)
C.setup_render(sc, W, H, spp=SPP)
sc.frame_start, sc.frame_end = 0, NF - 1
WORLD, WORLD_G = C.world_horizon(sc, (0.50, 0.55, 0.64), sharpness=8.0)
WORLD_G.inputs[1].default_value = 0.045

# ───────────────────────── materials ─────────────────────────
OBS = C.mat_obsidian_coat('NaveObsidian', base_rough=0.18, coat_rough=0.014, variation=False)
CHROME = C.mat_chrome('NaveChrome', base=(0.92, 0.93, 0.95), rough=0.035)
SATIN = C.mat_obsidian_coat('NaveSatin', base_rough=0.38, coat_rough=0.10, variation=False)   # faces toward / away from camera
END, END_G = C.mat_soft_emitter('EndGlow', (0.80, 0.85, 0.95), 0.0, px=0.9, py=0.7, bias_top=2.2)
BEAM, BEAM_G = C.mat_beam('Beam', (0.86, 0.90, 1.0), 0.0, falloff=2.2)

FLOOR = bpy.data.materials.new('MirrorFloor')
FLOOR.use_nodes = True
fp = FLOOR.node_tree.nodes['Principled BSDF']
fp.inputs['Base Color'].default_value = (0.022, 0.023, 0.026, 1)
fp.inputs['Metallic'].default_value = 1.0
C.roughness_variation(FLOOR.node_tree, fp, 0.016, 0.034, scale=0.035, detail=1.5)

# ───────────────────────── geometry ─────────────────────────
LEAN = math.atan(10.7 / 28.0)        # the mark's blade angle (SVG: 10.7 across, 28 up)
TAN = math.tan(LEAN)
XB = 10.0                            # inner foot of each blade, from the axis (m)
GAP = 0.9                            # skylight: the blades never touch
LEG_W = 2.4                          # horizontal width of a blade
DEPTH = 1.6                          # blade thickness along the nave
HT = (XB - GAP / 2) / TAN            # apex height (~24.9 m)
SPACING = 9.0
N_ARCH = 26


def prism(name, pts, y0, y1, mats):
    """Extrude a polygon given in the XZ plane (counter-clockwise seen from −Y)."""
    me = bpy.data.meshes.new(name)
    n = len(pts)
    verts = [(x, y0, z) for x, z in pts] + [(x, y1, z) for x, z in pts]
    faces = [list(range(n)), list(range(2 * n - 1, n - 1, -1))]
    faces += [[i, n + i, n + (i + 1) % n, (i + 1) % n] for i in range(n)]
    me.from_pydata(verts, [], faces)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    for m in mats:
        o.data.materials.append(m)
    C.assign_by_normal(o, [((0, -1, 0), 0.9, 2), ((0, 1, 0), 0.9, 2)], default=0)
    bv = o.modifiers.new('Bevel', 'BEVEL')
    bv.width = 0.035
    bv.segments = 3
    bv.limit_method = 'ANGLE'
    bv.material = 1
    return o


def ccw(pts):
    s = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    return pts if s > 0 else pts[::-1]


for k in range(N_ARCH):
    y = k * SPACING
    for side in (-1, 1):
        inner_foot, inner_top = side * XB, side * GAP / 2
        outer_foot, outer_top = side * (XB + LEG_W), side * (GAP / 2 + LEG_W)
        pts = ccw([(inner_foot, 0.0), (outer_foot, 0.0), (outer_top, HT), (inner_top, HT)])
        prism(f'Arch{k:02d}{"L" if side < 0 else "R"}', pts, y - DEPTH / 2, y + DEPTH / 2, [OBS, CHROME, SATIN])

floor = C.plane('Floor', 1200, 1200, (0, 0, 0))
floor.data.materials.append(FLOOR)

# the glowing end of the nave (brightest at the horizon; plane flipped so v=0 is the top)
end = C.plane('End', 110, 60, (0, N_ARCH * SPACING + 40, 30), (math.radians(90), math.radians(180), 0))
end.data.materials.append(END)

# skylight beams: one through every apex, all parallel (one sun), landing right of the axis
SUN_DIR = Vector((0.27, 0.0, -0.963)).normalized()
for k in range(N_ARCH):
    y = k * SPACING
    top = Vector((0.0, y, HT + 2.0))
    t_floor = top.z / -SUN_DIR.z
    bot = top + SUN_DIR * t_floor
    perp = Vector((-SUN_DIR.z, 0.0, SUN_DIR.x)).normalized()
    w0, w1 = GAP * 0.55, GAP * 1.25
    verts = [top - perp * w0, top + perp * w0, bot + perp * w1, bot - perp * w1]
    me = bpy.data.meshes.new(f'Beam{k:02d}')
    me.from_pydata([tuple(v) for v in verts], [], [[0, 1, 2, 3]])
    uv = me.uv_layers.new(name='UVMap')
    for li, (u, v) in zip(range(4), [(0, 1), (1, 1), (1, 0), (0, 0)]):
        uv.data[li].uv = (u, v)
    o = bpy.data.objects.new(f'Beam{k:02d}', me)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(BEAM)
    o.visible_shadow = False
    o.visible_diffuse = False
    o.visible_glossy = True

sun_d = bpy.data.lights.new('Sun', 'SUN')
sun_d.energy = 1.6
sun_d.angle = math.radians(0.6)
sun_d.color = (0.92, 0.95, 1.0)
sun = bpy.data.objects.new('Sun', sun_d)
bpy.context.collection.objects.link(sun)
sun.rotation_euler = Vector((0, 0, -1)).rotation_difference(SUN_DIR).to_euler()

# ───────────────────────── camera ─────────────────────────
cam = C.camera(sc, 'Cam', lens=24.0)
cam.rotation_euler = (math.radians(90), 0, 0)
FPS = C.FPS
for f in range(NF + 2):
    t = f / FPS                                   # 0..4 s (film 16..20)
    u = t / 4.0
    y = -12.0 + 13.5 * t - 0.35 * t * t           # ~13 m/s, easing a touch
    x = C.lerp(-0.55, 0.40, C.EASE_IN_OUT(u))     # slow lateral drift for parallax
    z = 1.05 + 0.25 * C.smoothstep(0.0, 4.0, t)
    cam.location = (x, y, z)
    cam.rotation_euler = (math.radians(90), math.radians(-0.6 + 1.0 * u), 0)   # a breath of roll
    cam.data.shift_y = 0.13
    cam.keyframe_insert('location', frame=f)
    cam.keyframe_insert('rotation_euler', frame=f)
    cam.data.keyframe_insert('shift_y', frame=f)
    # the end glow and the beams breathe up with the score's crescendo
    END_G.inputs[1].default_value = 2.2 * (0.80 + 0.20 * C.smoothstep(0.0, 4.0, t))
    END_G.inputs[1].keyframe_insert('default_value', frame=f)
    BEAM_G.inputs[1].default_value = 0.9 * (0.70 + 0.30 * C.smoothstep(0.3, 3.6, t))
    BEAM_G.inputs[1].keyframe_insert('default_value', frame=f)

C.key_all_linear([cam, cam.data, END.node_tree, BEAM.node_tree])

if 'norender' not in A:
    C.render_frames(sc, OUT, FRAMES, tag='S04A')
