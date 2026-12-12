"""S04-B THE IMPACT · THE MARK (00:20–00:24, 96 frames).

The AUREVIA mark built as architecture. The two blades and the crossbar are the
exact polygons of the logo SVG (viewBox 0 0 32 32, src/components/Logo.tsx),
scaled to 2.4 m per unit and extruded 4 m: a 67 m blade leaning right, a shorter
blade leaning left with its top cut parallel to the first, never touching.
The camera cranes up and swings to frontal. At 21.5 s (film time) the line of
light draws itself across the gap, left to right, then swells until the hard cut
to black at 24.0 s.

Run:  python3 s04b_mark.py -- out=<dir> [res=1080] [spp=24] [frames=0-95]
"""
import json
import math
import os
import sys

import bpy
import bmesh  # noqa: E402,F401  (importable only after bpy)
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

A = C.args()
RES = int(A.get('res', '1080'))
SPP = int(A.get('spp', '24'))
OUT = A.get('out', os.path.join(C.PIPE, 'work', 'render', 'S04B'))
FR = A.get('frames', '0-95')
if '-' in FR and ',' not in FR:
    a, b = FR.split('-'); FRAMES = list(range(int(a), int(b) + 1))
else:
    FRAMES = [int(x) for x in FR.split(',')]
NF = 96
T0 = 20.0                       # film time of local frame 0
T_IGNITE = 21.5 - T0            # the line of light draws itself (local seconds)

sc = C.reset()
W, H = (RES, RES * 16 // 9)
C.setup_render(sc, W, H, spp=SPP)
sc.frame_start, sc.frame_end = 0, NF - 1
WORLD, WORLD_G = C.world_horizon(sc, (0.50, 0.55, 0.64), sharpness=9.0)

# ───────────────────────── the mark, exactly (SVG units, y down) ─────────────────────────
BLADE_1 = [(2.5, 30.0), (13.2, 2.0), (18.0, 2.0), (7.3, 30.0)]           # path 1, fill currentColor
BLADE_2 = [(19.4, 9.2), (27.6, 30.0), (22.8, 30.0), (17.0, 15.3)]        # path 2, opacity 0.62
BAR = (8.2, 20.6, 16.8, 1.6)                                             # rect x, y, w, h (the line of light)
S = 2.4                                                                  # metres per SVG unit
CX = (2.5 + 27.6) / 2                                                    # centre the mark on x = 0
DEPTH = 4.0


def to_world(p):
    return ((p[0] - CX) * S, (30.0 - p[1]) * S)


def ccw(pts):
    s = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    return pts if s > 0 else pts[::-1]


def prism(name, pts, y0, y1, mats, bevel=0.06):
    me = bpy.data.meshes.new(name)
    n = len(pts)
    verts = [(x, y0, z) for x, z in pts] + [(x, y1, z) for x, z in pts]
    faces = [list(range(n)), list(range(2 * n - 1, n - 1, -1))]
    faces += [[i, n + i, n + (i + 1) % n, (i + 1) % n] for i in range(n)]
    me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    for m in mats:
        o.data.materials.append(m)
    if bevel:
        bv = o.modifiers.new('Bevel', 'BEVEL')
        bv.width = bevel
        bv.segments = 3
        bv.limit_method = 'ANGLE'
        bv.material = 1
    return o


# ───────────────────────── materials ─────────────────────────
OBS1 = C.mat_obsidian_coat('MarkBlade1', base_rough=0.16, coat_rough=0.010, variation=False)
# blade 2 is drawn at 62 % opacity in the logo: here it is a lighter satin titanium
OBS2 = C.mat_chrome('MarkBlade2Titanium', base=(0.50, 0.52, 0.55), rough=0.22)
CHROME = C.mat_chrome('MarkChrome', base=(0.92, 0.93, 0.95), rough=0.03)
RIM, RIM_G = C.mat_soft_emitter('RimGlow', (0.78, 0.83, 0.93), 0.0, px=0.8, py=0.9, bias_top=2.4)
SOFT, SOFT_G = C.mat_soft_emitter('TopSoftbox', (0.80, 0.85, 0.94), 0.0, px=1.4, py=1.4, bias_top=1.4)

FLOOR = bpy.data.materials.new('MirrorFloor')
FLOOR.use_nodes = True
fp = FLOOR.node_tree.nodes['Principled BSDF']
fp.inputs['Base Color'].default_value = (0.022, 0.023, 0.026, 1)
fp.inputs['Metallic'].default_value = 1.0
C.roughness_variation(FLOOR.node_tree, fp, 0.014, 0.030, scale=0.03, detail=1.5)

# The line of light: transparent until it draws itself left → right (object-space X reveal).
LINE = bpy.data.materials.new('LineOfLight')
LINE.use_nodes = True
lt = LINE.node_tree
for n_ in list(lt.nodes):
    if n_.type != 'OUTPUT_MATERIAL':
        lt.nodes.remove(n_)
tc = lt.nodes.new('ShaderNodeTexCoord')
sp = lt.nodes.new('ShaderNodeSeparateXYZ')
lt.links.new(tc.outputs['Object'], sp.inputs[0])
REVEAL = lt.nodes.new('ShaderNodeValue'); REVEAL.name = 'Reveal'
d_ = lt.nodes.new('ShaderNodeMath'); d_.operation = 'SUBTRACT'
lt.links.new(REVEAL.outputs[0], d_.inputs[0]); lt.links.new(sp.outputs['X'], d_.inputs[1])
mask = lt.nodes.new('ShaderNodeMapRange')                    # 0 ahead of the head, 1 behind it
mask.inputs['From Min'].default_value = 0.0
mask.inputs['From Max'].default_value = 1.2
lt.links.new(d_.outputs[0], mask.inputs['Value'])
head = lt.nodes.new('ShaderNodeMapRange')                    # a hotter leading edge while drawing
head.inputs['From Min'].default_value = 0.0
head.inputs['From Max'].default_value = 6.0
head.inputs['To Min'].default_value = 2.2
head.inputs['To Max'].default_value = 1.0
lt.links.new(d_.outputs[0], head.inputs['Value'])
GAIN = lt.nodes.new('ShaderNodeValue'); GAIN.name = 'Gain'
m1 = lt.nodes.new('ShaderNodeMath'); m1.operation = 'MULTIPLY'
lt.links.new(head.outputs[0], m1.inputs[0]); lt.links.new(GAIN.outputs[0], m1.inputs[1])
# vertical profile: |z| / half-height → core 1.0 … edge 0.0, and white core → brand-blue edge
az = lt.nodes.new('ShaderNodeMath'); az.operation = 'ABSOLUTE'
lt.links.new(sp.outputs['Z'], az.inputs[0])
HALF_H = lt.nodes.new('ShaderNodeValue'); HALF_H.name = 'HalfH'
rz = lt.nodes.new('ShaderNodeMath'); rz.operation = 'DIVIDE'
lt.links.new(az.outputs[0], rz.inputs[0]); lt.links.new(HALF_H.outputs[0], rz.inputs[1])
prof = lt.nodes.new('ShaderNodeMapRange')
prof.interpolation_type = 'SMOOTHSTEP'
prof.inputs['From Min'].default_value = 0.0
prof.inputs['From Max'].default_value = 1.0
prof.inputs['To Min'].default_value = 1.0
prof.inputs['To Max'].default_value = 0.0
lt.links.new(rz.outputs[0], prof.inputs['Value'])
pw = lt.nodes.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 7.0   # a hot, thin core
lt.links.new(prof.outputs[0], pw.inputs[0])
pb = lt.nodes.new('ShaderNodeMath'); pb.operation = 'ADD'; pb.inputs[1].default_value = 0.05   # soft blue body
lt.links.new(pw.outputs[0], pb.inputs[0])
pe = lt.nodes.new('ShaderNodeMath'); pe.operation = 'MULTIPLY'                                    # × soft edge
lt.links.new(pb.outputs[0], pe.inputs[0]); lt.links.new(prof.outputs[0], pe.inputs[1])
m2 = lt.nodes.new('ShaderNodeMath'); m2.operation = 'MULTIPLY'
lt.links.new(m1.outputs[0], m2.inputs[0]); lt.links.new(pe.outputs[0], m2.inputs[1])
cmix = lt.nodes.new('ShaderNodeMix'); cmix.data_type = 'RGBA'
cmix.inputs['A'].default_value = (0.86, 0.91, 1.0, 1)        # core: cold white
cmix.inputs['B'].default_value = (0.045, 0.20, 1.0, 1)       # edge: #3b7bff (linear)
lt.links.new(rz.outputs[0], cmix.inputs['Factor'])
em = lt.nodes.new('ShaderNodeEmission')
lt.links.new(cmix.outputs['Result'], em.inputs['Color'])
m3 = lt.nodes.new('ShaderNodeMath'); m3.operation = 'MULTIPLY'
lt.links.new(m2.outputs[0], m3.inputs[0]); lt.links.new(mask.outputs[0], m3.inputs[1])
lt.links.new(m3.outputs[0], em.inputs['Strength'])
tr = lt.nodes.new('ShaderNodeBsdfTransparent')
ad = lt.nodes.new('ShaderNodeAddShader')
lt.links.new(tr.outputs[0], ad.inputs[0]); lt.links.new(em.outputs[0], ad.inputs[1])
lt.links.new(ad.outputs[0], lt.nodes['Material Output'].inputs['Surface'])

# ───────────────────────── geometry ─────────────────────────
b1 = prism('Blade1', ccw([to_world(p) for p in BLADE_1]), 0.0, DEPTH, [OBS1, CHROME])
b2 = prism('Blade2', ccw([to_world(p) for p in BLADE_2]), 0.0, DEPTH, [OBS2, CHROME])
bx, by, bw, bh = BAR
x0, z1 = to_world((bx, by))
x1, z0 = to_world((bx + bw, by + bh))
LINE_Y = -0.9                                              # floats just in front of the blades
line = C.box('LineOfLight', (x1 - x0, 0.5, z1 - z0), ((x0 + x1) / 2, LINE_Y, (z0 + z1) / 2))
line.data.materials.append(LINE)
line.visible_shadow = False
HALF_H.outputs[0].default_value = (z1 - z0) / 2
LINE_HALF = (x1 - x0) / 2

floor = C.plane('Floor', 1500, 1500, (0, 0, 0))
floor.data.materials.append(FLOOR)

rim = C.plane('Rim', 260, 120, (0, 140, 40), (math.radians(90), math.radians(180), 0))   # behind: silhouettes
rim.data.materials.append(RIM)
soft = C.plane('Soft', 240, 90, (0, -320, 62), (math.radians(90 - 8), 0, 0))           # far front: graded face sheen
soft.data.materials.append(SOFT)
soft.visible_camera = False
soft.visible_diffuse = False

# a real light at the line, so it lights the blades and the floor as it ignites
LAMP = C.area_light('LineLamp', size=(x1 - x0, z1 - z0), energy=0.0, color=(0.66, 0.78, 1.0),
                    loc=((x0 + x1) / 2, LINE_Y - 0.3, (z0 + z1) / 2), rot=(math.radians(90), 0, 0))
LAMP.visible_glossy = False                                 # reflections show the drawn line, not the lamp

# ───────────────────────── camera: crane up and swing to frontal ─────────────────────────
cam = C.camera(sc, 'Cam', lens=30.0)
LINE_Z = (z0 + z1) / 2
LINE_X = (x0 + x1) / 2
track = {}
for f in range(NF + 2):
    t = f / C.FPS
    u = C.EASE_IN_OUT(C.clamp01(t / 4.0))
    ue = C.EASE_OUT(C.clamp01(t / 4.0))
    x = C.lerp(-16.0, LINE_X * 0.6, ue)
    y = C.lerp(-92.0, -76.0, ue)
    z = C.lerp(1.6, LINE_Z, u)
    cam.location = (x, y, z)
    # aim at a point that rises from the blades' feet to the line itself
    aim = Vector((C.lerp(LINE_X * 0.2, LINE_X * 0.6, ue), 0.0, z))
    yaw = math.atan2(aim.x - x, aim.y - y)
    cam.rotation_euler = (math.radians(90), 0, -yaw)
    cam.data.shift_y = C.lerp(0.17, 0.0, u)
    cam.keyframe_insert('location', frame=f)
    cam.keyframe_insert('rotation_euler', frame=f)
    cam.data.keyframe_insert('shift_y', frame=f)
    # lighting: silhouettes and sheen first; the line takes over from 21.5 s
    ig = C.clamp01((t - T_IGNITE) / 0.30)                      # 0.30 s draw (7 frames)
    reveal = -LINE_HALF - 1.5 + (2 * LINE_HALF + 9.5) * C.ease_out_cubic(ig)   # overshoots so the hot head fades
    swell = C.smoothstep(T_IGNITE, 4.0, t)
    REVEAL.outputs[0].default_value = reveal
    REVEAL.outputs[0].keyframe_insert('default_value', frame=f)
    gain = 0.0 if t < T_IGNITE else (30.0 + 70.0 * swell ** 1.6)
    GAIN.outputs[0].default_value = gain
    GAIN.outputs[0].keyframe_insert('default_value', frame=f)
    LAMP.data.energy = 0.0 if t < T_IGNITE else 2.5e5 * C.EASE_OUT(ig) * (1 + 2.0 * swell ** 1.6)
    LAMP.data.keyframe_insert('energy', frame=f)
    RIM_G.inputs[1].default_value = 0.10 * (1.0 - 0.45 * swell)
    RIM_G.inputs[1].keyframe_insert('default_value', frame=f)
    SOFT_G.inputs[1].default_value = 2.2 * (1.0 - 0.6 * swell)
    SOFT_G.inputs[1].keyframe_insert('default_value', frame=f)
    WORLD_G.inputs[1].default_value = 0.04
    WORLD_G.inputs[1].keyframe_insert('default_value', frame=f)
    track[f] = (t, reveal)

C.key_all_linear([cam, cam.data, LAMP.data, LINE.node_tree, RIM.node_tree, SOFT.node_tree,
                  WORLD.node_tree])

# Export where the line of light sits on screen, frame by frame (for type + S05 match).
out = {}
for f in range(NF):
    sc.frame_set(f)
    l = world_to_camera_view(sc, cam, Vector((x0, LINE_Y, LINE_Z)))
    r = world_to_camera_view(sc, cam, Vector((x1, LINE_Y, LINE_Z)))
    out[f] = {'t_film': round(T0 + f / C.FPS, 4), 'left': [round(l.x, 4), round(1 - l.y, 4)],
              'right': [round(r.x, 4), round(1 - r.y, 4)]}
os.makedirs(os.path.join(C.PIPE, 'work'), exist_ok=True)
json.dump(out, open(os.path.join(C.PIPE, 'work', 's04b_line_screen.json'), 'w'), indent=1)

if 'norender' not in A:
    C.render_frames(sc, OUT, FRAMES, tag='S04B')
