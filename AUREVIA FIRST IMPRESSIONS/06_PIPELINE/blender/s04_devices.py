"""S04 THE IMPACT (17.0–24.0 s): the real sites on real-looking devices.

A graphite laptop and a champagne-titanium phone on honed black basalt, in a
dark studio lit like a product film: a warm rim from behind, a champagne strip
light that draws a line along every edge, and almost no fill. The screens show
the frame-by-frame captures of the live sites (capture/capture.js), swapped in
per frame, so what plays on each screen is the site itself, scrolling.

Shots (film frames at 30 fps):
  A 510–569  laptop · Buck's (fine dining, lifestyle)     slow push and arc
  B 570–614  phone  · Havana Rumba menu (mobile interface)  macro slide, shallow focus
  C 615–659  laptop · NM Autotech (automotive)            low side angle along the screen
  D 660–719  laptop + phone · Wild Swann + Seviche        pull back; the studio goes dark

usage (from 06_PIPELINE): python3 blender/s04_devices.py -- [shot=A|B|C|D] [w=900 h=1600 spp=32] [test=FRAME]
"""
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import common as C  # noqa: E402

A = C.args()
W, H = int(A.get('w', 900)), int(A.get('h', 1600))
FPS = C.FPS
WEB = os.path.join(C.PIPE, 'work', 'web')

SHOTS = {
    'A': dict(f0=510, f1=569, laptop='bucks_desktop', phone=None),
    'B': dict(f0=570, f1=614, laptop=None, phone='havana_mobile_menu'),
    'C': dict(f0=615, f1=659, laptop='nm_desktop', phone=None),
    'D': dict(f0=660, f1=719, laptop='wildswann_desktop_pour', phone='seviche_mobile_lime'),
}


# ─────────────────────────── geometry ───────────────────────────
def rrect_pts(w, d, r, seg=12):
    pts = []
    cs = [(w / 2 - r, d / 2 - r, 0), (-w / 2 + r, d / 2 - r, 90), (-w / 2 + r, -d / 2 + r, 180), (w / 2 - r, -d / 2 + r, 270)]
    for cx, cy, a0 in cs:
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def rounded_slab(name, w, d, h, r, mat, bevel=0.0008, seg=12):
    """A rounded-rectangle slab (plan w × d, corner radius r, thickness h), base at z=0."""
    pts = rrect_pts(w, d, r, seg)
    n = len(pts)
    vs = [(x, y, 0.0) for x, y in pts] + [(x, y, h) for x, y in pts]
    fs = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        fs.append((i, j, n + j, n + i))
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs)
    me.update()
    for k, p in enumerate(me.polygons):
        p.use_smooth = k >= 2
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(mat)
    if bevel:
        b = o.modifiers.new('Bevel', 'BEVEL')
        b.width = bevel
        b.segments = 3
        b.limit_method = 'ANGLE'
        b.angle_limit = math.radians(50)
    return o


def screen_plane(name, w, d, r, mat, seg=10):
    """Flat rounded-rectangle screen with UVs spanning the full rectangle."""
    pts = rrect_pts(w, d, r, seg) if r > 0 else [(w / 2, d / 2), (-w / 2, d / 2), (-w / 2, -d / 2), (w / 2, -d / 2)]
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x, y, 0) for x, y in pts], [], [tuple(range(len(pts)))])
    me.update()
    uv = me.uv_layers.new(name='UVMap')
    for loop in me.loops:
        x, y, _ = me.vertices[loop.vertex_index].co
        uv.data[loop.index].uv = (x / w + 0.5, y / d + 0.5)
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(mat)
    return o


# ─────────────────────────── materials ───────────────────────────
def principled(name, base, rough, metal=0.0, coat=0.0, coat_rough=0.03, aniso=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*base, 1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    if coat:
        p.inputs['Coat Weight'].default_value = coat
        p.inputs['Coat Roughness'].default_value = coat_rough
    if aniso:
        p.inputs['Anisotropic'].default_value = aniso
    return m


def mat_screen(name):
    """The display: the page as emission under a glossy cover glass."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (0.0, 0.0, 0.0, 1)
    p.inputs['Roughness'].default_value = 0.08
    p.inputs['Coat Weight'].default_value = 1.0
    p.inputs['Coat Roughness'].default_value = 0.015
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.interpolation = 'Cubic'
    tex.extension = 'EXTEND'
    nt.links.new(tex.outputs['Color'], p.inputs['Emission Color'])
    gain = nt.nodes.new('ShaderNodeValue')
    gain.outputs[0].default_value = 1.0
    nt.links.new(gain.outputs[0], p.inputs['Emission Strength'])
    return m, tex, gain


def mat_basalt():
    m = bpy.data.materials.new('Basalt')
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 9.0
    nz.inputs['Detail'].default_value = 8.0
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    nt.links.new(nz.outputs['Fac'], mix.inputs['Factor'])
    mix.inputs['A'].default_value = (0.004, 0.004, 0.004, 1)
    mix.inputs['B'].default_value = (0.010, 0.0095, 0.009, 1)
    nt.links.new(mix.outputs['Result'], p.inputs['Base Color'])
    mr = nt.nodes.new('ShaderNodeMapRange')
    nt.links.new(nz.outputs['Fac'], mr.inputs['Value'])
    mr.inputs['To Min'].default_value = 0.30
    mr.inputs['To Max'].default_value = 0.46
    nt.links.new(mr.outputs['Result'], p.inputs['Roughness'])
    p.inputs['Coat Weight'].default_value = 0.3
    p.inputs['Coat Roughness'].default_value = 0.22
    return m


# ─────────────────────────── devices ───────────────────────────
def build_laptop(name, loc, rot_z, open_deg=108.0):
    alu = principled(name + '_alu', (0.20, 0.20, 0.21), 0.30, metal=1.0, aniso=0.25)
    dark = principled(name + '_keys', (0.012, 0.012, 0.013), 0.55)
    bezel = principled(name + '_bezel', (0.003, 0.003, 0.003), 0.05, coat=1.0)
    pad = principled(name + '_pad', (0.17, 0.17, 0.18), 0.22, metal=1.0)
    scr, tex, gain = mat_screen(name + '_screen')
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    W_, D_, Hb = 0.312, 0.221, 0.0150
    base = rounded_slab(name + '_base', W_, D_, Hb, 0.011, alu, bevel=0.0012)
    base.parent = root
    # keyboard well and keys
    well = rounded_slab(name + '_well', 0.272, 0.112, 0.0004, 0.004, dark, bevel=0)
    well.location = (0, 0.045, Hb - 0.0002)
    well.parent = root
    rows = [(14, 0.0182), (14, 0.0182), (13, 0.0182), (12, 0.0182), (11, 0.0182)]
    ky = 0.045 + 0.042
    for ri, (nk, pitch) in enumerate(rows):
        x0 = -pitch * (nk - 1) / 2
        for k in range(nk):
            key = rounded_slab(f'{name}_k{ri}_{k}', 0.0158, 0.0158, 0.0006, 0.002, dark, bevel=0)
            key.location = (x0 + k * pitch, ky - ri * 0.0192, Hb)
            key.parent = root
    sp = rounded_slab(name + '_space', 0.095, 0.0158, 0.0006, 0.002, dark, bevel=0)
    sp.location = (0, ky - 5 * 0.0192, Hb)
    sp.parent = root
    tp = rounded_slab(name + '_trackpad', 0.122, 0.078, 0.0003, 0.006, pad, bevel=0)
    tp.location = (0, -0.058, Hb - 0.0001)
    tp.parent = root
    # lid, hinged on the back edge
    hinge = bpy.data.objects.new(name + '_hinge', None)
    bpy.context.collection.objects.link(hinge)
    hinge.parent = root
    hinge.location = (0, D_ / 2 - 0.004, Hb)
    hinge.rotation_euler = (-math.radians(open_deg), 0, 0)
    # closed, the lid lies on the base (z 0…5.5 mm in the hinge frame) with its display facing down;
    # the hinge then swings it up and 18° back
    lid = rounded_slab(name + '_lid', W_, 0.2155, 0.0055, 0.011, alu, bevel=0.0010)
    lid.location = (0, -0.2155 / 2, 0.0)
    lid.parent = hinge
    bz = rounded_slab(name + '_bezelglass', W_ - 0.004, 0.2135, 0.0004, 0.010, bezel, bevel=0)
    bz.location = (0, -0.2155 / 2, -0.0004)
    bz.parent = hinge
    # 16:10 display, 0.286 × 0.17875, facing -Z when closed (flipped about X, so the
    # image's top lands at the lid's free edge, which is the top once open)
    sw, sh = 0.286, 0.17875
    s = screen_plane(name + '_display', sw, sh, 0.0, scr)
    s.location = (0, -0.2155 / 2 - 0.0025, -0.00045)
    s.rotation_euler = (math.pi, 0, 0)
    s.parent = hinge
    root.location = loc
    root.rotation_euler = (0, 0, rot_z)
    return root, tex, gain


def build_phone(name, loc, rot):
    ti = principled(name + '_ti', (0.80, 0.68, 0.52), 0.20, metal=1.0)
    back = principled(name + '_back', (0.05, 0.045, 0.04), 0.35, coat=1.0, coat_rough=0.2)
    glass = principled(name + '_glass', (0.002, 0.002, 0.002), 0.04, coat=1.0)
    scr, tex, gain = mat_screen(name + '_screen')
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    Wp, Dp, Hp = 0.0715, 0.1470, 0.0080
    body = rounded_slab(name + '_frame', Wp, Dp, Hp, 0.0112, ti, bevel=0.0011)
    body.parent = root
    bk = rounded_slab(name + '_backglass', Wp - 0.0016, Dp - 0.0016, 0.0003, 0.0104, back, bevel=0)
    bk.location = (0, 0, -0.0001)
    bk.parent = root
    fg = rounded_slab(name + '_front', Wp - 0.0012, Dp - 0.0012, 0.0004, 0.0106, glass, bevel=0)
    fg.location = (0, 0, Hp - 0.0001)
    fg.parent = root
    s = screen_plane(name + '_display', 0.0664, 0.1438, 0.0098, scr)
    s.location = (0, 0, Hp + 0.00035)
    s.parent = root
    # the island hidden under the device: unseen in these shots, so omitted
    root.location = loc
    root.rotation_euler = rot
    return root, tex, gain


# ─────────────────────────── studio ───────────────────────────
def build_studio(sc):
    w = C.world(sc, (0.0, 0.0, 0.0), 0.0)
    floor = C.plane('Floor', 6, 6)
    floor.data.materials.append(mat_basalt())
    # background: a dim warm glow far behind, seen only by the camera and reflections
    bgm, bgg = C.mat_soft_emitter('Backdrop', color=(1.0, 0.70, 0.45), strength=0.10, px=1.4, py=2.2, bias_top=0.6)
    bg = C.plane('BackdropCard', 4.0, 1.6, loc=(0, 2.2, 0.55), rot=(math.pi / 2, 0, 0))
    bg.data.materials.append(bgm)
    lights = {}
    # a low kicker behind the devices: its reflection in the stone falls behind them
    lights['rim'] = C.area_light('Rim', size=(1.4, 0.25), energy=26.0, color=(1.0, 0.74, 0.50),
                                 loc=(-0.45, 1.25, 0.24), rot=(0, 0, 0))
    lights['top'] = C.area_light('Top', size=(0.9, 0.9), energy=3.5, color=(1.0, 0.90, 0.78),
                                 loc=(0.15, 0.25, 1.45), rot=(0, 0, 0))
    lights['strip'] = C.area_light('Strip', size=(1.6, 0.035), energy=9.0, color=(1.0, 0.86, 0.66),
                                   loc=(0.95, 0.35, 0.42), rot=(0, math.radians(58), math.radians(10)), spread=40.0)
    lights['fill'] = C.area_light('Fill', size=(1.5, 1.5), energy=1.4, color=(0.92, 0.94, 1.0),
                                  loc=(0.0, -1.3, 1.1), rot=(math.radians(52), 0, 0))
    for o in lights.values():
        C.look_at(o, (0, 0.05, 0.08))
    return lights, bgg


# ─────────────────────────── shots ───────────────────────────
def shot_setup(key, sc):
    """Place devices and keyframe the camera for one shot. Returns [(tex, cap_dir, first_capture_frame)], gains."""
    cfg = SHOTS[key]
    screens = []
    gains = []
    cam = C.camera(sc, 'Cam' + key, lens=50.0)
    cam.data.clip_start = 0.01
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_blades = 9
    f0, f1 = cfg['f0'], cfg['f1']
    n = f1 - f0

    def key_cam(f, pos, tgt, focus, fstop=None, lens=None):
        cam.location = pos
        C.look_at(cam, tgt)
        cam.data.dof.focus_distance = focus
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        cam.data.keyframe_insert('dof.focus_distance', frame=f)
        if lens:
            cam.data.lens = lens
            cam.data.keyframe_insert('lens', frame=f)
        if fstop:
            cam.data.dof.aperture_fstop = fstop

    if key == 'A':
        lap, tex, g = build_laptop('Laptop', (0, 0, 0), 0.0)
        screens.append((tex, cfg['laptop'], 0)); gains.append(g)
        cam.data.lens = 42
        for i, f in enumerate(range(f0, f1 + 4)):
            t = i / n
            m = 0.4 * t + 0.6 * C.ease_in_out_cubic(min(t, 1))
            az = math.radians(-22 + 12 * m)
            dist = 0.96 - 0.16 * m
            tgt = Vector((0, 0.035, 0.10))
            pos = tgt + Vector((math.sin(az) * dist, -math.cos(az) * dist, 0.22 - 0.05 * m))
            key_cam(f, pos, tgt, (pos - tgt).length, fstop=4.0)
    elif key == 'B':
        ph, tex, g = build_phone('Phone', (0, 0, 0.0005), (0, 0, math.radians(8)))
        screens.append((tex, cfg['phone'], 0)); gains.append(g)
        cam.data.lens = 85
        for i, f in enumerate(range(f0, f1 + 4)):
            t = i / n
            m = 0.5 * t + 0.5 * C.ease_in_out_cubic(min(t, 1))
            tgt = Vector((0.004 - 0.008 * m, -0.022 + 0.04 * m, 0.008))
            pos = tgt + Vector((0.20 - 0.05 * m, -0.33 + 0.02 * m, 0.40 - 0.03 * m))
            key_cam(f, pos, tgt, (pos - tgt).length, fstop=3.5)
    elif key == 'C':
        lap, tex, g = build_laptop('Laptop', (0, 0, 0), 0.0)
        screens.append((tex, cfg['laptop'], 0)); gains.append(g)
        cam.data.lens = 60
        for i, f in enumerate(range(f0, f1 + 4)):
            t = i / n
            m = 0.45 * t + 0.55 * C.ease_in_out_cubic(min(t, 1))
            tgt = Vector((-0.02 + 0.03 * m, 0.07, 0.12))
            pos = Vector((0.52 - 0.08 * m, -0.46 + 0.05 * m, 0.10 + 0.02 * m))
            key_cam(f, pos, tgt, (pos - tgt).length * 0.98, fstop=2.8)
    elif key == 'D':
        lap, tex, g = build_laptop('Laptop', (0.02, 0.05, 0), math.radians(-6))
        screens.append((tex, cfg['laptop'], 0)); gains.append(g)
        ph, tex2, g2 = build_phone('Phone', (0.165, -0.165, 0.0005), (0, 0, math.radians(-20)))
        screens.append((tex2, cfg['phone'], 0)); gains.append(g2)
        cam.data.lens = 50
        for i, f in enumerate(range(f0, f1 + 4)):
            t = i / n
            m = 0.4 * t + 0.6 * C.ease_in_out_cubic(min(t, 1))
            tgt = Vector((0.08, -0.01, 0.07))
            az = math.radians(14 - 6 * m)
            dist = 0.92 + 0.30 * m
            pos = tgt + Vector((math.sin(az) * dist, -math.cos(az) * dist, 0.30 + 0.10 * m))
            key_cam(f, pos, tgt, (pos - tgt).length, fstop=4.5)
    C.key_all_linear([cam, cam.data])
    sc.camera = cam
    return screens, gains


def main():
    keys = [A['shot']] if 'shot' in A else ['A', 'B', 'C', 'D']
    for key in keys:
        sc = C.reset()
        C.setup_render(sc, W, H, spp=int(A.get('spp', 32)), threshold=float(A.get('thr', 0.02)), motion_blur=True)
        sc.view_settings.view_transform = 'Standard'
        sc.view_settings.look = 'None'
        sc.view_settings.exposure = float(A.get('ev', 0.0))
        sc.cycles.glossy_bounces = 4
        lights, bgg = build_studio(sc)
        screens, gains = shot_setup(key, sc)
        if key == 'B':
            lights['strip'].data.energy = 0.0      # it would sit in the phone's glass, face-up under the lens
            lights['top'].data.energy = 0.0
        cfg = SHOTS[key]
        frames = list(range(cfg['f0'], cfg['f1'] + 1))
        if 'test' in A:
            frames = [int(A['test'])]
        out = os.path.join(C.PIPE, 'work', 'test' if 'test' in A else 'render/S04')
        os.makedirs(out, exist_ok=True)
        # D: the studio goes dark — lights, backdrop and screens fade out from 23.0 s to 24.0 s
        base_e = {k: o.data.energy for k, o in lights.items()}
        base_bg = bgg.inputs[1].default_value
        t_all = time.time()
        for f in frames:
            path = os.path.join(out, f'S04_f{f:04d}.png' if 'test' in A else f'f{f:04d}.png')
            if 'test' not in A and os.path.exists(path):
                continue
            k = 1.0
            if key == 'D':
                tt = f / FPS
                k = 1.0 - C.smoothstep(23.0, 23.93, tt)
                ks = 1.0 - C.smoothstep(23.35, 23.93, tt)
                for name, o in lights.items():
                    o.data.energy = base_e[name] * k
                bgg.inputs[1].default_value = base_bg * k
                for g in gains:
                    g.outputs[0].default_value = ks
            imgs = []
            for tex, cap, first in screens:
                idx = first + (f - cfg['f0'])
                p = os.path.join(WEB, cap + '_30', f'f{idx:04d}.jpg')
                img = bpy.data.images.load(p, check_existing=False)
                img.colorspace_settings.name = 'sRGB'
                tex.image = img
                imgs.append(img)
            sc.frame_set(f)
            sc.render.filepath = path + '.tmp.png'
            t = time.time()
            bpy.ops.render.render(write_still=True)
            os.replace(path + '.tmp.png', path)
            for img in imgs:
                bpy.data.images.remove(img)
            print(f'S04-{key} frame {f} {time.time() - t:.1f}s total {time.time() - t_all:.0f}s', flush=True)


main()
