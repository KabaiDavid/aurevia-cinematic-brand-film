"""finish.py — conform, grade, finish and encode AUREVIA · FIRST IMPRESSIONS ARE EVERYTHING.

Reads timeline.json and the rendered layers in work/ (every layer's frames are
numbered in master frames, 0–899 at 30 fps):
  work/render/S01  0–119      Cycles: the city at golden hour        (900x1600, 16-bit PNG)
  work/render/S02  120–269    Cycles: the restaurant at the top      (900x1600)
  work/render/S03  270–509    Chromium: the real sites, 3D showcase  (2160x3840)
  work/render/S04  510–719    Cycles: the sites on laptop and phone  (900x1600)
  S05/S06          720–899    the dark: generated here (an ember of the sunset that becomes the logo's line)
  work/type/supers, logo      transparent 2160x3840 type and logo layers (type/render_type.js)
and the score in 02_AUDIO. Every frame is conformed to 2160x3840 (Lanczos upscale and a
light sharpen for the CG plates), graded in linear light (warm highlight split, a soft
shoulder, highlight bloom, vignette, a top grad that keeps the supers legible), the type
and logo are composited on top, fine grain glues it together, and the frames are piped
straight into the encoder. Picture and sound come from the same timeline.

usage: python3 edit/finish.py [preview=f,f,...] [textless] | stills | cover | layers | scenes | layback
  (no args) work/mezzanine/…_MASTER/TEXTLESS_2160x3840_H264_mezzanine.mp4 (CRF 14), then from them:
            01_FINAL_EXPORTS/AUREVIA_FIRST_IMPRESSIONS_30s_REELS_1080x1920_H264.mp4
            01_FINAL_EXPORTS/AUREVIA_FIRST_IMPRESSIONS_30s_MASTER_2160x3840_H265.mp4
            01_FINAL_EXPORTS/AUREVIA_FIRST_IMPRESSIONS_30s_TEXTLESS_2160x3840_H265.mp4
  deliver   only the two 4K H.265 files, from the mezzanine
  preview=  finished JPGs of those frames to work/finish_preview/ (add 'textless' for the clean picture)
  stills    textless key stills to 03_SCENE_ASSETS/stills/
  cover     the Reels cover / thumbnail to 07_SOCIAL/
  layers    the type and logo layers to 03_SCENE_ASSETS/type_layers/ (PNG + VP9 alpha WebM)
  scenes    per-scene exports (with and without type) to 03_SCENE_ASSETS/scene_exports/
  layback   the current mix onto the finished files, picture streams copied bit for bit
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
N = int(round(TL['duration'] * FPS))
W, H = 2160, 3840
EXPORTS = os.path.join(ROOT, '01_FINAL_EXPORTS')
AUDIO_MIX = os.path.join(ROOT, '02_AUDIO', 'FIRST_IMPRESSIONS_30s_MIX_48k24.wav')
NAME = 'AUREVIA_FIRST_IMPRESSIONS'
MEZZ = os.path.join(WORK, 'mezzanine')   # CRF-14 H.264 masters (~60 Mbit/s): the source of every delivery file
OUT_FULL = f'{NAME}_30s_MASTER_2160x3840_H264_mezzanine.mp4'
OUT_CLEAN = f'{NAME}_30s_TEXTLESS_2160x3840_H264_mezzanine.mp4'
DELIVER_4K = {OUT_FULL: f'{NAME}_30s_MASTER_2160x3840_H265.mp4', OUT_CLEAN: f'{NAME}_30s_TEXTLESS_2160x3840_H265.mp4'}
OUT_REELS = f'{NAME}_30s_REELS_1080x1920_H264.mp4'


def fr(t):
    return int(round(t * FPS))


# ---------------------------------------------------------------- the conform
SEGMENTS = [(0, fr(4.0), 'S01', 'cg'), (fr(4.0), fr(9.0), 'S02', 'interior'), (fr(9.0), fr(17.0), 'S03', 'web'),
            (fr(17.0), fr(24.0), 'S04', 'studio'), (fr(24.0), N, None, 'dark')]


def source(f):
    for a, b, name, kind in SEGMENTS:
        if a <= f < b:
            return name, kind
    raise ValueError(f'frame {f} is outside the film')


# ---------------------------------------------------------------- grade
GRADE = {
    # sharpen after upscale · bloom · exposure trim (stops) · white balance at the top / at the bottom of the
    # frame (S01: a dusky slate sky over an amber horizon) · density at the top · saturation · contrast
    'cg':       dict(sharpen=0.30, bloom=0.12, ev=-0.30, top=(0.82, 0.92, 1.10), bottom=(1.28, 1.0, 0.62),
                     dens=0.50, sat=1.12, con=1.12, topgrad=False),
    'interior': dict(sharpen=0.30, bloom=0.13, ev=-0.15, top=(1.10, 1.0, 0.80), bottom=(1.14, 1.0, 0.76),
                     dens=0.0, sat=1.06, con=1.14, topgrad=True),
    'web':      dict(sharpen=0.0, bloom=0.035, ev=0.0, top=(1.0, 1.0, 1.0), bottom=(1.0, 1.0, 1.0),
                     dens=0.0, sat=1.0, con=1.0, topgrad=True),
    'studio':   dict(sharpen=0.25, bloom=0.06, ev=0.0, top=(1.04, 1.0, 0.94), bottom=(1.06, 1.0, 0.92),
                     dens=0.0, sat=1.0, con=1.06, topgrad=True),
    'dark':     dict(sharpen=0.0, bloom=0.0, ev=0.0, top=(1, 1, 1), bottom=(1, 1, 1), dens=0.0, sat=1.0, con=1.0,
                     topgrad=False),
}

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
_u, _v = (xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2)
_r = np.sqrt(0.55 * _u * _u + 0.45 * _v * _v)
_s = np.clip((_r - 0.45) / 0.8, 0, 1)
VIGNETTE = (1.0 - 0.30 * _s * _s * (3 - 2 * _s)).astype(np.float32)[..., None]
# a graduated filter from the top: the supers sit at 13–22 % of the height; it holds them
_y = yy / H
_w = np.clip((_y - 0.12) / 0.5, 0, 1)
VRAMP = (_w * _w * (3 - 2 * _w)).astype(np.float32)[..., None]     # 0 at the top of the frame → 1 by ~62 %
_t = np.clip((0.36 - _y) / 0.36, 0, 1)
TOPGRAD = (1.0 - 0.42 * _t * _t * (3 - 2 * _t)).astype(np.float32)[..., None]
# S05/S06: charcoal, not dead black — a faint warm horizon of the sunset, where the light comes back
_dy, _dx = (yy - 0.462 * H) / H, (xx - W / 2) / W
_emb = (np.exp(-(_dy / 0.032) ** 2 - (_dx / 0.42) ** 2)[..., None] * np.array([0.034, 0.019, 0.006], np.float32)
        + np.exp(-(_dy / 0.0035) ** 2 - (_dx / 0.30) ** 2)[..., None] * np.array([0.050, 0.030, 0.010], np.float32))
_lift = np.exp(-(_u * _u * 0.9 + (_v + 0.02) ** 2 * 1.4) / 0.4).astype(np.float32)[..., None]
CHARCOAL = _lift * np.array([0.0030, 0.0026, 0.0022], np.float32)
EMBER = _emb.astype(np.float32)
WARM = np.array([1.0, 0.86, 0.66], np.float32)   # the flash and the highlight split: champagne, never white
del yy, xx, _u, _v, _r, _s, _y, _w, _t, _emb, _lift, _dy, _dx


def to_lin(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4).astype(np.float32)


def to_disp(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055).astype(np.float32)


def smoothstep(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def load_plate(name, kind, f):
    p = os.path.join(WORK, 'render', name, f'f{f:04d}.png')
    img = cv2.imread(p, cv2.IMREAD_UNCHANGED)
    if img is None:
        raise FileNotFoundError(p)
    img = cv2.cvtColor(img[..., :3], cv2.COLOR_BGR2RGB)
    img = img.astype(np.float32) / (65535.0 if img.dtype == np.uint16 else 255.0)
    if img.shape[:2] != (H, W):
        img = cv2.resize(img, (W, H), interpolation=cv2.INTER_LANCZOS4)
        sh = GRADE[kind]['sharpen']
        if sh:
            img = img + sh * (img - cv2.GaussianBlur(img, (0, 0), 1.8))
    return np.clip(img, 0, 1)


def bloom(lin, strength):
    lum = lin[..., 0] * 0.2126 + lin[..., 1] * 0.7152 + lin[..., 2] * 0.0722
    w = np.clip((lum - 0.40) / 0.6, 0, 1)
    small = cv2.resize(lin * (w * w)[..., None], (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    b = 0.5 * cv2.GaussianBlur(small, (0, 0), 5) + 0.5 * cv2.GaussianBlur(small, (0, 0), 24)
    return lin + strength * cv2.resize(b, (W, H), interpolation=cv2.INTER_LINEAR) * WARM


def look(lin, g):
    """White balance graded down the frame, density at the top, saturation (all in linear light)."""
    top, bot = np.array(g['top'], np.float32), np.array(g['bottom'], np.float32)
    wb = top * (1 - VRAMP) + bot * VRAMP
    if g['dens']:
        wb = wb * ((1 - g['dens']) + g['dens'] * VRAMP)
    lin = lin * wb * (2 ** g['ev'])
    if g['sat'] != 1.0:
        lum = (lin * np.array([0.2126, 0.7152, 0.0722], np.float32)).sum(-1, keepdims=True)
        lin = np.maximum(lum + (lin - lum) * g['sat'], 0)
    return lin


def shoulder(x, k=0.80):
    over = np.maximum(x - k, 0)
    return np.minimum(x, k) + (1 - k) * (1 - np.exp(-over / (1 - k)))


def flash(f):
    """The S01 → S02 cut at 4.0 s happens inside a warm bloom of light (0..1)."""
    c = fr(4.0)
    if c - 5 <= f < c:
        return ((f - (c - 5) + 1) / 5) ** 2.2
    if c <= f < c + 9:
        return (1.0 - (f - c) / 9) ** 2
    return 0.0


def dark(f):
    t = f / FPS
    # the ember breathes in under the T5 line, then gathers away into the logo's warm beam at 27.0
    e = smoothstep(24.0, 25.2, t) * (1.0 - smoothstep(26.7, 27.15, t))
    return CHARCOAL + EMBER * e


def picture(f):
    """The finished picture of frame f without type, in display space (float RGB)."""
    name, kind = source(f)
    g = GRADE[kind]
    if kind == 'dark':
        lin = dark(f)
    else:
        lin = look(to_lin(load_plate(name, kind, f)), g)
        if g['bloom']:
            lin = bloom(lin, g['bloom'])
    lin = lin * VIGNETTE
    if g['topgrad']:
        lin = lin * TOPGRAD
    a = flash(f)
    if a > 0:   # in linear light: the frame overexposes into warm light, it is not a white dissolve
        lin = lin * (1 + 6 * a) + 0.9 * a * WARM
    d = to_disp(shoulder(lin))
    if g['con'] != 1.0:
        d = np.clip(0.40 + (d - 0.40) * g['con'], 0, 1)
    return d


def over(disp, layer_dir, f):
    p = os.path.join(WORK, 'type', layer_dir, f'f{f:04d}.png')
    if not os.path.exists(p):
        return disp
    rgba = cv2.imread(p, cv2.IMREAD_UNCHANGED)
    rgb = cv2.cvtColor(rgba[..., :3], cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    a = rgba[..., 3:4].astype(np.float32) / 255.0
    return rgb * a + disp * (1 - a)


def grain(disp, seed):
    rng = np.random.default_rng(seed)
    g = rng.standard_normal((H, W), dtype=np.float32)
    g = cv2.GaussianBlur(g, (0, 0), 0.7)
    g *= 1.0 / (g.std() + 1e-6)
    y = disp[..., 0] * 0.2126 + disp[..., 1] * 0.7152 + disp[..., 2] * 0.0722
    amp = 0.0030 + 0.0130 * 4 * y * (1 - y)
    return np.clip(disp + (amp * g)[..., None], 0, 1)


def finished(f, textless=False):
    """(clean, full): the logo is part of the picture; the supers are what the textless version leaves out."""
    disp = over(picture(f), 'logo', f)
    clean = grain(disp, 300000 + f)
    if textless:
        return clean, None
    return clean, grain(over(disp, 'supers', f), 300000 + f)


# ---------------------------------------------------------------- encoding
AAC_MASTER, AAC_REELS = '320k', '256k'   # both from the 24-bit mix: one generation of lossy sound
COLOR = ['-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-color_range', 'tv']


def x264_4k(path, n_frames):
    cmd = ['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error',
           '-f', 'rawvideo', '-pix_fmt', 'rgb48le', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
           '-i', AUDIO_MIX, '-map', '0:v', '-map', '1:a',
           '-vf', 'scale=out_color_matrix=bt709:out_range=tv:flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p',
           '-c:v', 'libx264', '-preset', 'slow', '-profile:v', 'high', '-level:v', '5.2', '-crf', '14',
           '-maxrate', '60M', '-bufsize', '120M', '-g', '30', '-tune', 'grain',
           '-x264-params', 'colorprim=bt709:transfer=bt709:colormatrix=bt709', *COLOR, '-frames:v', str(n_frames),
           '-c:a', 'aac', '-b:a', AAC_MASTER, '-ar', '48000', '-movflags', '+faststart', path]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


def reels(src, dst):
    """Instagram Reels: 1080x1920, 30 fps, H.264 High 4.2 8-bit 4:2:0, AAC 48 kHz, faststart."""
    cmd = ['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-i', src, '-i', AUDIO_MIX, '-map', '0:v', '-map', '1:a',
           '-vf', 'scale=1080:1920:flags=lanczos+accurate_rnd,format=yuv420p',
           '-c:v', 'libx264', '-preset', 'slow', '-profile:v', 'high', '-level:v', '4.2',
           '-crf', '15', '-maxrate', '16M', '-bufsize', '32M', '-g', '30', '-r', str(FPS),
           '-x264-params', 'aq-mode=3:colorprim=bt709:transfer=bt709:colormatrix=bt709', *COLOR,
           '-c:a', 'aac', '-b:a', AAC_REELS, '-ar', '48000', '-movflags', '+faststart', dst]
    subprocess.run(cmd, check=True)


def to16(img):
    return np.round(np.clip(img, 0, 1) * 65535.0).astype('<u2').tobytes()


def deliver_4k():
    """The 4K deliverables: HEVC Main10 at ~22 Mbit/s from the mezzanine (each file stays under 100 MB)."""
    for src, dst in DELIVER_4K.items():
        out = os.path.join(EXPORTS, dst)
        cmd = ['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-i', os.path.join(MEZZ, src), '-i', AUDIO_MIX,
               '-map', '0:v', '-map', '1:a', '-vf', 'format=yuv420p10le',
               '-c:v', 'libx265', '-preset', 'slow', '-profile:v', 'main10',
               '-x265-params', 'crf=16:vbv-maxrate=22000:vbv-bufsize=44000:aq-mode=3:keyint=30:min-keyint=1:'
                               'colorprim=bt709:transfer=bt709:colormatrix=bt709:range=limited:log-level=error',
               '-tag:v', 'hvc1', *COLOR, '-c:a', 'aac', '-b:a', AAC_MASTER, '-ar', '48000', '-movflags', '+faststart',
               out + '.part.mp4']
        subprocess.run(cmd, check=True)
        os.replace(out + '.part.mp4', out)
        print('wrote', out, flush=True)


def encode():
    os.makedirs(EXPORTS, exist_ok=True)
    os.makedirs(MEZZ, exist_ok=True)
    full, clean = os.path.join(MEZZ, OUT_FULL), os.path.join(MEZZ, OUT_CLEAN)
    pf, pc = x264_4k(full + '.part.mp4', N), x264_4k(clean + '.part.mp4', N)
    t0 = time.time()
    for f in range(N):
        c, fu = finished(f)
        pf.stdin.write(to16(fu))
        pc.stdin.write(to16(c))
        if f % 30 == 0:
            print(f'frame {f}/{N}  {time.time() - t0:.0f}s', flush=True)
    for p, path in ((pf, full), (pc, clean)):
        p.stdin.close()
        if p.wait() != 0:
            raise RuntimeError('encoder failed: ' + path)
        os.replace(path + '.part.mp4', path)
        print('wrote', path, flush=True)
    reels(full, os.path.join(EXPORTS, OUT_REELS))
    print('wrote', os.path.join(EXPORTS, OUT_REELS), flush=True)
    deliver_4k()


def layback():
    """The current mix onto the delivery files; the picture streams are copied bit for bit."""
    for name in list(DELIVER_4K.values()) + [OUT_REELS]:
        path = os.path.join(EXPORTS, name)
        cmd = ['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-i', path, '-i', AUDIO_MIX,
               '-map', '0:v', '-map', '1:a', '-c:v', 'copy', *(['-tag:v', 'hvc1'] if name.endswith('_H265.mp4') else []),
               '-c:a', 'aac', '-b:a', AAC_REELS if name == OUT_REELS else AAC_MASTER, '-ar', '48000',
               '-movflags', '+faststart', path + '.part.mp4']
        subprocess.run(cmd, check=True)
        os.replace(path + '.part.mp4', path)
        print('laid back', path, flush=True)


# ---------------------------------------------------------------- assets
STILLS = [  # master frame, name (textless)
    (20, 'S01_city_golden_hour_open'), (105, 'S01_city_the_tower'), (175, 'S02_restaurant_table'),
    (250, 'S02_restaurant_rack_focus'), (300, 'S03_varanese'), (350, 'S03_havana_rumba'), (405, 'S03_seviche'),
    (450, 'S03_bucks_moon_garden'), (490, 'S03_wild_swann'), (540, 'S04_laptop_bucks'), (595, 'S04_phone_havana'),
    (640, 'S04_laptop_nm_autotech'), (680, 'S04_laptop_and_phone'), (899, 'S06_end_card'),
]
LAYER_STILLS = [('supers', 60, 'T1_FIRST_IMPRESSIONS_MATTER'), ('supers', 200, 'T2_YOUR_BRAND_DESERVES_MORE'),
                ('supers', 320, 'T3_DESIGNED_TO_STAND_OUT'), ('supers', 600, 'T4_BUILT_TO_MAKE_AN_IMPACT'),
                ('supers', 770, 'T5_FIRST_IMPRESSIONS_ARE_EVERYTHING'), ('supers', 899, 'T6_BEYOND_THE_EXPECTED')]
SCENES = [(s['id'], fr(s['start']), fr(s['end']), s.get('name', '')) for s in TL['scenes']]


def save_jpg(path, img, q=94):
    cv2.imwrite(path, cv2.cvtColor(np.round(np.clip(img, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2BGR),
                [cv2.IMWRITE_JPEG_QUALITY, q])


def stills():
    out = os.path.join(ROOT, '03_SCENE_ASSETS', 'stills')
    os.makedirs(out, exist_ok=True)
    for f, name in STILLS:
        clean, full = finished(f)
        save_jpg(os.path.join(out, f'{name}_f{f:04d}.jpg'), full if f >= fr(27.0) else clean)
        print('still', name, flush=True)


def rgba_frame(layer, f):
    p = os.path.join(WORK, 'type', layer, f'f{f:04d}.png')
    if not os.path.exists(p):
        return np.zeros((H, W, 4), np.uint8)
    return cv2.cvtColor(cv2.imread(p, cv2.IMREAD_UNCHANGED), cv2.COLOR_BGRA2RGBA)


def webm_alpha(path, frames):
    cmd = ['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgba',
           '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libvpx-vp9', '-pix_fmt', 'yuva420p',
           '-crf', '18', '-b:v', '0', '-row-mt', '1', '-deadline', 'good', '-cpu-used', '3', '-auto-alt-ref', '0', path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for img in frames:
        p.stdin.write(img.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError('VP9 encode failed: ' + path)
    print('wrote', path, flush=True)


def layers():
    out = os.path.join(ROOT, '03_SCENE_ASSETS', 'type_layers')
    os.makedirs(out, exist_ok=True)
    for layer, f, name in LAYER_STILLS:
        cv2.imwrite(os.path.join(out, f'{name}_2160x3840.png'), cv2.cvtColor(rgba_frame(layer, f), cv2.COLOR_RGBA2BGRA))
    lock = cv2.imread(os.path.join(WORK, 'type', 'lockup_final.png'), cv2.IMREAD_UNCHANGED)
    cv2.imwrite(os.path.join(out, 'AUREVIA_lockup_final_2160x3840.png'), lock)
    webm_alpha(os.path.join(out, f'{NAME}_30s_SUPERS_2160x3840_alpha.webm'), (rgba_frame('supers', f) for f in range(N)))
    webm_alpha(os.path.join(out, f'{NAME}_LOGO_REVEAL_from_27s_2160x3840_alpha.webm'),
               (rgba_frame('logo', f) for f in range(fr(27.0), N)))


def scenes():
    out = os.path.join(ROOT, '03_SCENE_ASSETS', 'scene_exports')
    os.makedirs(out, exist_ok=True)
    for sid, a, b, nm in SCENES:
        tag = (sid + ('_' + nm.upper().replace(' ', '_').replace('—', '').replace('/', '') if nm else ''))[:60]
        for src, kind in ((OUT_FULL, 'WITH_TYPE'), (OUT_CLEAN, 'TEXTLESS')):
            dst = os.path.join(out, f'{tag}_{kind}_1080x1920_H264.mp4')
            subprocess.run(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-i', os.path.join(MEZZ, src),
                            '-vf', f'trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS,scale=1080:1920:flags=lanczos',
                            '-af', f'atrim=start={a / FPS}:end={b / FPS},asetpts=PTS-STARTPTS',
                            '-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-pix_fmt', 'yuv420p', *COLOR,
                            '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', dst], check=True)
            print('wrote', dst, flush=True)


def cover(f=None):
    """The Reels cover: the tower at golden hour (S01), the film's line, the lockup. 1080x1920 and a 1080x1440 grid crop."""
    out = os.path.join(ROOT, '07_SOCIAL')
    os.makedirs(out, exist_ok=True)
    base = picture(fr(3.0) if f is None else f)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    scrim = np.exp(-(((yy - 2 * 1530) / 330.0) ** 2) - ((xx - W / 2) / 900.0) ** 2)[..., None]
    base = base * (1 - 0.55 * scrim)          # a soft shade behind the lockup, so the descriptor reads over the street
    for lay in ('_cover_supers.png', '_cover_logo.png'):     # type/render_cover.js
        rgba = cv2.imread(os.path.join(WORK, 'type', lay), cv2.IMREAD_UNCHANGED)
        rgb = cv2.cvtColor(rgba[..., :3], cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        a = rgba[..., 3:4].astype(np.float32) / 255.0
        base = rgb * a + base * (1 - a)
    img = grain(base, 999)
    full = cv2.resize(img, (1080, 1920), interpolation=cv2.INTER_AREA)
    save_jpg(os.path.join(out, f'{NAME}_COVER_1080x1920.jpg'), full, 95)
    y0 = (1920 - 1440) // 2
    save_jpg(os.path.join(out, f'{NAME}_COVER_GRID_1080x1440.jpg'), full[y0:y0 + 1440], 95)
    print('wrote covers to', out)


def main():
    args = sys.argv[1:]
    prev = next((a[8:] for a in args if a.startswith('preview=')), None)
    if 'layers' in args:
        return layers()
    if 'scenes' in args:
        return scenes()
    if 'layback' in args:
        return layback()
    if 'deliver' in args:
        return deliver_4k()
    if 'stills' in args:
        return stills()
    cv = next((a for a in args if a.startswith('cover')), None)
    if cv:
        return cover(int(cv[6:]) if cv.startswith('cover=') else None)
    if prev:
        out = os.path.join(WORK, 'finish_preview')
        os.makedirs(out, exist_ok=True)
        for f in [int(x) for x in prev.split(',')]:
            clean, full = finished(f, textless='textless' in args)
            save_jpg(os.path.join(out, f'f{f:04d}.jpg'), clean if full is None else full, 90)
            print('preview', f, flush=True)
        return
    encode()


if __name__ == '__main__':
    main()
