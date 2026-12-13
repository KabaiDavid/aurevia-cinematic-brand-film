"""blend24.py <capture_dir> [out_dir] [--no-smear] — sub-frame captures → output-rate frames (24 or 30 fps) with motion blur.

capture.js writes the shutter samples of output frame k as f####_<r>.jpg (by
default 4 samples 1/192 s apart: a 180° shutter at 24 fps). Each output frame is
their mean in linear light. (Older captures, consecutive f####.jpg at 48 fps, are
averaged in pairs.)

Four discrete samples are not yet a continuous shutter: when the page scrolls
fast, a thin glyph stroke moves further between two samples than it is wide, and
the mean shows four stacked copies instead of a blur. So, per frame:

1. The scroll step between samples is measured from the images (the vertical
   shift that best maps one sample onto another, judged only where they differ).
2. The page's fixed layer (sticky header, badges, buttons) is found by motion
   compensation: a fixed pixel keeps its value across the samples on screen,
   but stops matching once the samples are aligned to the scroll.
3. The mean is smeared vertically by a centred box exactly one step long — a
   train of n equal copies convolved with a box one step long is a single
   continuous box, i.e. the blur a real 180° shutter would record. Fixed pixels
   keep the plain mean and are left out of the smear (normalised convolution),
   so they stay sharp and do not bleed into the content scrolling behind them.

Per-frame steps go to <out_dir>/blend.json.
"""
import json
import os
import re
import sys
from collections import defaultdict

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

args = [a for a in sys.argv[1:] if not a.startswith('--')]
SMEAR = '--no-smear' not in sys.argv
src = args[0]
dst = args[1] if len(args) > 1 else src.rstrip('/') + '_24'
os.makedirs(dst, exist_ok=True)


def lin(a):
    a = a / 255.0
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def srgb(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055) * 255.0


def luma(rgb8):
    return rgb8[..., 0] * 0.2126 + rgb8[..., 1] * 0.7152 + rgb8[..., 2] * 0.0722


def shrink_x(a, f=4):
    w = a.shape[1] // f * f
    return a[:, :w].reshape(a.shape[0], w // f, f).mean(2)


def sad(a, b, m, s):
    """Mean |a(y+s) - b(y)| over mask m(y) (rows that leave the frame are skipped)."""
    h = a.shape[0]
    if s >= 0:
        aa, bb, mm = a[s:], b[:h - s], m[:h - s]
    else:
        aa, bb, mm = a[:h + s], b[-s:], m[-s:]
    n = mm.sum()
    return np.abs(aa - bb)[mm].sum() / n if n > 50 else np.inf


def best_shift(a, b, lo, hi, subpixel=False):
    """Shift s in [lo, hi] minimising sad(a, b), judged where a and b differ.
    Returns (s, cost, cost at s=0) or None when nothing changes between them."""
    m = np.abs(a - b) > 6.0
    if m.mean() < 0.002:
        return None
    ss = list(range(lo, hi + 1))
    fs = [sad(a, b, m, s) for s in ss]
    i = int(np.argmin(fs))
    s = float(ss[i])
    if subpixel and 0 < i < len(fs) - 1 and np.isfinite(fs[i - 1]) and np.isfinite(fs[i + 1]):
        den = fs[i - 1] - 2 * fs[i] + fs[i + 1]
        if den > 1e-9:
            s += 0.5 * (fs[i - 1] - fs[i + 1]) / den
    return s, fs[i], sad(a, b, m, 0)


def measure_step(Ys, maxs=64):
    """Signed vertical step between consecutive samples, in pixels (content moving
    up the screen is positive). Ys are x-shrunk lumas."""
    a, b = Ys[0], Ys[-1]
    # coarse search at half vertical resolution, then refine at full resolution
    h2 = a.shape[0] // 2 * 2
    a2, b2 = a[:h2].reshape(-1, 2, a.shape[1]).mean(1), b[:h2].reshape(-1, 2, b.shape[1]).mean(1)
    r = best_shift(a2, b2, -maxs // 2, maxs // 2)
    if r is None:
        return 0.0
    sc = int(r[0]) * 2
    r = best_shift(a, b, sc - 3, sc + 3, subpixel=True)
    if r is None or r[1] > 0.85 * r[2]:      # no better than no shift at all: not a scroll
        return 0.0
    return r[0] / (len(Ys) - 1)


def box_kernel(length):
    """Centred box of fractional length (in pixels), unit sum."""
    half = length / 2.0
    rr = int(np.ceil(half))
    x = np.arange(-rr, rr + 1, dtype=np.float64)
    w = np.clip(np.minimum(x + 0.5, half) - np.maximum(x - 0.5, -half), 0, None)
    return (w / w.sum()).astype(np.float32)


def shift_down(a, s, fill):
    """a(y - s): content moved down by s rows; uncovered rows come from `fill`."""
    if s == 0:
        return a
    out = fill.copy()
    if s > 0:
        out[s:] = a[:-s]
    else:
        out[:s] = a[-s:]
    return out


def fixed_layer(Y, Ys, d):
    """Soft mask (0..1) of pixels that stay put on screen while the page scrolls."""
    shifts = [0]
    for r in range(1, len(Y)):
        c = int(round(r * d))
        got = best_shift(Ys[0], Ys[r], c - 2, c + 2)
        shifts.append(int(got[0]) if got else c)
    rng_screen = np.max(Y, axis=0) - np.min(Y, axis=0)
    A = [shift_down(Y[r], shifts[r], Y[0]) for r in range(len(Y))]
    rng_page = np.max(A, axis=0) - np.min(A, axis=0)
    still = np.clip((10.0 - rng_screen) / 5.0, 0.0, 1.0)
    P = np.clip((rng_page - rng_screen - 10.0) / 10.0, 0.0, 1.0) * still
    # cover the box reach around fixed edges, but only over pixels that are still
    reach = int(np.ceil(abs(d) / 2)) * 2 + 1
    P = np.maximum(P, ndi.maximum_filter(P, size=(reach, 3)) * still)
    return ndi.gaussian_filter(P.astype(np.float32), 0.7), shifts


groups = defaultdict(list)
names = sorted(os.listdir(src))
if any(re.match(r'f\d{4}_\d+\.jpg$', f) for f in names):
    for f in names:
        m = re.match(r'f(\d{4})_(\d+)\.jpg$', f)
        if m:
            groups[int(m.group(1))].append(f)
    for k in groups:
        groups[k].sort(key=lambda f: int(re.match(r'f\d{4}_(\d+)\.jpg$', f).group(1)))
else:
    plain = [f for f in names if re.match(r'f\d{4}\.jpg$', f)]
    for k in range(len(plain) // 2):
        groups[k] = plain[2 * k:2 * k + 2]

sizes = {len(v) for v in groups.values()}
steps, fixed_frac = [], []
for k in sorted(groups):
    raw = [np.asarray(Image.open(os.path.join(src, f)).convert('RGB'), dtype=np.float32) for f in groups[k]]
    M = sum(lin(a) for a in raw) / len(raw)
    d, ff = 0.0, 0.0
    if SMEAR and len(raw) > 1:
        Y = [luma(a) for a in raw]
        Ys = [shrink_x(y) for y in Y]
        d = measure_step(Ys)
        if abs(d) >= 0.6:
            P, _ = fixed_layer(Y, Ys, d)
            ff = float((P > 0.5).mean())
            P = P[..., None]
            W = 1.0 - P
            ker = box_kernel(abs(d))
            num = ndi.convolve1d(M * W, ker, axis=0, mode='nearest')
            den = ndi.convolve1d(W, ker, axis=0, mode='nearest')
            B = np.where(den > 1e-3, num / np.maximum(den, 1e-3), M)
            M = P * M + W * B
    steps.append(abs(d))
    fixed_frac.append(ff)
    out = srgb(M)
    Image.fromarray(np.round(out).astype(np.uint8)).save(os.path.join(dst, f'f{k:04d}.jpg'), quality=95, subsampling=0)
st = np.array(steps)
json.dump({'smear': SMEAR, 'step_px': [round(float(x), 2) for x in steps],
           'fixed_fraction': [round(x, 3) for x in fixed_frac]}, open(os.path.join(dst, 'blend.json'), 'w'))
print(dst, len(groups), 'frames, samples per frame:', sorted(sizes),
      '| smear step px: max %.2f, mean %.2f, frames smeared %d' % (st.max(), st.mean(), int((st >= 0.6).sum())))
