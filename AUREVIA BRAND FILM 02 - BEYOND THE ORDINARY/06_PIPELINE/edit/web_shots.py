"""web_shots.py — S03/S04: the real sites, filmed like objects.

Each captured site (24 fps frames from capture.js + blend24.py, the live page
exactly as it renders) is treated as a lit surface in 3D and filmed by a virtual
camera: a slow dolly and turn across the page in perspective, with a real
thin-lens depth of field (blur grows with distance from the focal plane), a 180°
shutter on the camera move (three sub-frame poses averaged), and a faint
specular sheen travelling across the glass. Nothing on the page is altered or
re-laid out: every pixel comes from the captured site.

Camera keys are in CSS px of the captured viewport: (cx, cy) is the page point
at frame centre, `scale` is output px per CSS px there, yaw/pitch/roll in degrees.

usage: python3 web_shots.py [shot ...] [preview]     → work/render/WEB/<shot>/f####.png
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
OUT = os.path.join(PIPE, 'work', 'render', 'WEB')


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


GLIDE = bez(0.33, 0.0, 0.25, 1.0)     # gentle start, long settle

# ─────────────────────────── the shots ───────────────────────────
# src: capture dir · dpr: capture pixel ratio · k0: first capture frame used
SHOTS = {
    'S03-A': dict(src='s03a_wildswann', dpr=2, k0=1, dof=1.0,
                  a=dict(cx=330, cy=450, scale=2.55, yaw=-14, pitch=2, roll=0.0),
                  b=dict(cx=420, cy=455, scale=2.8, yaw=-6, pitch=1, roll=0.0)),
    'S03-B': dict(src='s03b_8020_mobile', dpr=3, k0=1, dof=0.8,
                  a=dict(cx=195, cy=445, scale=3.0, yaw=8, pitch=-2, roll=0.0),
                  b=dict(cx=198, cy=430, scale=3.2, yaw=3, pitch=-1, roll=0.0)),
    'S03-C': dict(src='s03c_grind', dpr=2, k0=1, dof=0.9,
                  a=dict(cx=640, cy=455, scale=2.5, yaw=-8, pitch=0, roll=0.0),
                  b=dict(cx=740, cy=450, scale=2.8, yaw=-2, pitch=0, roll=-2.0)),
    'S03-D': dict(src='s03d_garage', dpr=2, k0=1, dof=1.0,
                  a=dict(cx=250, cy=470, scale=2.65, yaw=12, pitch=-1, roll=0.0),
                  b=dict(cx=560, cy=470, scale=2.55, yaw=5, pitch=-1, roll=0.0)),
    'S03-E': dict(src='s03e_aurevia_process', dpr=2, k0=3, dof=1.0,
                  a=dict(cx=250, cy=470, scale=2.55, yaw=-12, pitch=1, roll=0.0),
                  b=dict(cx=300, cy=480, scale=2.8, yaw=-4, pitch=1, roll=0.0)),
    'S04-A': dict(src='s04a_molly_pour', dpr=2, k0=1, dof=1.2,
                  a=dict(cx=560, cy=415, scale=3.1, yaw=-7, pitch=1, roll=0.0),
                  b=dict(cx=545, cy=395, scale=3.45, yaw=-2, pitch=0, roll=0.0)),
    'S04-B': dict(src='s04b_seviche_lime', dpr=2, k0=1, dof=1.2,
                  a=dict(cx=380, cy=410, scale=2.9, yaw=9, pitch=-1, roll=0.0),
                  b=dict(cx=370, cy=400, scale=3.25, yaw=3, pitch=0, roll=0.0)),
    'S04-C': dict(src='s04c_aurevia_lens', dpr=2, k0=1, dof=1.4,
                  a=dict(cx=950, cy=380, scale=3.35, yaw=-18, pitch=2, roll=0.0),
                  b=dict(cx=1010, cy=360, scale=3.65, yaw=-8, pitch=1, roll=0.0)),
}
LENS_F = 2300.0          # output px: ~ a 55 mm lens on this frame


def shot_window(sid):
    s = next(x for x in TL['shots'] if x['id'] == sid)
    return s['start'], s['end']


def rot(yaw, pitch, roll):
    y, p, r = map(math.radians, (yaw, pitch, roll))
    Ry = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    Rx = np.array([[1, 0, 0], [0, math.cos(p), -math.sin(p)], [0, math.sin(p), math.cos(p)]])
    Rz = np.array([[math.cos(r), -math.sin(r), 0], [math.sin(r), math.cos(r), 0], [0, 0, 1]])
    return Rz @ Rx @ Ry


def pose(spec, u):
    e = GLIDE(u)
    return {k: spec['a'][k] + (spec['b'][k] - spec['a'][k]) * e for k in spec['a']}


def project(P, R, D):
    """page points (css, relative to target) → screen px."""
    Q = (R @ P.T).T
    z = Q[:, 2] + D
    return np.stack([LENS_F * Q[:, 0] / z + W / 2, LENS_F * Q[:, 1] / z + H / 2], 1), z


def depth_map(R, D, scale_px):
    """Camera depth of the page plane under every output pixel, relative to the focal plane."""
    n = R @ np.array([0.0, 0.0, 1.0])
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    dx, dy = (xs - W / 2) / LENS_F, (ys - H / 2) / LENS_F
    nd = n[0] * dx + n[1] * dy + n[2]
    nd = np.where(np.abs(nd) < 1e-6, 1e-6, nd)
    s = D * n[2] / nd
    return s


SIGMAS = [0.0, 1.2, 2.5, 4.5, 7.5, 11.0]


def dof_blur(img, coc):
    """Per-pixel blur by blending a small stack of Gaussian blurs (in linear light)."""
    stack = [img] + [cv2.GaussianBlur(img, (0, 0), s) for s in SIGMAS[1:]]
    c = np.clip(coc, 0, SIGMAS[-1])
    out = np.zeros_like(img)
    for i in range(len(SIGMAS) - 1):
        lo, hi = SIGMAS[i], SIGMAS[i + 1]
        w = np.clip((c - lo) / (hi - lo), 0, 1)
        m = ((c >= lo) & (c <= hi))[..., None]
        out = np.where(m, stack[i] * (1 - w[..., None]) + stack[i + 1] * w[..., None], out)
    return out


def lin(a):
    a = a.astype(np.float32) / 255.0
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def srgb(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)


def render_pose(src_lin, dpr, p):
    """Warp the page (linear light) into the frame for one camera pose."""
    R = rot(p['yaw'], p['pitch'], p['roll'])
    D = LENS_F / p['scale']                       # focal-plane distance (css units)
    h, w = src_lin.shape[:2]
    cw, ch = w / dpr, h / dpr                     # page size in css px
    corners = np.array([[0, 0, 0], [cw, 0, 0], [cw, ch, 0], [0, ch, 0]], np.float64)
    corners[:, 0] -= p['cx']; corners[:, 1] -= p['cy']
    scr, _ = project(corners, R, D)
    # pre-shrink the page so the warp never minifies by more than ~1.4x (no aliasing)
    px_per_src = p['scale'] / dpr
    img, sx = src_lin, 1.0
    while px_per_src * sx < 0.7 and img.shape[1] > 400:
        img = cv2.pyrDown(img); sx *= 0.5
    srcq = np.array([[0, 0], [img.shape[1], 0], [img.shape[1], img.shape[0]], [0, img.shape[0]]], np.float32)
    M = cv2.getPerspectiveTransform(srcq, scr.astype(np.float32))
    warped = cv2.warpPerspective(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    mask = cv2.warpPerspective(np.ones(img.shape[:2], np.float32), M, (W, H), flags=cv2.INTER_LINEAR, borderValue=0)
    return warped, mask, R, D


def frame(spec, k, u, t_local, dur):
    src = os.path.join(WEB, spec['src'] + '_24', f'f{k:04d}.jpg')
    img = cv2.imread(src, cv2.IMREAD_COLOR)[:, :, ::-1]
    L = lin(img)
    acc, macc = None, None
    du = (1.0 / FPS) / dur * 0.5                  # 180° shutter on the camera move
    for o in (-du / 2, 0.0, du / 2):
        p = pose(spec, min(1.0, max(0.0, u + o)))
        wpd, m, R, D = render_pose(L, spec['dpr'], p)
        acc = wpd if acc is None else acc + wpd
        macc = m if macc is None else macc + m
    acc /= 3.0; macc /= 3.0
    p = pose(spec, u)
    R = rot(p['yaw'], p['pitch'], p['roll'])
    D = LENS_F / p['scale']
    Z = depth_map(R, D, p['scale'])
    coc = spec['dof'] * 26.0 * np.abs(Z - D) / np.maximum(Z, 1e-3)
    out = dof_blur(acc, coc)
    m3 = dof_blur(np.repeat(macc[..., None], 3, 2), coc)[..., :1]
    # the glass: a very faint specular sheen crossing the surface with the move
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    band = (xs * 0.82 + ys * 0.35) / (W * 0.82 + H * 0.35)
    c = 1.25 - 1.5 * u
    sheen = 0.018 * np.exp(-((band - c) / 0.16) ** 2)
    out = out * m3 + sheen[..., None] * m3
    # the page is a light source in a black world: fall off softly toward its edges
    return out


def render(sid, preview=False):
    spec = SHOTS[sid]
    t0, t1 = shot_window(sid)
    n = int(round((t1 - t0) * FPS))
    od = os.path.join(OUT + ('_preview' if preview else ''), sid)
    os.makedirs(od, exist_ok=True)
    frames = [0, n // 2, n - 1] if preview else range(n)
    for i in frames:
        u = (i + 0.5) / n
        out = frame(spec, spec['k0'] + i, u, i / FPS, t1 - t0)
        if preview:
            print(f'  {sid} f{i}: darkest edge-mask {float(out.max(2).min()):.4f}', flush=True)
        cv2.imwrite(os.path.join(od, f'f{i:04d}.png'), (srgb(out)[:, :, ::-1] * 65535 + 0.5).astype(np.uint16))
    print(sid, 'done', len(list(frames)) if not isinstance(frames, range) else n, flush=True)


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a != 'preview']
    pv = 'preview' in sys.argv
    for sid in (args or list(SHOTS)):
        if os.path.isdir(os.path.join(WEB, SHOTS[sid]['src'] + '_24')):
            render(sid, pv)
        else:
            print(sid, 'no capture yet', flush=True)
