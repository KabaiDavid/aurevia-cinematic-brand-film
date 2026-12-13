"""finish.py — conform, finish and encode BEYOND THE ORDINARY.

Reads timeline.json and the layers in work/:
  work/render/FIELD   Cycles plate, S01–S02 (16-bit PNG 1080x1920; three cameras, cut in the render)
  work/render/WEB2    the website showcase, one folder per shot (16-bit PNG 1080x1920; edit/showcase.py)
  work/render/MARK    Cycles plate, S05 21.0–25.0 s (16-bit PNG 1080x1920)
  work/type/supers, work/type/logo   transparent 2160x3840 layers (downsampled here: supersampled edges)
and the mix in 02_AUDIO. Each frame is finished in linear light (highlight bloom, a soft
shoulder, vignette), the 8.0 s light wipe and the fades are built here, type and logo go on
top, fine grain glues it together, and the frames are piped straight into the encoders.

usage: python3 finish.py [encode] [preview=f,f,...] [stills]
  encode    01_FINAL_EXPORTS/V2_FINAL_REVISION/AUREVIA_BEYOND_THE_ORDINARY_V2_30s_FINAL_1080x1920_H264.mp4
            01_FINAL_EXPORTS/V2_FINAL_REVISION/AUREVIA_BEYOND_THE_ORDINARY_V2_30s_TEXTLESS_1080x1920_H264.mp4
            01_FINAL_EXPORTS/V2_FINAL_REVISION/AUREVIA_BEYOND_THE_ORDINARY_V2_30s_PREVIEW_720x1280_H264.mp4
            (version 1's files in 01_FINAL_EXPORTS/ are never touched)
  preview=  finished JPG stills of those frames → work/finish_preview/
  stills    16-bit PNG key frames → 03_SCENE_ASSETS/stills_v2/
"""
import json
import os
import subprocess
import sys
import time

import cv2
import numpy as np

cv2.setNumThreads(4)
PIPE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(PIPE)
WORK = os.path.join(PIPE, 'work')
TL = json.load(open(os.path.join(PIPE, 'timeline.json')))
FPS = TL['fps']
W, H = TL['width'], TL['height']
N = int(round(TL['duration'] * FPS))
# Version 2 (the final revision) is written beside version 1, never over it.
EXPORTS = os.path.join(ROOT, '01_FINAL_EXPORTS', 'V2_FINAL_REVISION')
AUDIO = os.path.join(ROOT, '02_AUDIO', 'BEYOND_THE_ORDINARY_V2_30s_MIX_48k24.wav')
NAME = 'AUREVIA_BEYOND_THE_ORDINARY_V2_30s'
OUTPUTS = {'final': f'{NAME}_FINAL_1080x1920_H264.mp4',
           'textless': f'{NAME}_TEXTLESS_1080x1920_H264.mp4',
           'preview': f'{NAME}_PREVIEW_720x1280_H264.mp4'}


def fr(t):
    return int(round(t * FPS))


def bez(p1x, p1y, p2x, p2y):
    xs = np.linspace(0, 1, 4001)
    bx = 3 * p1x * (1 - xs) ** 2 * xs + 3 * p2x * (1 - xs) * xs ** 2 + xs ** 3
    by = 3 * p1y * (1 - xs) ** 2 * xs + 3 * p2y * (1 - xs) * xs ** 2 + xs ** 3
    return lambda x: float(np.interp(min(1.0, max(0.0, x)), bx, by))


INOUT = bez(0.76, 0, 0.24, 1)
SHOTS = TL['shots']
L = TL['logo']
Q = TL['sound_cues']
WIPE = (7.80, 8.14)            # the line of light that carries S02 into S03
MARK_START = Q['mark_start']
TO_BLACK = (Q['to_black'] - 0.15, MARK_START)
END_FADE = tuple(L['fade_to_black'])

# ---------------------------------------------------------------- grade
GRADE = {'cg': dict(bloom=0.30, lift=0.0), 'web': dict(bloom=0.10, lift=0.0)}
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
_u, _v = (xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2)
VIGNETTE = (1 - 0.30 * np.clip((_u ** 2 * 0.9 + _v ** 2 * 0.55) ** 1.25, 0, 1))[..., None].astype(np.float32)
DIAG = ((xx * 0.78 + yy * 0.42) / (W * 0.78 + H * 0.42)).astype(np.float32)        # 0 top-left → 1 bottom-right
del yy, xx, _u, _v


def to_lin(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4).astype(np.float32)


def to_disp(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055).astype(np.float32)


def load(path):
    img = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if img is None:
        raise FileNotFoundError(path)
    scale = 65535.0 if img.dtype == np.uint16 else 255.0
    img = cv2.cvtColor(img[..., :3], cv2.COLOR_BGR2RGB).astype(np.float32) / scale
    if img.shape[:2] != (H, W):
        img = cv2.resize(img, (W, H), interpolation=cv2.INTER_LANCZOS4)
    return np.clip(img, 0, 1)


def bloom(lin, strength):
    lum = lin[..., 0] * 0.2126 + lin[..., 1] * 0.7152 + lin[..., 2] * 0.0722
    w = np.clip((lum - 0.42) / 0.58, 0, 1)
    small = cv2.resize(lin * (w * w)[..., None], (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    b = 0.55 * cv2.GaussianBlur(small, (0, 0), 3) + 0.45 * cv2.GaussianBlur(small, (0, 0), 12)
    return lin + strength * cv2.resize(b, (W, H), interpolation=cv2.INTER_LINEAR)


def shoulder(x, k=0.82):
    over = np.maximum(x - k, 0)
    return np.minimum(x, k) + (1 - k) * (1 - np.exp(-over / (1 - k)))


def shot_at(t):
    for s in SHOTS:
        if s['start'] - 1e-6 <= t < s['end'] - 1e-6:
            return s
    return SHOTS[-1]


def plate(s, f):
    """Linear-light plate of shot s at master frame f, or None for black."""
    if s['src'] == 'black':
        return None, None
    if s['src'] == 'cg':
        return to_lin(load(os.path.join(WORK, 'render', 'FIELD', f'f{f:04d}.png'))), 'cg'
    if s['src'] == 'web2':
        i = max(0, f - fr(s['start']))
        return to_lin(load(os.path.join(WORK, 'render', 'WEB2', s['id'], f'f{i:04d}.png'))), 'web'
    if s['src'] == 'cg+logo':
        k = f - fr(MARK_START)
        if k > 96:
            return None, None
        return to_lin(load(os.path.join(WORK, 'render', 'MARK', f'f{k:04d}.png'))), 'cg'
    raise ValueError(s)


def graded(lin, kind):
    if lin is None:
        return np.zeros((H, W, 3), np.float32)
    g = GRADE[kind]
    if g['bloom']:
        lin = bloom(lin, g['bloom'])
    return lin


def picture(f):
    """Finished picture of master frame f without type, in linear light."""
    t = f / FPS
    s = shot_at(t)
    lin, kind = plate(s, f)
    out = graded(lin, kind)
    # 7.80–8.14: a line of silver light crosses the frame; behind it, the first site
    if WIPE[0] <= t < WIPE[1] + 1e-6:
        p = INOUT((t - WIPE[0]) / (WIPE[1] - WIPE[0]))
        pos = -0.12 + 1.24 * p
        web_s = next(x for x in SHOTS if x['id'] == 'S03-A')
        wl, _ = plate(web_s, max(f, fr(web_s['start'])))
        cg_s = next(x for x in SHOTS if x['id'] == 'S02-B')
        cl, _ = plate(cg_s, min(f, fr(cg_s['end']) - 1))
        wl, cl = graded(wl, 'web'), graded(cl, 'cg')
        m = np.clip((pos - DIAG) / 0.035 + 0.5, 0, 1)[..., None]
        out = wl * m + cl * (1 - m)
        band = np.exp(-((DIAG - pos) / 0.022) ** 2)[..., None] + 0.35 * np.exp(-((DIAG - pos) / 0.09) ** 2)[..., None]
        out = out + band * np.array([1.6, 1.68, 1.85], np.float32) * np.sin(np.pi * p) ** 0.5
    # 20.6–21.0: the experience falls to black
    if TO_BLACK[0] <= t < TO_BLACK[1]:
        out = out * (1 - INOUT((t - TO_BLACK[0]) / (TO_BLACK[1] - TO_BLACK[0])))
    # 24.55–25.0: the CG mark gives way to the flat logo, which resolves over it in the logo layer
    d0, d1 = L['dissolve']
    if s['src'] == 'cg+logo' and t >= d0:
        out = out * (1 - INOUT((t - d0) / (d1 - d0)))
    return shoulder(out * VIGNETTE)


def layer(name, f):
    """Premultiplied RGB and alpha of a 2160x3840 type layer, downsampled to the frame."""
    p = os.path.join(WORK, 'type', name, f'f{f:04d}.png')
    if not os.path.exists(p):
        return None
    rgba = cv2.imread(p, cv2.IMREAD_UNCHANGED).astype(np.float32) / 255.0
    rgb = cv2.cvtColor(rgba[..., :3], cv2.COLOR_BGR2RGB)
    a = rgba[..., 3:4]
    pm = np.concatenate([rgb * a, a], 2)
    pm = cv2.resize(pm, (W, H), interpolation=cv2.INTER_AREA)
    return pm[..., :3], pm[..., 3:4]


def over(disp, name, f):
    ly = layer(name, f)
    if ly is None:
        return disp
    rgb, a = ly
    return rgb + disp * (1 - a)


def grain(disp, seed):
    rng = np.random.default_rng(seed)
    g = rng.standard_normal((H, W), dtype=np.float32)
    g = cv2.GaussianBlur(g, (0, 0), 0.55)
    g *= 1.0 / (g.std() + 1e-6)
    y = disp[..., 0] * 0.2126 + disp[..., 1] * 0.7152 + disp[..., 2] * 0.0722
    amp = 0.0030 + 0.0120 * 4 * y * (1 - y)
    return np.clip(disp + (amp * g)[..., None], 0, 1)


def finished(f):
    disp = to_disp(picture(f))
    disp = over(disp, 'logo', f)
    full = over(disp, 'supers', f)
    # 28.85–29.85: everything, logo and line included, fades smoothly to black
    t = f / FPS
    if t >= END_FADE[0]:
        k = 1 - INOUT((t - END_FADE[0]) / (END_FADE[1] - END_FADE[0]))
        disp, full = disp * k, full * k
    return grain(disp, 200000 + f), grain(full, 200000 + f)


# ---------------------------------------------------------------- encoding
def enc(path, codec):
    common = ['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error',
              '-f', 'rawvideo', '-pix_fmt', 'rgb48le', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
              '-i', AUDIO, '-map', '0:v', '-map', '1:a', '-frames:v', str(N),
              '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-color_range', 'tv']
    if codec == 'preview':
        # a light preview for sharing and review: 720x1280, H.264 High, AAC 160 kb/s
        v = ['-vf', 'scale=720:1280:flags=lanczos+accurate_rnd+full_chroma_int:out_color_matrix=bt709:out_range=tv,format=yuv420p',
             '-c:v', 'libx264', '-preset', 'slow', '-profile:v', 'high', '-level:v', '4.0',
             '-crf', '21', '-maxrate', '4M', '-bufsize', '8M', '-g', '48',
             '-x264-params', 'aq-mode=3:colorprim=bt709:transfer=bt709:colormatrix=bt709',
             '-c:a', 'aac', '-b:a', '160k']
    else:
        # the final: 1080x1920 (9:16), H.264 High 4.2, 8-bit 4:2:0, 24 fps, AAC 48 kHz, fast-start (Instagram Reels ready)
        v = ['-vf', 'scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p',
             '-c:v', 'libx264', '-preset', 'slow', '-profile:v', 'high', '-level:v', '4.2',
             '-crf', '15', '-maxrate', '16M', '-bufsize', '32M', '-g', '48',
             '-x264-params', 'aq-mode=3:colorprim=bt709:transfer=bt709:colormatrix=bt709',
             '-c:a', 'aac', '-b:a', '256k']
    return subprocess.Popen(common + v + ['-ar', '48000', '-movflags', '+faststart', path], stdin=subprocess.PIPE)


def to16(img):
    return np.round(np.clip(img, 0, 1) * 65535.0).astype('<u2').tobytes()


def encode():
    os.makedirs(EXPORTS, exist_ok=True)
    outs = {k: os.path.join(EXPORTS, v) for k, v in OUTPUTS.items()}
    procs = {k: enc(p + '.part.mp4', 'preview' if k == 'preview' else 'x264') for k, p in outs.items()}
    t0 = time.time()
    for f in range(N):
        clean, full = finished(f)
        b = to16(full)
        procs['final'].stdin.write(b)
        procs['preview'].stdin.write(b)
        procs['textless'].stdin.write(to16(clean))
        if f % 48 == 0:
            print(f'frame {f}/{N}  {time.time() - t0:.0f}s', flush=True)
    for k, p in procs.items():
        p.stdin.close()
        if p.wait() != 0:
            raise RuntimeError(f'encoder for {outs[k]} failed')
        os.replace(outs[k] + '.part.mp4', outs[k])
        print('wrote', outs[k], flush=True)


def preview(frames):
    od = os.path.join(WORK, 'finish_preview')
    os.makedirs(od, exist_ok=True)
    for f in frames:
        _, full = finished(f)
        cv2.imwrite(os.path.join(od, f'f{f:04d}.jpg'), cv2.cvtColor((full * 255 + 0.5).astype(np.uint8), cv2.COLOR_RGB2BGR),
                    [cv2.IMWRITE_JPEG_QUALITY, 92])
    print('preview ->', od)


STILLS = {'S01_the_crowd': 60, 'S02A_the_difference': 140, 'S02B_the_steel_face': 170, 'S03A_wild_swann': 222,
          'S03B_garage_on_market': 264, 'S03C_seviche': 306, 'S03D_varanese': 348, 'S04A_aurevia_lens': 378,
          'S04A_aurevia_surface': 408, 'S04P_ordinary_is_easy': 436, 'S04C_excellence': 486, 'S05_steel_mark': 560,
          'S05_lockup': 680}


def stills():
    od = os.path.join(ROOT, '03_SCENE_ASSETS', 'stills_v2')
    os.makedirs(od, exist_ok=True)
    for name, f in STILLS.items():
        _, full = finished(f)
        cv2.imwrite(os.path.join(od, f'{f:04d}_{name}.png'), cv2.cvtColor((full * 65535 + 0.5).astype(np.uint16), cv2.COLOR_RGB2BGR))
    print('stills ->', od)


if __name__ == '__main__':
    a = sys.argv[1:]
    pv = next((x for x in a if x.startswith('preview=')), None)
    if pv:
        preview([int(x) for x in pv[8:].split(',')])
    if 'encode' in a:
        encode()
    if 'stills' in a:
        stills()
