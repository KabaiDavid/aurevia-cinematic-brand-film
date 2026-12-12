"""qc.py — automated QC of the BEYOND DIGITAL deliverables.

usage: python3 qc.py            → prints the results, writes work/qc.json and work/qc_tables.md,
                                  and a contact sheet of each export to work/qc/

Checks, per export in 01_FINAL_EXPORTS:
  * container / codec / pixel format / size / frame rate / frame count / duration /
    colour tags / audio format, against the delivery spec;
  * black frames, two ways: ffmpeg blackdetect (the broadcast-QC measure; it also
    counts a dark frame with a small logo on it as black), and "empty" frames, in
    which nothing at all is lit: those must fall inside the intended cuts to black;
  * white frames: only the intended whiteout / flash transitions;
  * static runs (no frame of the next half second departs from the first, measured
    over the parts of the frame that hold picture, so that a logo animating on black
    counts as much as a moving camera, with a threshold three times the change grain
    alone gives): only the holds of the end card;
  * the delivered (AAC) soundtrack, against the delivery spec (-14 LUFS +-0.5 LU, true
    peak at most -1 dBTP, sync within EBU R37): integrated loudness and true peak, the
    silence under the cut to black, and sync where it can be measured exactly: the film's
    first sound against its first light, and the brand sound against the first
    frame of the logo reveal (both come out of digital silence and black);
  * textless version: identical to the master except where a super is on screen;
and, from the layers:
  * the film's settled logo against the logo rendered straight from the website's own
    component (edit/logo_reference.js): same pixels, same place;
  * every super and the logo inside the Instagram Reels safe zone;
  * the on-screen copy, character for character, against the brief.
"""
import glob
import json
import os
import re
import shutil
import subprocess

import cv2
import numpy as np

PIPE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(PIPE)
WORK = os.path.join(PIPE, 'work')
TL = json.load(open(os.path.join(PIPE, 'timeline.json')))
EXPORTS = os.path.join(ROOT, '01_FINAL_EXPORTS')
DOCS_QC = os.path.join(ROOT, '05_PRODUCTION_DOCS', 'qc')     # images the QC report shows
FPS = 24
LIT = 40          # 8-bit full range: a frame whose 20th-brightest pixel is below this has nothing lit
LIT_CELL = 16     # a cell of the 135 x 240 image whose mean is above this holds picture
STILL = 1.0       # the most any frame of the next half second departs from a frame (mean over the cells that hold
                  # picture, 8-bit levels), below which a picture is static: grain alone gives about 0.34, the film's
                  # slowest moment before the logo about 3

SOUND_SPEC = dict(lufs=(-14.5, -13.5), true_peak_max=-1.0, silence_max_dbfs=-60.0, sync_ms=(-40.0, 60.0))
# for every delivered file, not only the WAV mix: the cut to black silent, the sound at most 40 ms early, 60 ms late

BRIEF_COPY = {   # exactly as the brief gives it (the apostrophe set typographically)
    'T1': 'NOTHING GREAT BEGINS ORDINARY.', 'T2a': 'VISION.', 'T2b': 'PRECISION.', 'T2c': 'INNOVATION.',
    'T3': 'WE CREATE DIGITAL EXPERIENCES.', 'T4a': 'WE DON\u2019T FOLLOW THE FUTURE.', 'T4b': 'WE BUILD IT.',
    'T5': 'DIGITAL, REDEFINED.',
}
SPEC = {
    '_MASTER_': dict(codec='hevc', w=2160, h=3840, pix='yuv420p10le', dur=30.0),
    '_TEXTLESS_': dict(codec='hevc', w=2160, h=3840, pix='yuv420p10le', dur=30.0),
    '_30s_REELS_': dict(codec='h264', w=1080, h=1920, pix='yuv420p', dur=30.0),
    '_15s_CUTDOWN_2160': dict(codec='hevc', w=2160, h=3840, pix='yuv420p10le', dur=15.0),
    '_CUTDOWN_REELS_': dict(codec='h264', w=1080, h=1920, pix='yuv420p', dur=15.0),
}


def landed(a, b, x1=0.16, x2=0.3):
    """When an element arriving from a to b on the type page's OUT ease, cubic-bezier(0.16, 1, 0.3, 1), has covered
    99 % of its travel: its y is 1 - (1 - s)^3, so that is at s = 1 - 0.01^(1/3), 62 % of the way through its time."""
    s = 1 - 0.01 ** (1 / 3)
    return a + (3 * (1 - s) ** 2 * s * x1 + 3 * (1 - s) * s ** 2 * x2 + s ** 3) * (b - a)


def intended(version):
    """Where the picture is meant to be empty, white or still, and the sound silent (seconds)."""
    # sync: (moment, where to look for the first sound after it, where to look for the first light)
    if version == 'master':
        sc, lg = TL['sound_cues'], TL['logo']
        white = [(8.4, 9.3)]                  # S02 floods the hall with light; S03 opens out of the white
        empty = [(0.0, sc['ignition'])]       # the film opens on black: light and sound arrive together
        sync = [('opening', 0.0, 0.0)]
    else:
        sc, lg = TL['cutdown']['sound_cues'], TL['cutdown']['logo']
        white = [(4.3, 4.85)]                 # the flash frame into S03
        empty, sync = [], []
    empty.append((sc['silence'], sc['brand_sound']))      # the cut to black before the logo
    sync.append(('brand reveal', sc['silence'] + 0.1, sc['silence']))
    return {'empty': empty, 'white': white, 'sync': sync,
            'still': empty + [(landed(*lg['sub_in']), lg['hold_until'])],   # and the end card, held to be read, once built
            'silence': (sc['silence'], sc['brand_sound']), 'brand_sound': sc['brand_sound']}


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def probe(path):
    j = json.loads(run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', path]).stdout)
    v = next(s for s in j['streams'] if s['codec_type'] == 'video')
    a = next((s for s in j['streams'] if s['codec_type'] == 'audio'), {})
    return {
        'size_mb': round(int(j['format']['size']) / 1e6, 1),
        'bitrate_mbps': round(int(j['format']['bit_rate']) / 1e6, 2),
        'duration_s': round(float(j['format']['duration']), 3),
        'video': {k: v.get(k) for k in ('codec_name', 'profile', 'pix_fmt', 'width', 'height', 'r_frame_rate',
                                         'nb_frames', 'start_time', 'color_range', 'color_space', 'color_transfer',
                                         'color_primaries', 'codec_tag_string')},
        'audio': {k: a.get(k) for k in ('codec_name', 'sample_rate', 'channels', 'bit_rate', 'start_time')},
    }


def runs(mask):
    """[(first, last+1)] of the True runs in a boolean array."""
    out, start = [], None
    for i, m in enumerate(list(mask) + [False]):
        if m and start is None:
            start = i
        if not m and start is not None:
            out.append((start, i))
            start = None
    return out


def secs(frame_runs):
    return [(round(a / FPS, 3), round(b / FPS, 3)) for a, b in frame_runs]


def inside(r, windows, slack=0.1):
    return any(a - slack <= r[0] and r[1] <= b + slack for a, b in windows)


def blackdetect(path):
    r = run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-an',
             '-vf', 'scale=540:960,blackdetect=d=0.04:pix_th=0.05:pic_th=0.98', '-f', 'null', '-'])
    return [(round(float(a), 3), round(float(b), 3))
            for a, b in re.findall(r'black_start:([\d.]+) black_end:([\d.]+)', r.stderr)]


def frames(path, w=540, h=960):
    """Decoded luma, 8 bit full range, at w x h."""
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', path, '-an', '-vf',
                          f'scale={w}:{h}:flags=area:out_range=pc,format=gray', '-f', 'rawvideo', '-'],
                         stdout=subprocess.PIPE)
    n = w * h
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(h, w)
    p.wait()


def picture(path, version):
    """Empty, white and static frames, from the decoded picture."""
    top, mean, fine = [], [], []
    for y in frames(path):
        flat = y.ravel()
        top.append(float(np.partition(flat, flat.size - 20)[flat.size - 20]))   # the 20th-brightest pixel
        mean.append(float(flat.mean()))
        fine.append(y.reshape(240, 4, 135, 4).mean(axis=(1, 3), dtype=np.float32))
    top, mean, fine = np.array(top), np.array(mean), np.stack(fine)
    k = FPS // 2

    def lag(j):   # frame f against frame f + j, averaged over the cells that hold picture in either frame
        held = np.maximum(fine[j:], fine[:-j]) > LIT_CELL
        return (np.abs(fine[j:] - fine[:-j]) * held).sum(axis=(1, 2)) / np.maximum(held.sum(axis=(1, 2)), 1)
    # the most the picture departs from frame f within the next half second, so that a passing highlight counts
    change = np.max([lag(j)[:len(fine) - k] for j in range(1, k + 1)], axis=0)
    still = np.zeros(len(top), bool)
    for f in np.nonzero(change < STILL)[0]:
        still[f:f + k + 1] = True
    want = intended(version)
    empty, white, static = secs(runs(top < LIT)), secs(runs(mean > 0.85 * 255)), secs(runs(still))
    return {
        'empty_frames': empty,
        'empty_unintended': [r for r in empty if not inside(r, want['empty'])],
        'white_frames': white,
        'white_unintended': [r for r in white if not inside(r, want['white'])],
        'static_runs': static,
        'static_unintended': [r for r in static if not inside(r, want['still'])],
        'change_over_half_second_levels': {q: round(float(np.percentile(change, p)), 2)
                                           for q, p in (('p5', 5), ('median', 50), ('p95', 95))},
        'first_light_s': {name: next((round(f / FPS, 4) for f in range(len(top)) if f / FPS >= at and top[f] >= LIT), None)
                          for name, _, at in want['sync']},
    }, fine


def sound(path, version, first_light):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-vn', '-f', 'f32le', '-acodec', 'pcm_f32le',
                        '-ar', '48000', '-'], capture_output=True)
    x = np.abs(np.frombuffer(r.stdout, np.float32).reshape(-1, 2)).max(axis=1)
    sr, want = 48000, intended(version)
    a, b = want['silence']
    quiet = x[int((a + 0.02) * sr):int((b - 0.02) * sr)]
    sync = {}
    for name, at, _ in want['sync']:            # the first sample above -40 dBFS, against the first lit frame
        above = np.nonzero(x[int(at * sr):] > 10 ** (-40 / 20))[0]
        heard = (int(at * sr) + above[0]) / sr if len(above) else None
        seen = first_light.get(name)
        sync[name] = {'first_sound_s': None if heard is None else round(heard, 4), 'first_light_s': seen,
                      'sound_minus_picture_ms': None if heard is None or seen is None else round((heard - seen) * 1000, 1)}
    lr = run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-vn', '-filter:a', 'ebur128=peak=true', '-f', 'null', '-'])
    tail = lr.stderr[lr.stderr.rfind('Summary:'):]
    i = re.search(r'I:\s+(-?[\d.]+) LUFS', tail)
    tp = re.search(r'Peak:\s+(-?[\d.]+) dBFS', tail)
    lra = re.search(r'LRA:\s+([\d.]+) LU', tail)
    return {
        'decoded_duration_s': round(len(x) / sr, 3),
        'integrated_lufs': float(i.group(1)) if i else None,
        'true_peak_dbtp': float(tp.group(1)) if tp else None,
        'lra_lu': float(lra.group(1)) if lra else None,
        'silence_window_s': [a, b],
        'silence_peak_dbfs': round(float(20 * np.log10(quiet.max() + 1e-12)), 1) if len(quiet) else None,
        'brand_sound_vs_cue_ms': (None if sync['brand reveal']['first_sound_s'] is None
                                  else round((sync['brand reveal']['first_sound_s'] - want['brand_sound']) * 1000, 1)),
        'sync': sync,
    }


def contact(path, out, every):
    """12 x 5 sheet: every 12th frame of the 30 s versions, every 6th of the 15 s ones."""
    os.makedirs(os.path.dirname(out), exist_ok=True)
    run(['ffmpeg', '-y', '-v', 'error', '-i', path, '-vf',
         f"select='not(mod(n\\,{every}))',scale=216:384,tile=12x5", '-frames:v', '1', '-q:v', '3', out])


def textless_check(master, textless):
    """Where the textless version differs from the master, a super must be on screen, and vice versa."""
    diff = np.abs(master - textless).max(axis=(1, 2))
    alpha = np.zeros(len(diff))
    for f in range(len(diff)):
        p = os.path.join(WORK, 'type', 'supers', f'f{f:04d}.png')
        if os.path.exists(p):
            alpha[f] = cv2.imread(p, cv2.IMREAD_UNCHANGED)[..., 3].max() / 255
    none, full = alpha < 0.02, alpha > 0.5
    return {
        'frames_differing_without_a_super': secs(runs(none & (diff > 6))),
        'frames_with_a_super_but_no_difference': secs(runs(full & (diff <= 6))),
        'max_difference_without_a_super_levels': round(float(diff[none].max()), 2) if none.any() else None,
        'min_difference_with_a_super_levels': round(float(diff[full].min()), 2) if full.any() else None,
    }


def logo_check():
    """The film's settled lockup (master and cutdown) against the website component rendered at the same size."""
    node = shutil.which('node') or '/opt/node22/bin/node'
    r = run([node, os.path.join(PIPE, 'edit', 'logo_reference.js')])
    if r.returncode != 0:
        return {'error': r.stderr[-400:]}
    rd = lambda p: cv2.imread(p, cv2.IMREAD_UNCHANGED).astype(np.float32) / 255
    pm = lambda a: a[..., :3] * a[..., 3:]
    box = lambda a: tuple(int(v) for v in (lambda ys, xs: (ys.min(), ys.max(), xs.min(), xs.max()))(*np.nonzero(a[..., 3] > 0.03)))
    ref = rd(os.path.join(WORK, 'qc', 'logo_reference.png'))
    out = {}
    for version, f in (('master', 'lockup_final.png'), ('cutdown', 'lockup_final_cut.png')):
        film = rd(os.path.join(WORK, 'type', f))
        d = np.abs(pm(ref) - pm(film)).max(axis=2)
        mr, mf = ref[..., 3] > 0.5, film[..., 3] > 0.5
        out[version] = {'same_bounding_box': box(ref) == box(film), 'bounding_box_px': box(film),
                        'alpha_iou': round(float((mr & mf).sum() / (mr | mf).sum()), 5),
                        'mean_difference': float(f'{d.mean():.2e}'), 'lockup_pixels': int(mr.sum()),
                        'pixels_off_by_more_than_5pct': int((d > 0.05).sum())}
        if version == 'master':      # reference, film, difference x 8: for the report
            y0, y1, x0, x1 = box(ref)
            y0, y1, x0, x1 = y0 - 30, y1 + 31, x0 - 30, x1 + 31
            bg = np.array([8, 6, 5], np.float32) / 255           # obsidian #050608 (BGR)
            on = lambda a: pm(a)[y0:y1, x0:x1] + bg * (1 - a[y0:y1, x0:x1, 3:])
            diff = np.repeat(np.clip(d[y0:y1, x0:x1, None] * 8, 0, 1), 3, axis=2)
            rows = []
            for img, label in ((on(ref), 'website component (Logo.tsx), rendered at the film size'),
                               (on(film), 'the film: settled lockup'), (diff, 'difference x 8')):
                img = (img * 255).round().astype(np.uint8)
                cv2.putText(img, label, (12, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (150, 150, 150), 1, cv2.LINE_AA)
                rows += [img, np.full((6, img.shape[1], 3), 60, np.uint8)]
            os.makedirs(DOCS_QC, exist_ok=True)
            cv2.imwrite(os.path.join(DOCS_QC, 'logo_check.png'), np.vstack(rows[:-1]))
    return out


def safe_zone(layer_dir):
    """Union of the alpha bounding boxes of all frames in a type layer, as fractions of the frame."""
    files = sorted(glob.glob(os.path.join(WORK, 'type', layer_dir, 'f*.png')))
    y0 = x0 = 1e9
    y1 = x1 = -1
    for f in files:
        a = cv2.imread(f, cv2.IMREAD_UNCHANGED)[..., 3]
        ys, xs = np.nonzero(a > 8)
        if len(ys):
            y0, y1, x0, x1 = min(y0, ys.min()), max(y1, ys.max()), min(x0, xs.min()), max(x1, xs.max())
    if y1 < 0:
        return None
    h, w = 3840, 2160
    return {'frames': len(files), 'top_pct': round(100 * y0 / h, 1), 'bottom_pct': round(100 * (y1 + 1) / h, 1),
            'left_pct': round(100 * x0 / w, 1), 'right_pct': round(100 * (x1 + 1) / w, 1),
            'inside_reels_safe_zone': bool(y0 / h >= 0.14 and (y1 + 1) / h <= 0.65 and x0 / w >= 0.08 and (x1 + 1) / w <= 0.92)}


def tables(res):
    """The measured results as Markdown tables, for the QC report."""
    fmt = lambda rs: ', '.join(f'{a}–{b} s' for a, b in rs) or 'none'
    sign = lambda v: 'n/a' if v is None else f'{v:+.1f} ms'
    L = ['| Export | Spec | Size | Video | Frames | Duration | Colour | Audio |', '| --- | --- | --- | --- | --- | --- | --- | --- |']
    for n, p in res['exports'].items():
        v, a = p['video'], p['audio']
        L.append(f"| `{n}` | {'pass' if p['meets_spec'] else '**FAIL**'} | {p['size_mb']} MB, {p['bitrate_mbps']} Mb/s | "
                 f"{v['codec_name']} {v['profile']}, {v['pix_fmt']}, {v['width']}×{v['height']}, {v['r_frame_rate']} fps | "
                 f"{v['nb_frames']} | {p['duration_s']} s | {v['color_primaries']}/{v['color_transfer']}/{v['color_space']}, {v['color_range']} | "
                 f"{a['codec_name']} {int(a['bit_rate']) // 1000} kb/s, {a['sample_rate']} Hz, {a['channels']} ch |")
    L += ['', '| Export | Spec | Loudness | True peak | Silence under the cut to black | Brand sound against its cue | '
          'Sync: first sound against first light (+ = sound later) |', '| --- | --- | --- | --- | --- | --- | --- |']
    for n, p in res['exports'].items():
        s = p['sound']
        sy = '; '.join(f"{k}: {sign(v['sound_minus_picture_ms'])} ({v['first_sound_s']} s / {v['first_light_s']} s)"
                       for k, v in s['sync'].items())
        L.append(f"| `{n}` | {'pass' if p['sound_meets_spec'] else '**FAIL**'} | {s['integrated_lufs']} LUFS (LRA {s['lra_lu']} LU) | {s['true_peak_dbtp']} dBTP | "
                 f"{s['silence_window_s'][0]}–{s['silence_window_s'][1]} s: peak {s['silence_peak_dbfs']} dBFS | "
                 f"{sign(s['brand_sound_vs_cue_ms'])} | {sy} |")
    L += ['', '| Export | Empty frames (nothing lit) | ffmpeg blackdetect | White frames | Static ≥ 0.5 s | Unintended |',
          '| --- | --- | --- | --- | --- | --- |']
    for n, p in res['exports'].items():
        q = p['picture']
        bad = q['empty_unintended'] + q['white_unintended'] + q['static_unintended']
        L.append(f"| `{n}` | {fmt(q['empty_frames'])} | {fmt(p['blackdetect'])} | {fmt(q['white_frames'])} | "
                 f"{fmt(q['static_runs'])} | {'**' + fmt(bad) + '**' if bad else 'none'} |")
    if 'textless_vs_master' in res:
        t = res['textless_vs_master']
        L += ['', '| Textless against master | Result |', '| --- | --- |',
              f"| Frames that differ with no super on screen | {fmt(t['frames_differing_without_a_super'])} "
              f"(largest difference there: {t['max_difference_without_a_super_levels']} levels) |",
              f"| Frames with a super on screen that do not differ | {fmt(t['frames_with_a_super_but_no_difference'])} "
              f"(smallest difference there: {t['min_difference_with_a_super_levels']} levels) |"]
    if 'logo' in res and 'error' not in res['logo']:
        L += ['', '| Logo against the website component | Same bounding box | Alpha overlap (IoU) | Mean difference | Pixels off by > 5 % |',
              '| --- | --- | --- | --- | --- |']
        for k, g in res['logo'].items():
            L.append(f"| {k} | {'yes' if g['same_bounding_box'] else '**NO**'} {g['bounding_box_px']} | {g['alpha_iou']} | "
                     f"{g['mean_difference']} | {g['pixels_off_by_more_than_5pct']} of {g['lockup_pixels']} |")
    L += ['', '| Layer | Frames | Top | Bottom | Left | Right | Inside the Reels safe zone |', '| --- | --- | --- | --- | --- | --- | --- |']
    for k, z in res['layers'].items():
        L.append(f"| `{k}` | {z['frames']} | {z['top_pct']}% | {z['bottom_pct']}% | {z['left_pct']}% | {z['right_pct']}% | "
                 f"{'yes' if z['inside_reels_safe_zone'] else '**NO**'} |")
    L += ['', '| Cue | On screen | Matches the brief |', '| --- | --- | --- |']
    for k, c in res['copy'].items():
        if k != 'all_match':
            L.append(f"| {k} | {c['text']} | {'yes' if c['matches_brief'] else '**NO**'} |")
    return '\n'.join(L) + '\n'


def main():
    res = {'exports': {}, 'layers': {}, 'copy': {}}
    fine = {}
    for path in sorted(glob.glob(os.path.join(EXPORTS, '*.mp4'))):
        name = os.path.basename(path)
        if name.endswith('.part.mp4'):
            continue
        version = 'cutdown' if '_15s_' in name else 'master'
        spec = next((s for k, s in SPEC.items() if k in name), None)
        p = probe(path)
        v = p['video']
        ok = spec is not None and v['codec_name'] == spec['codec'] and v['width'] == spec['w'] and v['height'] == spec['h'] \
            and v['pix_fmt'] == spec['pix'] and v['r_frame_rate'] == '24/1' and int(v['nb_frames']) == round(spec['dur'] * FPS) \
            and abs(p['duration_s'] - spec['dur']) < 0.05 and v['color_space'] == 'bt709' and p['audio'].get('sample_rate') == '48000'
        p['meets_spec'] = bool(ok)
        p['blackdetect'] = blackdetect(path)
        p['picture'], th = picture(path, version)
        if '_MASTER_' in name or '_TEXTLESS_' in name:
            fine[name] = th
        p['sound'] = s = sound(path, version, p['picture']['first_light_s'])
        within = lambda v, lo, hi: v is not None and lo <= v <= hi
        p['sound_meets_spec'] = bool(
            within(s['integrated_lufs'], *SOUND_SPEC['lufs']) and within(s['true_peak_dbtp'], -99, SOUND_SPEC['true_peak_max'])
            and within(s['silence_peak_dbfs'], -999, SOUND_SPEC['silence_max_dbfs'])
            and all(within(v['sound_minus_picture_ms'], *SOUND_SPEC['sync_ms']) for v in s['sync'].values()))
        sheet = os.path.join(WORK, 'qc', name.replace('.mp4', '_contact.jpg'))
        contact(path, sheet, 12 if '30s' in name else 6)
        if '_MASTER_' in name or '_15s_CUTDOWN_2160' in name:
            os.makedirs(DOCS_QC, exist_ok=True)
            shutil.copyfile(sheet, os.path.join(DOCS_QC, 'CONTACT_SHEET_' + ('30s_MASTER' if '_MASTER_' in name else '15s_CUTDOWN') + '.jpg'))
        res['exports'][name] = p
        print(name, json.dumps(p), flush=True)
    m = next((k for k in fine if '_MASTER_' in k), None)
    t = next((k for k in fine if '_TEXTLESS_' in k), None)
    if m and t:
        res['textless_vs_master'] = textless_check(fine[m], fine[t])
        print('textless vs master', res['textless_vs_master'], flush=True)
    res['logo'] = logo_check()
    print('logo', res['logo'], flush=True)
    for layer in ('supers', 'logo', 'supers_cut', 'logo_cut'):
        res['layers'][layer] = safe_zone(layer)
        print(layer, res['layers'][layer], flush=True)
    for version, cues in (('master', TL['type']), ('cutdown', TL['cutdown']['type'])):
        for c in cues:
            text = ' '.join(c['lines'])
            res['copy'][f"{version}/{c['id']}"] = {'text': text, 'matches_brief': text == BRIEF_COPY[c['id']]}
    res['copy']['all_match'] = all(v['matches_brief'] for k, v in res['copy'].items() if k != 'all_match')
    print('copy matches brief:', res['copy']['all_match'])
    json.dump(res, open(os.path.join(WORK, 'qc.json'), 'w'), indent=1, ensure_ascii=False)
    open(os.path.join(WORK, 'qc_tables.md'), 'w').write(tables(res))


if __name__ == '__main__':
    main()
