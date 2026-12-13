"""showcase.py — v2 of S03/S04: complete website sections, presented as screens in a black space.

Each live capture (capture.js + blend24.py: the real site, 24 fps, frame-accurate) becomes a
screen in 3D: the full desktop viewport and the full phone viewport of the same site, uncropped,
floating at different depths in black. A camera orbits and dollies slowly around them, so the
two screens move against each other with real parallax. The screens light the space: a soft
contact shadow where the phone floats over the desktop, a glossy black floor that reflects them,
a fine silver edge on each screen, a faint sheen crossing the glass. Every pixel on a screen is
the captured site; nothing is re-laid out, cropped or redrawn.

World units are output px at the reference depth: a plane at z = 0 seen by the camera at rest
is drawn 1:1. Camera = orbit around a target: yaw/pitch (deg), distance (× the focal length),
target offset; keys a → b, eased, with a 180° shutter (three sub-poses averaged).

usage: python3 edit/showcase.py [shot ...] [preview]    → work/render/WEB2/<shot>/f####.png
"""
import json
import math
import os
import sys

import cv2
import numpy as np

PIPE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TL = json.load(open(os.path.join(PIPE, 'timeline.json')))
FPS = TL['fps']
W, H = TL['width'], TL['height']
WEB = os.path.join(PIPE, 'work', 'web')
OUT = os.path.join(PIPE, 'work', 'render', 'WEB2')
F = 2300.0                                  # focal length, output px (~55 mm on this frame)
cv2.setNumThreads(4)


def bez(p1x, p1y, p2x, p2y):
    def f(x):
        x = min(1.0, max(0.0, x))
        lo, hi = 0.0, 1.0
        for _ in range(32):
            m = (lo + hi) / 2
            bx = 3 * p1x * (1 - m) ** 2 * m + 3 * p2x * (1 - m) * m * m + m ** 3
            lo, hi = (m, hi) if bx < x else (lo, m)
        m = (lo + hi) / 2
        return 3 * p1y * (1 - m) ** 2 * m + 3 * p2y * (1 - m) * m * m + m ** 3
    return f


GLIDE = bez(0.30, 0.0, 0.22, 1.0)


# ─────────────────────────── screens ───────────────────────────
def desktop(src, x, y, z, width=1000.0, yaw=0.0, k0=0):
    return dict(src=src, css=(1440, 900), dpr=2, radius=10, pos=(x, y, z), width=width, yaw=yaw, k0=k0)


def phone(src, x, y, z, width=340.0, yaw=0.0, k0=0):
    return dict(src=src, css=(390, 844), dpr=3, radius=52, pos=(x, y, z), width=width, yaw=yaw, k0=k0)


# Phone in front, offset to one side and overlapping the desktop's lower corner; the camera
# orbits so the phone slides across the desktop. Sides alternate shot to shot.
def pair(d, m, side, a, b, floor=None):
    s = 1 if side == 'r' else -1
    return dict(screens=[desktop(d, -45 * s, -300, 90, width=930), phone(m, 235 * s, 245, -260, width=330, yaw=-7 * s)],
                a=a, b=b, floor=floor if floor is not None else 690)


SHOTS = {
    'S03-A': pair('v2_ws_d', 'v2_ws_m', 'r',
                  a=dict(yaw=-9, pitch=2.0, dist=1.07, tx=-20, ty=0), b=dict(yaw=-2.5, pitch=0.8, dist=1.0, tx=10, ty=10)),
    'S03-B': pair('v2_garage_d', 'v2_garage_m', 'l',
                  a=dict(yaw=8, pitch=-1.0, dist=1.0, tx=20, ty=20), b=dict(yaw=2.0, pitch=0.5, dist=0.95, tx=-10, ty=0)),
    'S03-C': pair('v2_seviche_d', 'v2_seviche_m', 'r',
                  a=dict(yaw=-3, pitch=3.0, dist=1.04, tx=0, ty=-30), b=dict(yaw=-7.5, pitch=0.5, dist=0.99, tx=0, ty=15)),
    'S03-D': pair('v2_varanese_d', 'v2_varanese_m', 'l',
                  a=dict(yaw=3.5, pitch=1.5, dist=0.97, tx=0, ty=0), b=dict(yaw=8.5, pitch=0.5, dist=1.03, tx=0, ty=0)),
    # S04: AUREVIA's own site. One phone, close: the 3D lens hero, then (a fast scroll) the
    # interactive 3D surface; then the desktop hero with its lens answering the pointer.
    'S04-A': dict(screens=[phone('v2_aurevia_hero_m', 0, -10, -60, width=690, yaw=0)],
                  switch=dict(at=1.5, src='v2_aurevia_surface_m', over=0.2),
                  a=dict(yaw=-10, pitch=2.0, dist=1.03, tx=0, ty=0), b=dict(yaw=4, pitch=0.0, dist=0.97, tx=0, ty=0), floor=830),
    'S04-C': dict(screens=[desktop('s04c_aurevia_lens', 0, 200, 0, width=1040, k0=1)],
                  a=dict(yaw=-7, pitch=1.5, dist=1.04, tx=0, ty=0), b=dict(yaw=0.5, pitch=0.3, dist=0.985, tx=0, ty=0), floor=560),
}


def shot_window(sid):
    s = next(x for x in TL['shots'] if x['id'] == sid)
    return s['start'], s['end']


# ─────────────────────────── camera ───────────────────────────
def Ry(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def Rx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def camera(p):
    """→ (position C, world→camera rotation R)."""
    yaw, pitch = math.radians(p['yaw']), math.radians(p['pitch'])
    T = np.array([p['tx'], p['ty'], 0.0])
    d = p['dist'] * F
    C = T + d * np.array([math.sin(yaw) * math.cos(pitch), -math.sin(pitch), -math.cos(yaw) * math.cos(pitch)])
    fwd = (T - C) / np.linalg.norm(T - C)
    right = np.cross(np.array([0.0, 1.0, 0.0]), fwd); right /= np.linalg.norm(right)
    down = np.cross(fwd, right)
    R = np.stack([right, down, fwd])
    return C, R


def project(P, C, R):
    Q = (R @ (P - C).T).T
    return np.stack([F * Q[:, 0] / Q[:, 2] + W / 2, F * Q[:, 1] / Q[:, 2] + H / 2], 1), Q[:, 2]


def corners(scr, mirror_floor=None):
    cw, ch = scr['css']
    s = scr['width'] / cw
    w2, h2 = cw * s / 2, ch * s / 2
    loc = np.array([[-w2, -h2, 0], [w2, -h2, 0], [w2, h2, 0], [-w2, h2, 0]])
    P = (Ry(math.radians(scr['yaw'])) @ loc.T).T + np.array(scr['pos'])
    if mirror_floor is not None:
        P[:, 1] = 2 * mirror_floor - P[:, 1]
    return P


# ─────────────────────────── pixels ───────────────────────────
def lin(a):
    a = a.astype(np.float32) / 255.0
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def srgb(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)


_cache = {}


def source(src, k):
    d = os.path.join(WEB, src + '_24')
    n = len([f for f in os.listdir(d) if f.endswith('.jpg')])
    k = min(max(k, 0), n - 1)
    key = (src, k)
    if key not in _cache:
        if len(_cache) > 8:
            _cache.clear()
        _cache[key] = lin(cv2.imread(os.path.join(d, f'f{k:04d}.jpg'), cv2.IMREAD_COLOR)[:, :, ::-1])
    return _cache[key]


def rounded_mask(h, w, r):
    m = np.ones((h, w), np.float32)
    if r <= 0:
        return m
    yy, xx = np.mgrid[0:r, 0:r].astype(np.float32)
    d = np.sqrt((r - xx - 0.5) ** 2 + (r - yy - 0.5) ** 2)
    c = np.clip(r - d + 0.5, 0, 1)
    m[:r, :r] = c; m[:r, -r:] = c[:, ::-1]; m[-r:, :r] = c[::-1, :]; m[-r:, -r:] = c[::-1, ::-1]
    return m


_masks = {}


def warp(img, mask, quad):
    srcq = np.array([[0, 0], [img.shape[1], 0], [img.shape[1], img.shape[0]], [0, img.shape[0]]], np.float32)
    M = cv2.getPerspectiveTransform(srcq, quad.astype(np.float32))
    wi = cv2.warpPerspective(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    wm = cv2.warpPerspective(mask, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    return wi, wm


def screen_image(scr, k, u, spec, t_local):
    """The screen's content for this frame (premultiplied by its rounded mask), pre-shrunk for the warp."""
    img = source(scr['src'], scr['k0'] + k)
    sw = spec.get('switch')
    if sw and scr is spec['screens'][0]:
        # a fast scroll from one part of the site to another: content whips vertically and hands over
        a0, a1 = sw['at'] - sw['over'] / 2, sw['at'] + sw['over'] / 2
        if t_local >= a0:
            k2 = int(round((t_local - sw['at']) * FPS))
            img2 = source(sw['src'], max(0, k2))
            if t_local < a1:
                v = (t_local - a0) / (a1 - a0)
                blur = int(8 + 340 * math.sin(math.pi * v))
                ker = np.zeros((blur | 1, 1), np.float32); ker[:] = 1.0 / (blur | 1)
                b1 = cv2.filter2D(img, -1, ker, borderType=cv2.BORDER_REFLECT)
                b2 = cv2.filter2D(img2, -1, ker, borderType=cv2.BORDER_REFLECT)
                sh = int(img.shape[0] * 0.25 * v)
                b1 = np.roll(b1, -sh, 0); b2 = np.roll(b2, int(img.shape[0] * 0.25 * (1 - v)), 0)
                e = 0.5 - 0.5 * math.cos(math.pi * v)
                img = b1 * (1 - e) + b2 * e
            else:
                img = img2
    cw, _ = scr['css']
    px_per_src = scr['width'] / (cw * scr['dpr'])
    while px_per_src < 0.62 and img.shape[1] > 400:
        img = cv2.pyrDown(img); px_per_src *= 2
    key = (scr['src'], img.shape, scr['radius'])
    if key not in _masks:
        r = int(round(scr['radius'] * img.shape[1] / cw))
        _masks[key] = rounded_mask(img.shape[0], img.shape[1], r)
    m = _masks[key]
    return img * m[..., None], m


def render_pose(spec, k, p, u, t_local):
    C, R = camera(p)
    acc = np.zeros((H, W, 3), np.float32)
    floor = spec.get('floor')
    scrs = sorted(spec['screens'], key=lambda s: -(project(np.array([s['pos']]), C, R)[1][0]))   # far → near
    imgs = {id(s): screen_image(s, k, u, spec, t_local) for s in scrs}
    # 1 — the glossy floor: each screen mirrored below, fading with distance from the floor line
    if floor is not None:
        for s in scrs:
            img, m = imgs[id(s)]
            ramp = np.linspace(0.0, 1.0, img.shape[0], dtype=np.float32) ** 3.2      # strongest at the bottom edge
            q, _ = project(corners(s, floor), C, R)
            wi, wm = warp(img * ramp[:, None, None], m * ramp[:, None], q)
            acc += wi * 0.16
    # 2 — screens, far to near, each casting a soft contact shadow onto what lies behind it
    for s in scrs:
        img, m = imgs[id(s)]
        q, z = project(corners(s), C, R)
        wi, wm = warp(img, m, q)
        sh = cv2.GaussianBlur(np.roll(wm, 26, 0), (0, 0), 34)
        acc *= (1 - 0.72 * sh)[..., None]
        acc = acc * (1 - wm[..., None]) + wi
        # a fine silver edge: the screen reads as a made object, not a cut-out
        edge = np.clip(wm - cv2.erode(wm, np.ones((3, 3), np.uint8)), 0, 1)
        acc += edge[..., None] * np.array([0.10, 0.105, 0.115], np.float32)
        # the glass: a faint sheen crossing it with the move
        ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
        band = (xs * 0.8 + ys * 0.45) / (W * 0.8 + H * 0.45)
        c = 1.2 - 1.4 * u
        acc += (0.016 * np.exp(-((band - c) / 0.14) ** 2) * wm)[..., None]
    return acc


def pose(spec, u):
    e = GLIDE(u)
    return {k: spec['a'][k] + (spec['b'][k] - spec['a'][k]) * e for k in spec['a']}


def frame(spec, i, n, dur):
    u = (i + 0.5) / n
    t_local = (i + 0.5) / FPS
    du = (1.0 / FPS) / dur * 0.5
    acc = None
    for o in (-du / 2, 0.0, du / 2):
        img = render_pose(spec, i, pose(spec, min(1.0, max(0.0, u + o))), u, t_local)
        acc = img if acc is None else acc + img
    return acc / 3.0


def render(sid, preview=False, only=None):
    spec = SHOTS[sid]
    t0, t1 = shot_window(sid)
    n = int(round((t1 - t0) * FPS))
    od = os.path.join(OUT + ('_preview' if preview else ''), sid)
    os.makedirs(od, exist_ok=True)
    frames = only if only is not None else ([0, n // 2, n - 1] if preview else range(n))
    for i in frames:
        out = frame(spec, i, n, t1 - t0)
        cv2.imwrite(os.path.join(od, f'f{i:04d}.png'), (srgb(out)[:, :, ::-1] * 65535 + 0.5).astype(np.uint16))
    print(sid, 'done', n if isinstance(frames, range) else list(frames), flush=True)


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a != 'preview' and not a.startswith('frames=')]
    fr = next((a for a in sys.argv[1:] if a.startswith('frames=')), None)
    only = [int(x) for x in fr[7:].split(',')] if fr else None
    pv = 'preview' in sys.argv
    for sid in (args or list(SHOTS)):
        render(sid, pv, only)
