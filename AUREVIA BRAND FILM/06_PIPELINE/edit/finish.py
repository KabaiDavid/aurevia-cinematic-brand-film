"""finish.py — conform, finish and encode BEYOND DIGITAL.

Reads timeline.json and the rendered layers in work/:
  work/render/S0102, S04A, S04B     Cycles plates (16-bit PNG, 1080x1920; S04A 900x1600)
  work/render/S03                   the showcase, already 2160x3840
  work/type/supers[_cut], logo[_cut]   transparent 2160x3840 type and logo layers
and the score in 02_AUDIO. Every frame is conformed to 2160x3840 and finished
(Lanczos upscale with light sharpening for the plates, highlight bloom in linear
light, a soft shoulder, vignette), the type and logo are composited on top, fine
monochrome grain glues it together, and the frames are piped straight into the
encoders. Picture and sound come from the same timeline, so they stay in sync by
construction.

usage: python3 finish.py [master|cutdown|all] [preview=f,f,...] [stills|layers|plates|layback]
  master    01_FINAL_EXPORTS/AUREVIA_BEYOND_DIGITAL_30s_MASTER_2160x3840_H265.mp4
            01_FINAL_EXPORTS/AUREVIA_BEYOND_DIGITAL_30s_TEXTLESS_2160x3840_H265.mp4
            01_FINAL_EXPORTS/AUREVIA_BEYOND_DIGITAL_30s_REELS_1080x1920_H264.mp4
  cutdown   01_FINAL_EXPORTS/AUREVIA_BEYOND_DIGITAL_15s_CUTDOWN_2160x3840_H265.mp4
            01_FINAL_EXPORTS/AUREVIA_BEYOND_DIGITAL_15s_CUTDOWN_REELS_1080x1920_H264.mp4
  preview=  writes finished JPG stills of those frames to work/finish_preview/<version>/
            instead of encoding (with type; add 'textless' for the clean picture).
  stills    writes the textless key stills to 03_SCENE_ASSETS/stills/.
  layers    writes the type and logo layers to 03_SCENE_ASSETS/type_layers/: VP9 WebM
            with alpha (supers on the 30 s timeline; the logo reveal from 24.0 s) and
            full-resolution transparent PNGs of each super and of the final lockup.
  plates    cuts the textless master into per-scene clips in 03_SCENE_ASSETS/plates/.
  layback   lays the current mix from 02_AUDIO onto the finished files of a version, the
            picture streams copied bit for bit: for a change to the sound alone.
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
W, H = 2160, 3840
EXPORTS = os.path.join(ROOT, '01_FINAL_EXPORTS')
AUDIO = os.path.join(ROOT, '02_AUDIO')
NAME = 'AUREVIA_BEYOND_DIGITAL'


def fr(t):
    return int(round(t * FPS))


# ---------------------------------------------------------------- the conform
# Master shots → rendered layer. All of S03 is one render whose frame 0 is 09:00.
# slip_frames: the shot shows its render that many frames later in the render's own time
# (S04-B: so that the line of light, which ramps up from zero on the hit, is lit on the hit).
RENDER_OF = {'S01-02': ('S0102', 'cg'), 'S04-A': ('S04A', 'cg'), 'S04-B': ('S04B', 'cg'), 'S05': (None, 'black')}
S03_START = min(s['start'] for s in TL['shots'] if s['id'].startswith('S03'))
MASTER = []
for s in TL['shots']:
    if s['id'].startswith('S03'):
        name, kind, origin = 'S03', 'web', S03_START
    else:
        (name, kind), origin = RENDER_OF[s['id']], s['start']
    MASTER.append((fr(s['start']), fr(s['end']), name, kind, fr(origin) - s.get('slip_frames', 0)))


def master_source(mf):
    """(render name, kind, frame within that render) for master frame mf."""
    for a, b, name, kind, origin in MASTER:
        if a <= mf < b:
            return name, kind, mf - origin
    raise ValueError(f'master frame {mf} is outside the timeline')


VERSIONS = {
    'master': {
        'frames': fr(TL['duration']),
        'audio': os.path.join(AUDIO, 'BEYOND_DIGITAL_30s_MIX_48k24.wav'),
        'supers': 'supers', 'logo': 'logo',
        # S01-02 floods white on its own (CG); S03 opens out of that white.
        'flashes': [('in', fr(S03_START), 7)],
        'outputs': {
            'full': f'{NAME}_30s_MASTER_2160x3840_H265.mp4',
            'textless': f'{NAME}_30s_TEXTLESS_2160x3840_H265.mp4',
        },
        'reels': (f'{NAME}_30s_MASTER_2160x3840_H265.mp4', f'{NAME}_30s_REELS_1080x1920_H264.mp4'),
    },
    'cutdown': {
        'frames': fr(TL['cutdown']['duration']),
        'audio': os.path.join(AUDIO, 'BEYOND_DIGITAL_15s_MIX_48k24.wav'),
        'supers': 'supers_cut', 'logo': 'logo_cut',
        # The cutdown leaves the canyon before the hall floods: a flash frame
        # carries it into S03 on the downbeat.
        'flashes': [('out', fr(4.5), 4), ('in', fr(4.5), 7)],
        'outputs': {'full': f'{NAME}_15s_CUTDOWN_2160x3840_H265.mp4'},
        'reels': (f'{NAME}_15s_CUTDOWN_2160x3840_H265.mp4', f'{NAME}_15s_CUTDOWN_REELS_1080x1920_H264.mp4'),
    },
}


def source(version, f):
    if version == 'master':
        return master_source(f)
    for seg in TL['cutdown']['segments']:
        a, b = fr(seg['start']), fr(seg['end'])
        if a <= f < b:
            if seg['src'] == 'S05':
                return None, 'black', f - a
            return master_source(fr(seg['master_in']) + f - a)
    raise ValueError(f'cutdown frame {f} is outside the cutdown')


def flash(version, f):
    """White overlay amount for frame f (0..1)."""
    a = 0.0
    for kind, at, n in VERSIONS[version]['flashes']:
        if kind == 'in' and at <= f < at + n:
            a = max(a, (1.0 - (f - at) / n) ** 2)
        if kind == 'out' and at - n <= f < at:
            a = max(a, ((f - (at - n) + 1) / n) ** 2)
    return a


# ---------------------------------------------------------------- the finish
GRADE = {                      # per source: sharpening after upscale, bloom strength
    'cg': {'sharpen': 0.35, 'bloom': 0.10},
    'web': {'sharpen': 0.0, 'bloom': 0.045},
    'black': {'sharpen': 0.0, 'bloom': 0.0},
}

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
_u, _v = (xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2)
_r = np.sqrt(0.55 * _u * _u + 0.45 * _v * _v)
_s = np.clip((_r - 0.45) / 0.8, 0, 1)
VIGNETTE = (1.0 - 0.28 * _s * _s * (3 - 2 * _s)).astype(np.float32)[..., None]
# S05: obsidian, not dead digital black: the faintest cool lift behind the mark.
_g = np.exp(-(_u * _u * 0.8 + (_v + 0.08) ** 2 * 1.6) / 0.35).astype(np.float32)[..., None]
OBSIDIAN = _g * np.array([0.0021, 0.0023, 0.0030], np.float32)   # ~7/255 at the centre
del yy, xx, _u, _v, _r, _s, _g


def to_lin(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4).astype(np.float32)


def to_disp(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055).astype(np.float32)


def load_plate(name, kind, k):
    if kind == 'black':
        return None
    p = os.path.join(WORK, 'render', name, f'f{k:04d}.png')
    img = cv2.imread(p, cv2.IMREAD_UNCHANGED)
    if img is None:
        raise FileNotFoundError(p)
    img = cv2.cvtColor(img[..., :3], cv2.COLOR_BGR2RGB)
    img = img.astype(np.float32) / (65535.0 if img.dtype == np.uint16 else 255.0)
    if img.shape[:2] != (H, W):
        img = cv2.resize(img, (W, H), interpolation=cv2.INTER_LANCZOS4)
        sh = GRADE[kind]['sharpen']
        if sh:
            img = img + sh * (img - cv2.GaussianBlur(img, (0, 0), 1.6))
    return np.clip(img, 0, 1)


def bloom(lin, strength):
    lum = lin[..., 0] * 0.2126 + lin[..., 1] * 0.7152 + lin[..., 2] * 0.0722
    w = np.clip((lum - 0.45) / 0.55, 0, 1)
    small = cv2.resize(lin * (w * w)[..., None], (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    b = 0.55 * cv2.GaussianBlur(small, (0, 0), 5) + 0.45 * cv2.GaussianBlur(small, (0, 0), 22)
    return lin + strength * cv2.resize(b, (W, H), interpolation=cv2.INTER_LINEAR)


def shoulder(x, k=0.82):
    """Identity below k, then a smooth roll-off that never quite reaches 1."""
    over = np.maximum(x - k, 0)
    return np.minimum(x, k) + (1 - k) * (1 - np.exp(-over / (1 - k)))


def picture(version, f):
    """The finished picture of frame f without type, in display space (float RGB)."""
    name, kind, k = source(version, f)
    if kind == 'black':
        lin = OBSIDIAN.copy()
    else:
        lin = to_lin(load_plate(name, kind, k))
        if GRADE[kind]['bloom']:
            lin = bloom(lin, GRADE[kind]['bloom'])
    lin = shoulder(lin * VIGNETTE)
    disp = to_disp(lin)
    a = flash(version, f)
    if a > 0:
        disp = disp + (1 - disp) * a
    return disp


def over(disp, layer_dir, f):
    p = os.path.join(WORK, 'type', layer_dir, f'f{f:04d}.png')
    if not os.path.exists(p):
        return disp
    rgba = cv2.imread(p, cv2.IMREAD_UNCHANGED)
    rgb = cv2.cvtColor(rgba[..., :3], cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    a = rgba[..., 3:4].astype(np.float32) / 255.0
    return rgb * a + disp * (1 - a)


def grain(disp, seed):
    """Fine monochrome grain, strongest in the mid-tones, almost none in deep black."""
    rng = np.random.default_rng(seed)
    g = rng.standard_normal((H, W), dtype=np.float32)
    g = cv2.GaussianBlur(g, (0, 0), 0.65)
    g *= 1.0 / (g.std() + 1e-6)
    y = disp[..., 0] * 0.2126 + disp[..., 1] * 0.7152 + disp[..., 2] * 0.0722
    amp = 0.0035 + 0.0150 * 4 * y * (1 - y)
    return np.clip(disp + (amp * g)[..., None], 0, 1)


def finished(version, f, textless=False):
    v = VERSIONS[version]
    disp = picture(version, f)
    disp = over(disp, v['logo'], f)
    seed = (1 if version == 'master' else 2) * 100000 + f
    clean = grain(disp, seed)
    if textless:
        return clean, None
    return clean, grain(over(disp, v['supers'], f), seed)


# ---------------------------------------------------------------- encoding
AAC_4K, AAC_REELS = '320k', '256k'   # always encoded from the 24-bit mix: one generation of lossy sound


def x265(path, audio, n_frames):
    vf = ('scale=out_color_matrix=bt709:out_range=tv:flags=lanczos+accurate_rnd+full_chroma_int,'
          'format=yuv420p10le')
    xp = ('crf=16:vbv-maxrate=22000:vbv-bufsize=44000:aq-mode=3:keyint=48:min-keyint=1:'
          'colorprim=bt709:transfer=bt709:colormatrix=bt709:range=limited:log-level=error')
    cmd = ['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error',
           '-f', 'rawvideo', '-pix_fmt', 'rgb48le', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
           '-i', audio, '-map', '0:v', '-map', '1:a', '-vf', vf,
           '-c:v', 'libx265', '-preset', 'slow', '-profile:v', 'main10', '-x265-params', xp,
           '-tag:v', 'hvc1', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
           '-color_range', 'tv', '-frames:v', str(n_frames),
           '-c:a', 'aac', '-b:a', AAC_4K, '-ar', '48000', '-movflags', '+faststart', path]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


def reels(src, dst, audio):
    """Instagram Reels delivery: 1080x1920 H.264 High, 8-bit 4:2:0, from the 4K master's picture and the mix
    itself (not the master's AAC, which would be a second lossy generation)."""
    cmd = ['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-i', src, '-i', audio, '-map', '0:v', '-map', '1:a',
           '-vf', 'scale=1080:1920:flags=lanczos+accurate_rnd,format=yuv420p',
           '-c:v', 'libx264', '-preset', 'slow', '-profile:v', 'high', '-level:v', '4.2',
           '-crf', '16', '-maxrate', '14M', '-bufsize', '28M', '-g', '48',
           '-x264-params', 'aq-mode=3:colorprim=bt709:transfer=bt709:colormatrix=bt709',
           '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-color_range', 'tv',
           '-c:a', 'aac', '-b:a', AAC_REELS, '-ar', '48000', '-movflags', '+faststart', dst]
    subprocess.run(cmd, check=True)


def layback(version):
    """The current mix onto every finished file of a version; the picture streams are copied, not re-encoded."""
    v = VERSIONS[version]
    for name in list(v['outputs'].values()) + [v['reels'][1]]:
        path = os.path.join(EXPORTS, name)
        hevc = name.endswith('_H265.mp4')
        cmd = ['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-i', path, '-i', v['audio'],
               '-map', '0:v', '-map', '1:a', '-c:v', 'copy', *(['-tag:v', 'hvc1'] if hevc else []),
               '-c:a', 'aac', '-b:a', AAC_4K if hevc else AAC_REELS, '-ar', '48000', '-movflags', '+faststart',
               path + '.part.mp4']
        subprocess.run(cmd, check=True)
        os.replace(path + '.part.mp4', path)
        print('laid back', path, flush=True)


def to16(img):
    return np.round(np.clip(img, 0, 1) * 65535.0).astype('<u2').tobytes()


def encode(version):
    v = VERSIONS[version]
    os.makedirs(EXPORTS, exist_ok=True)
    n = v['frames']
    outs = {k: os.path.join(EXPORTS, p) for k, p in v['outputs'].items()}
    procs = {k: x265(p + '.part.mp4', v['audio'], n) for k, p in outs.items()}
    t0 = time.time()
    for f in range(n):
        clean, full = finished(version, f)
        procs['full'].stdin.write(to16(full))
        if 'textless' in procs:
            procs['textless'].stdin.write(to16(clean))
        if f % 24 == 0:
            print(f'{version} frame {f}/{n}  {time.time() - t0:.0f}s', flush=True)
    for k, p in procs.items():
        p.stdin.close()
        if p.wait() != 0:
            raise RuntimeError(f'encoder for {outs[k]} failed')
        os.replace(outs[k] + '.part.mp4', outs[k])
        print('wrote', outs[k], flush=True)
    src, dst = (os.path.join(EXPORTS, x) for x in v['reels'])
    reels(src, dst, v['audio'])
    print('wrote', dst, flush=True)


# ---------------------------------------------------------------- stills
STILLS = [  # master frame, file name (textless)
    (60, 'S01_THE_DARKNESS_monolith'), (150, 'S02_THE_CREATION_halves_part'),
    (205, 'S02_THE_CREATION_hall_of_light'), (226, 'S03_AUREVIA_site'), (290, 'S03_havana_rumba'),
    (320, 'S03_seviche_duo'), (420, 'S04_THE_IMPACT_nave'), (508, 'S04_THE_IMPACT_mark_before_light'),
    (560, 'S04_THE_IMPACT_line_of_light'), (700, 'S05_THE_BRAND_REVEAL_end_card'),
]


LAYER_STILLS = [  # (layer, master frame, file name): each super fully on screen
    ('supers', 70, 'T1_NOTHING_GREAT_BEGINS_ORDINARY'), ('supers', 168, 'T2_VISION_PRECISION_INNOVATION'),
    ('supers', 320, 'T3_WE_CREATE_DIGITAL_EXPERIENCES'), ('supers', 450, 'T4a_WE_DONT_FOLLOW_THE_FUTURE'),
    ('supers', 545, 'T4b_WE_BUILD_IT'), ('supers', 700, 'T5_DIGITAL_REDEFINED'),
]
PLATES = [  # (first, last+1 master frame, name)
    (0, fr(9.0), 'S01-S02_THE_DARKNESS_THE_CREATION'), (fr(9.0), fr(16.0), 'S03_THE_DIGITAL_WORLD'),
    (fr(16.0), fr(20.0), 'S04A_THE_IMPACT_NAVE'), (fr(20.0), fr(24.0), 'S04B_THE_IMPACT_MARK'),
    (fr(24.0), fr(30.0), 'S05_THE_BRAND_REVEAL_logo'),
]


def rgba_frame(layer, f):
    p = os.path.join(WORK, 'type', layer, f'f{f:04d}.png')
    if not os.path.exists(p):
        return np.zeros((H, W, 4), np.uint8)
    return cv2.cvtColor(cv2.imread(p, cv2.IMREAD_UNCHANGED), cv2.COLOR_BGRA2RGBA)


def webm_alpha(path, frames):
    cmd = ['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgba',
           '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libvpx-vp9', '-pix_fmt', 'yuva420p',
           '-crf', '18', '-b:v', '0', '-row-mt', '1', '-deadline', 'good', '-cpu-used', '3',
           '-auto-alt-ref', '0', path]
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
    webm_alpha(os.path.join(out, f'{NAME}_30s_SUPERS_2160x3840_alpha.webm'),
               (rgba_frame('supers', f) for f in range(VERSIONS['master']['frames'])))
    webm_alpha(os.path.join(out, f'{NAME}_LOGO_REVEAL_from_24s_2160x3840_alpha.webm'),
               (rgba_frame('logo', f) for f in range(fr(24.0), VERSIONS['master']['frames'])))


def plates():
    out = os.path.join(ROOT, '03_SCENE_ASSETS', 'plates')
    os.makedirs(out, exist_ok=True)
    src = os.path.join(EXPORTS, VERSIONS['master']['outputs']['textless'])
    for a, b, name in PLATES:
        dst = os.path.join(out, f'{name}_textless_2160x3840_H265.mp4')
        subprocess.run(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-i', src,
                        '-vf', f'trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS', '-an',
                        '-c:v', 'libx265', '-preset', 'medium', '-pix_fmt', 'yuv420p10le', '-profile:v', 'main10',
                        '-x265-params', 'crf=19:colorprim=bt709:transfer=bt709:colormatrix=bt709:range=limited:log-level=error',
                        '-tag:v', 'hvc1', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
                        '-color_range', 'tv', '-movflags', '+faststart', dst], check=True)
        print('wrote', dst, flush=True)


def main():
    args = sys.argv[1:]
    which = next((a for a in args if a in ('master', 'cutdown', 'all')), 'all')
    versions = ['master', 'cutdown'] if which == 'all' else [which]
    prev = next((a[8:] for a in args if a.startswith('preview=')), None)
    if 'layers' in args:
        return layers()
    if 'plates' in args:
        return plates()
    if 'layback' in args:
        for version in versions:
            layback(version)
        return
    if 'stills' in args:
        out = os.path.join(ROOT, '03_SCENE_ASSETS', 'stills')
        os.makedirs(out, exist_ok=True)
        for f, name in STILLS:
            clean, _ = finished('master', f, textless=True)
            if f >= fr(24.0):   # the end card is the logo: keep its endline
                _, clean = finished('master', f)
            cv2.imwrite(os.path.join(out, f'{name}_f{f:04d}.jpg'),
                        cv2.cvtColor(np.round(clean * 255).astype(np.uint8), cv2.COLOR_RGB2BGR),
                        [cv2.IMWRITE_JPEG_QUALITY, 94])
            print('still', name)
        return
    for version in versions:
        if prev:
            out = os.path.join(WORK, 'finish_preview', version)
            os.makedirs(out, exist_ok=True)
            for f in [int(x) for x in prev.split(',')]:
                clean, full = finished(version, f, textless='textless' in args)
                img = clean if full is None else full
                cv2.imwrite(os.path.join(out, f'f{f:04d}.jpg'),
                            cv2.cvtColor(np.round(img * 255).astype(np.uint8), cv2.COLOR_RGB2BGR),
                            [cv2.IMWRITE_JPEG_QUALITY, 92])
                print('preview', version, f, flush=True)
        else:
            encode(version)


if __name__ == '__main__':
    main()
