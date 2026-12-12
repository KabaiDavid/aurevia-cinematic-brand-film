"""S01 THE DARKNESS + S02 THE CREATION — one continuous shot (00:00–00:09).

A 42 m obsidian monolith whose face is a louvre of twelve machined blades.
A thin strip light sweeps down the face: its reflection is the travelling line
of light. A graded softbox, seen only in reflection, slowly reveals the
monolith's mass. At 3.9 s the centre seam cracks and light escapes; on the
4.0 s hit the two halves part like the website's aperture, a slow ripple
crosses the liquid-metal floor, and the camera passes through the polished
obsidian canyon between them into a hall of light, ending in white.

The camera stays level and frames with architectural lens shift, so verticals
stay parallel (high-end architectural cinematography, no keystoning).

Run:  python3 s0102_monolith.py -- out=<dir> [res=1080] [spp=24] [frames=0-215 | frames=0,48,96]
"""
import json
import math
import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

A = C.args()
RES = int(A.get('res', '1080'))
SPP = int(A.get('spp', '24'))
OUT = A.get('out', os.path.join(C.PIPE, 'work', 'render', 'S0102'))
FR = A.get('frames', '0-215')
if '-' in FR and ',' not in FR:
    a, b = FR.split('-'); FRAMES = list(range(int(a), int(b) + 1))
else:
    FRAMES = [int(x) for x in FR.split(',')]

sc = C.reset()
W, H = (RES, RES * 16 // 9)
C.setup_render(sc, W, H, spp=SPP)
sc.frame_start, sc.frame_end = 0, 215
WORLD, WORLD_G = C.world_horizon(sc, (0.50, 0.55, 0.64), sharpness=10.0)

# ───────────────────────── materials ─────────────────────────
OBS = C.mat_obsidian_coat('ObsidianFace', base_rough=0.17, coat_rough=0.010, variation=False)
OBS_BLOCK = C.mat_obsidian_coat('ObsidianBlock', base=(0.005, 0.0055, 0.0064), base_rough=0.22, coat_rough=0.02)
CHROME = C.mat_chrome('ChromeEdge', base=(0.92, 0.93, 0.95), rough=0.03)


def mat_panel_stone(name, base=(0.005, 0.0055, 0.0064), rough=0.32, coat_rough=0.16, panel=(4.0, 6.0), joint=0.016):
    """Satin black stone in large panels with hairline joints: gives the canyon walls
    scale and lets the camera's speed read as parallax."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    pb = t.nodes['Principled BSDF']
    pb.inputs['Metallic'].default_value = 0.0
    pb.inputs['IOR'].default_value = 1.55
    pb.inputs['Coat Weight'].default_value = 1.0
    pb.inputs['Coat Roughness'].default_value = coat_rough
    tc = t.nodes.new('ShaderNodeTexCoord')
    sp = t.nodes.new('ShaderNodeSeparateXYZ')
    t.links.new(tc.outputs['Object'], sp.inputs[0])
    cb = t.nodes.new('ShaderNodeCombineXYZ')
    t.links.new(sp.outputs['Y'], cb.inputs[0])
    t.links.new(sp.outputs['Z'], cb.inputs[1])
    br = t.nodes.new('ShaderNodeTexBrick')
    br.offset = 0.0
    br.inputs['Scale'].default_value = 1.0
    br.inputs['Mortar Size'].default_value = joint
    br.inputs['Mortar Smooth'].default_value = 0.3
    br.inputs['Brick Width'].default_value = panel[0]
    br.inputs['Row Height'].default_value = panel[1]
    t.links.new(cb.outputs[0], br.inputs['Vector'])
    mix = t.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    mix.inputs['A'].default_value = (*base, 1)
    mix.inputs['B'].default_value = (base[0] * 0.25, base[1] * 0.25, base[2] * 0.25, 1)
    t.links.new(br.outputs['Fac'], mix.inputs['Factor'])
    t.links.new(mix.outputs['Result'], pb.inputs['Base Color'])
    mr = t.nodes.new('ShaderNodeMapRange')
    mr.inputs['To Min'].default_value = rough
    mr.inputs['To Max'].default_value = 0.7
    t.links.new(br.outputs['Fac'], mr.inputs['Value'])
    t.links.new(mr.outputs['Result'], pb.inputs['Roughness'])
    cr = t.nodes.new('ShaderNodeMapRange')
    cr.inputs['To Min'].default_value = coat_rough
    cr.inputs['To Max'].default_value = 0.6
    t.links.new(br.outputs['Fac'], cr.inputs['Value'])
    t.links.new(cr.outputs['Result'], pb.inputs['Coat Roughness'])
    bm = t.nodes.new('ShaderNodeBump')
    bm.inputs['Strength'].default_value = 0.35
    bm.inputs['Distance'].default_value = 0.01
    bm.invert = True
    t.links.new(br.outputs['Fac'], bm.inputs['Height'])
    t.links.new(bm.outputs['Normal'], pb.inputs['Normal'])
    t.links.new(bm.outputs['Normal'], pb.inputs['Coat Normal'])
    return m


OBS_POLISH = mat_panel_stone('CanyonStone', rough=0.30, coat_rough=0.12, joint=0.02)
HALL_MATTE = C.mat_matte('HallMatte', base=(0.006, 0.0065, 0.0075), rough=0.6)
BACK, BACK_EM = C.mat_emission('BackWall', (0.80, 0.86, 1.0), 0.0)
SOFT, SOFT_G = C.mat_soft_emitter('Softbox', (0.78, 0.83, 0.92), 0.0, px=1.6, py=1.4, bias_top=1.6)
GLOW, GLOW_G = C.mat_soft_emitter('HallGlow', (0.80, 0.86, 1.0), 0.0, px=7.0, py=0.6, bias_top=1.6)
SLIT, SLIT_EM = C.mat_emission('Slit', (0.90, 0.94, 1.0), 0.0)

# Liquid-metal floor: a dark mirror with an animated ripple (bump only: exact, cheap, noise-free).
FLOOR = bpy.data.materials.new('LiquidFloor')
FLOOR.use_nodes = True
nt = FLOOR.node_tree
p = nt.nodes['Principled BSDF']
p.inputs['Base Color'].default_value = (0.022, 0.023, 0.026, 1)
p.inputs['Metallic'].default_value = 1.0
p.inputs['Roughness'].default_value = 0.02
geo = nt.nodes.new('ShaderNodeNewGeometry')
sep = nt.nodes.new('ShaderNodeSeparateXYZ')
nt.links.new(geo.outputs['Position'], sep.inputs[0])


def M(op, a=None, b=None, va=None, vb=None):
    n = nt.nodes.new('ShaderNodeMath'); n.operation = op
    if a is not None: nt.links.new(a, n.inputs[0])
    if va is not None: n.inputs[0].default_value = va
    if b is not None: nt.links.new(b, n.inputs[1])
    if vb is not None: n.inputs[1].default_value = vb
    return n.outputs[0]


dy = M('ADD', sep.outputs['Y'], vb=0.6)
r = M('SQRT', M('ADD', M('MULTIPLY', sep.outputs['X'], sep.outputs['X']), M('MULTIPLY', dy, dy)))
TIME = nt.nodes.new('ShaderNodeValue'); TIME.name = 'Time'


def ripple(t0, speed, wavelength, width, amp):
    k = 2 * math.pi / wavelength
    age = M('MAXIMUM', M('SUBTRACT', TIME.outputs[0], vb=t0), vb=0.0)
    on = M('GREATER_THAN', TIME.outputs[0], vb=t0)
    phase = M('SUBTRACT', r, M('MULTIPLY', age, vb=speed))
    env = M('EXPONENT', M('MULTIPLY', M('MULTIPLY', phase, phase), vb=-1.0 / (width * width)))
    decay = M('EXPONENT', M('MULTIPLY', age, vb=-0.45))
    dist = M('DIVIDE', M('MULTIPLY', on, vb=amp), M('SQRT', M('ADD', r, vb=2.0)))
    return M('MULTIPLY', M('MULTIPLY', M('MULTIPLY', env, M('SINE', M('MULTIPLY', phase, vb=k))), decay), dist)


h = M('ADD', ripple(4.0, 6.0, 2.4, 2.2, 0.0030), ripple(4.5, 6.0, 1.7, 1.6, 0.0018))  # a whisper of liquid metal
bump = nt.nodes.new('ShaderNodeBump')
bump.inputs['Strength'].default_value = 1.0
bump.inputs['Distance'].default_value = 1.0
nt.links.new(h, bump.inputs['Height'])
nt.links.new(bump.outputs['Normal'], p.inputs['Normal'])

# ───────────────────────── geometry ─────────────────────────
floor = C.plane('Floor', 800, 800, (0, 0, 0))
floor.data.materials.append(FLOOR)

N = 12
BW, BT, BH = 1.2, 0.14, 42.0          # blade width, thickness, height (m)
SP = BW + 0.004                        # 4 mm hairline seams
FRONT_Y = -BT / 2
HALF = N * SP / 2                      # 7.224 m: half the louvre width
DEPTH = 16.0                           # each half is a 16 m deep solid block
PIL = 1.2                              # side pillar width
TOPZ, TOPH = 42.0, 2.4                 # top bar

# Each half of the monolith (six blades, a core, a pillar, half the top bar) hangs
# from an Empty, so the whole half moves as one machined mass.
halves = []
blades = []
for side in (-1, 1):
    root = bpy.data.objects.new(f'Half{"L" if side < 0 else "R"}', None)
    bpy.context.collection.objects.link(root)
    halves.append((root, side))
    parts = []
    for i in range(N):
        x = (i - (N - 1) / 2) * SP
        if (x > 0) != (side > 0):
            continue
        b = C.box(f'Blade{i:02d}', (BW, BT, BH), (x, 0, BH / 2), bevel=0.03, segments=3, bevel_mat_index=2)
        b.data.materials.append(OBS)       # 0 front (−Y)
        b.data.materials.append(OBS_BLOCK) # 1 back (+Y, hidden by the core)
        b.data.materials.append(CHROME)    # 2 sides + chamfers
        C.assign_by_normal(b, [((0, -1, 0), 0.9, 0), ((0, 1, 0), 0.9, 1)], default=2)
        blades.append((b, x))
        parts.append(b)
    xin, xout = side * 0.002, side * HALF
    cx = (xin + xout) / 2
    core = C.box(f'Core{side:+d}', (HALF - 0.002, DEPTH - BT / 2, BH), (cx, BT / 2 + (DEPTH - BT / 2) / 2, BH / 2),
                 bevel=0.004, segments=1)
    pil = C.box(f'Pillar{side:+d}', (PIL, DEPTH + BT / 2, TOPZ + TOPH), (side * (HALF + PIL / 2), FRONT_Y + (DEPTH + BT / 2) / 2,
                (TOPZ + TOPH) / 2), bevel=0.05, segments=3)
    top = C.box(f'Top{side:+d}', (HALF + PIL - 0.002, DEPTH + BT / 2, TOPH),
                (side * (0.002 + (HALF + PIL - 0.002) / 2), FRONT_Y + (DEPTH + BT / 2) / 2, TOPZ + TOPH / 2),
                bevel=0.05, segments=3)
    for o in (core, pil, top):
        o.data.materials.append(OBS_BLOCK)   # 0
        o.data.materials.append(OBS_POLISH)  # 1: the face that lines the canyon
        C.assign_by_normal(o, [((-side, 0, 0), 0.9, 1)], default=0)
        parts.append(o)
    for o in parts:
        o.parent = root

# The hall behind: as wide as the monolith, hidden by it until the halves part.
HALL_X = HALF + PIL
HALL_Y0, HALL_Y1 = DEPTH, 72.0
for nm, size, loc in [
    ('HallL', (1.2, HALL_Y1 - HALL_Y0, TOPZ + TOPH), (-HALL_X - 0.6, (HALL_Y0 + HALL_Y1) / 2, (TOPZ + TOPH) / 2)),
    ('HallR', (1.2, HALL_Y1 - HALL_Y0, TOPZ + TOPH), (HALL_X + 0.6, (HALL_Y0 + HALL_Y1) / 2, (TOPZ + TOPH) / 2)),
]:
    o = C.box(nm, size, loc, bevel=0.05, segments=2)
    o.data.materials.append(HALL_MATTE)   # matte: must not mirror the slit back into the canyon
BACK_Y = HALL_Y1
back = C.plane('BackWall', 2 * HALL_X, TOPZ + TOPH, (0, BACK_Y, (TOPZ + TOPH) / 2), (math.radians(90), 0, 0))
back.data.materials.append(BACK)
glow = C.plane('HallGlow', 2 * HALL_X, TOPZ + TOPH, (0, BACK_Y - 0.05, (TOPZ + TOPH) / 2),
               (math.radians(90), math.radians(180), 0))   # flipped: brightest near the floor
glow.data.materials.append(GLOW)
slit = C.plane('Slit', 0.5, 40.0, (0, BACK_Y - 0.1, 21.0), (math.radians(90), 0, 0))
slit.data.materials.append(SLIT)

# Graded softbox high behind the camera: only ever seen in reflection.
soft = C.plane('Softbox', 90, 55, (0, -95, 58), (math.radians(90 - 22), 0, 0))
soft.data.materials.append(SOFT)
soft.visible_camera = False
soft.visible_diffuse = False
# Distant horizon glow so the monolith's silhouette separates from the black.

# ───────────────────────── lights ─────────────────────────
SWEEP = C.area_light('Sweep', size=(46, 0.05), energy=0.0, color=(0.90, 0.94, 1.0),
                     loc=(0, -2.4, 43.8), rot=(math.radians(90), 0, 0))
GLINT = C.area_light('TopGlint', size=(18, 0.5), energy=0.0, color=(0.92, 0.95, 1.0),
                     loc=(0, -7, 46.5), rot=(math.radians(140), 0, 0))

# ───────────────────────── camera ─────────────────────────
cam = C.camera(sc, 'Cam', lens=30.0)
cam.rotation_euler = (math.radians(90), 0, 0)      # level, looking down +Y
D0 = 56.0


T_FACE, V_FACE = 7.6, 24.0       # reach the face at 7.6 s, 24 m/s; canyon 7.6–8.3 s


def cam_y(t):
    if t <= 4.0:
        return -D0 + 6.0 * (t / 4.0)
    y0, v0 = -D0 + 6.0, 1.5
    if t <= T_FACE:                                   # cubic Hermite: (4.0, y0, v0) → (T_FACE, 0, V_FACE)
        d = T_FACE - 4.0
        s = (t - 4.0) / d
        h00, h10 = 2 * s ** 3 - 3 * s ** 2 + 1, s ** 3 - 2 * s ** 2 + s
        h01, h11 = -2 * s ** 3 + 3 * s ** 2, s ** 3 - s ** 2
        return h00 * y0 + h10 * d * v0 + h01 * 0.0 + h11 * d * V_FACE
    u = t - T_FACE                                    # through the canyon, easing slightly
    return V_FACE * u - 3.0 * u * u


def cam_state(t):
    y = cam_y(t)
    z = 1.6 + 0.8 * C.smoothstep(4.2, 8.0, t)
    shift = C.lerp(0.256, 0.238, C.clamp01(t / 4.0))
    shift *= 1.0 - C.EASE_IN_OUT(C.clamp01((t - 4.6) / 3.2))
    return Vector((0.0, y, z)), shift


# ───────────────────────── animation (one key per frame) ─────────────────────────
line_track = {}
for f in range(0, 218):
    t = f / C.FPS
    pos, shift = cam_state(t)
    cam.location = pos
    cam.data.shift_y = shift
    cam.keyframe_insert('location', frame=f)
    cam.data.keyframe_insert('shift_y', frame=f)
    # sweep: ignition at 0.25 s, then a slow, precise travel down the face
    ign = C.smoothstep(0.21, 0.31, t)
    flash = 1.0 + 1.1 * math.exp(-max(0.0, t - 0.29) * 6.0) * ign
    fade = 1.0 - C.smoothstep(3.70, 4.10, t)
    SWEEP.data.energy = 1500.0 * ign * flash * fade
    SWEEP.data.keyframe_insert('energy', frame=f)
    travel = C.EASE_IN_OUT(C.clamp01((t - 0.25) / 3.55))
    zl = C.lerp(43.8, 0.7, travel)
    SWEEP.location = (0, -2.4, zl)
    SWEEP.keyframe_insert('location', frame=f)
    GLINT.data.energy = 5000.0 * C.smoothstep(0.21, 0.29, t) * math.exp(-max(0.0, t - 0.29) * 2.6)
    GLINT.data.keyframe_insert('energy', frame=f)
    # the monolith's mass emerges: graded softbox in reflection + horizon behind
    SOFT_G.inputs[1].default_value = 1.1 * C.smoothstep(0.4, 3.2, t) * (1.0 - 0.8 * C.smoothstep(4.2, 7.0, t))
    SOFT_G.inputs[1].keyframe_insert('default_value', frame=f)
    WORLD_G.inputs[1].default_value = 0.035 * C.smoothstep(0.3, 3.0, t)
    WORLD_G.inputs[1].keyframe_insert('default_value', frame=f)
    # 3.86 s: the centre seam cracks and the hall's light escapes. 4.05 s: the
    # halves part (2.8 s, the website's cine ease). 8.4 s: the hall floods white.
    slit_s = glow_s = base = 0.0
    if t >= 3.86:
        slit_s = 60.0 * C.smoothstep(3.86, 3.98, t)
        glow_s = 0.25 * C.smoothstep(4.1, 6.2, t)
        wo = C.smoothstep(8.40, 9.05, t) ** 2
        slit_s += 400.0 * wo
        glow_s += 60.0 * wo
        base = 160.0 * wo
    SLIT_EM.inputs['Strength'].default_value = slit_s
    SLIT_EM.inputs['Strength'].keyframe_insert('default_value', frame=f)
    GLOW_G.inputs[1].default_value = glow_s
    GLOW_G.inputs[1].keyframe_insert('default_value', frame=f)
    BACK_EM.inputs['Strength'].default_value = base
    BACK_EM.inputs['Strength'].keyframe_insert('default_value', frame=f)
    TIME.outputs[0].default_value = t
    TIME.outputs[0].keyframe_insert('default_value', frame=f)
    g = 0.046 * C.smoothstep(3.86, 3.98, t) + 4.95 * C.EASE_CINE(C.clamp01((t - 4.05) / 2.8))
    for root, side in halves:
        root.location = (side * g / 2, 0, 0)
        root.keyframe_insert('location', frame=f)
    # where the sweep's reflection crosses the face (mirror geometry)
    cprime_y = 2 * FRONT_Y - pos.y
    s_ = (FRONT_Y - (-2.4)) / (cprime_y - (-2.4))
    line_track[f] = (t, zl + s_ * (pos.z - zl))

C.key_all_linear([cam, cam.data, SWEEP, SWEEP.data, GLINT.data, FLOOR.node_tree, BACK.node_tree,
                  GLOW.node_tree, SOFT.node_tree, SLIT.node_tree, WORLD.node_tree] + [r for r, _ in halves])

# Export the line's screen position so the S01 type reveal follows the real light.
track = {}
for f, (t, pz) in line_track.items():
    if f > 100:
        break
    sc.frame_set(f)
    co = world_to_camera_view(sc, cam, Vector((0.0, FRONT_Y, pz)))
    track[f] = {'t': round(t, 4), 'z_world': round(pz, 3), 'y_screen_from_top': round(1.0 - co.y, 4)}
os.makedirs(os.path.join(C.PIPE, 'work'), exist_ok=True)
json.dump(track, open(os.path.join(C.PIPE, 'work', 's01_light_line.json'), 'w'), indent=1)

if 'norender' not in A:
    C.render_frames(sc, OUT, FRAMES, tag='S0102')
