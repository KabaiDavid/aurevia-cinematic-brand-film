"""qc.py — automated QC of the BEYOND THE ORDINARY deliverables.

usage: python3 edit/qc.py      → prints the results, writes work/qc_v2.json and contact sheets to ../05_PRODUCTION_DOCS/qc_v2/

Per export in 01_FINAL_EXPORTS/V2_FINAL_REVISION (version 2; version 1's checks are in commit c1260c6):
  * container, codec, profile, pixel format, size, frame rate, frame count, duration, colour tags, audio format;
  * the delivered (AAC) sound: integrated loudness and true peak (ffmpeg ebur128), and the pause
    (17.55–18.45 s, ORDINARY IS EASY. on black) measured for silence;
  * picture: only the intended blacks are black (the opening, the pause before its line, the fall to the mark, the end);
  * the textless version differs from the master only while a super is on screen.
From the timeline: the on-screen copy, character for character, against the brief.
"""
import json
import os
import re
import subprocess

import cv2
import numpy as np

PIPE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(PIPE)
WORK = os.path.join(PIPE, 'work')
TL = json.load(open(os.path.join(PIPE, 'timeline.json')))
EXPORTS = os.path.join(ROOT, '01_FINAL_EXPORTS', 'V2_FINAL_REVISION')
DOCS_QC = os.path.join(ROOT, '05_PRODUCTION_DOCS', 'qc_v2')
FPS, N, W, H = TL['fps'], int(round(TL['duration'] * TL['fps'])), TL['width'], TL['height']
NAME = 'AUREVIA_BEYOND_THE_ORDINARY_V2_30s'
FILES = {'final': f'{NAME}_FINAL_1080x1920_H264.mp4',
         'textless': f'{NAME}_TEXTLESS_1080x1920_H264.mp4',
         'preview': f'{NAME}_PREVIEW_720x1280_H264.mp4'}
SPEC = {'final': dict(vcodec='h264', pix_fmt='yuv420p', acodec='aac'),
        'textless': dict(vcodec='h264', pix_fmt='yuv420p', acodec='aac'),
        'preview': dict(vcodec='h264', pix_fmt='yuv420p', acodec='aac')}
SIZE = {'final': (W, H), 'textless': (W, H), 'preview': (720, 1280)}
BRIEF_COPY = {'T1': 'THE DIGITAL WORLD IS CROWDED.', 'T2': 'ATTENTION IS EARNED.', 'T3': 'ORDINARY IS EASY.',
              'T4': 'EXCELLENCE IS NEVER ORDINARY.', 'T5': 'DIGITAL. REDEFINED.'}
LIT = 40                      # a frame whose 20th-brightest pixel (8-bit) is under this has nothing lit
INTENDED_BLACK = [(0.0, 0.5), (17.45, 17.75), (20.6, 22.3), (29.5, 30.0)]   # the opening; the pause before its line; the fall to the mark; the end


def sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def probe(path):
    j = json.loads(sh(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-count_frames', '-of', 'json', path]).stdout)
    v = next(s for s in j['streams'] if s['codec_type'] == 'video')
    a = next(s for s in j['streams'] if s['codec_type'] == 'audio')
    return dict(vcodec=v['codec_name'], profile=v.get('profile'), pix_fmt=v['pix_fmt'], width=v['width'], height=v['height'],
                fps=v['r_frame_rate'], frames=int(v['nb_read_frames']), duration=float(j['format']['duration']),
                color=[v.get('color_primaries'), v.get('color_transfer'), v.get('color_space'), v.get('color_range')],
                acodec=a['codec_name'], sample_rate=int(a['sample_rate']), channels=a['channels'],
                abitrate=int(a.get('bit_rate', 0)), vbitrate=int(j['format']['bit_rate']), size_mb=round(os.path.getsize(path) / 2 ** 20, 2),
                faststart=None)


def faststart(path):
    with open(path, 'rb') as fh:
        head = fh.read(1 << 16)
    m, d = head.find(b'moov'), head.find(b'mdat')
    return m != -1 and (d == -1 or m < d)


def loudness(path, ss=None, t=None):
    cmd = ['ffmpeg', '-hide_banner', '-nostats']
    if ss is not None:
        cmd += ['-ss', str(ss), '-t', str(t)]
    cmd += ['-i', path, '-filter_complex', 'ebur128=peak=true', '-f', 'null', '-']
    err = sh(cmd).stderr
    tail = err[err.rfind('Summary:'):]
    i = re.search(r'I:\s+(-?[\d.]+|-inf) LUFS', tail)
    p = re.search(r'Peak:\s+(-?[\d.]+|-inf) dBFS', tail)
    return (float(i.group(1)) if i else None), (float(p.group(1)) if p else None)


def window_peak_dbfs(path, t0, t1):
    pcm = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(t0), '-t', str(t1 - t0), '-i', path, '-f', 'f32le', '-ac', '2',
                          '-ar', '48000', '-'], capture_output=True).stdout
    x = np.frombuffer(pcm, np.float32)
    return float(20 * np.log10(np.abs(x).max() + 1e-12)) if x.size else None


def frames(path, w=135, h=240):
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', path, '-vf', f'scale={w}:{h}:flags=area', '-f', 'rawvideo',
                          '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    while True:
        b = p.stdout.read(w * h * 3)
        if len(b) < w * h * 3:
            break
        yield np.frombuffer(b, np.uint8).reshape(h, w, 3)


def black_check(path, extra=()):
    unlit = []
    for i, fr in enumerate(frames(path)):
        if np.sort(fr.max(2).ravel())[-20] < LIT:
            unlit.append(i)
    t = lambda i: (i + 0.5) / FPS
    unexpected = [i for i in unlit if not any(a <= t(i) <= b + 0.5 / FPS for a, b in INTENDED_BLACK + list(extra))]
    runs, s = [], None
    for k, i in enumerate(unlit):
        if s is None:
            s = i
        if k == len(unlit) - 1 or unlit[k + 1] != i + 1:
            runs.append([round(s / FPS, 3), round((i + 1) / FPS, 3)])
            s = None
    return dict(unlit_runs_s=runs, unexpected_unlit_frames=unexpected)


def textless_check(master, textless):
    sup = [(c['in'], c['out']) for c in TL['type']]
    diff_outside = []
    for i, (a, b) in enumerate(zip(frames(master), frames(textless))):
        t = (i + 0.5) / FPS
        d = float(np.abs(a.astype(np.int16) - b.astype(np.int16)).mean())
        if d > 1.0 and not any(x - 0.1 <= t <= y + 0.35 for x, y in sup):     # supers exit over ~0.3 s after 'out'; <1 level is codec noise
            diff_outside.append([i, round(d, 2)])
    return dict(frames_differing_outside_supers=diff_outside)


def contact_sheet(path, out, every_s=0.5, cols=10, w=162, h=288):
    picks = {int(round((k * every_s + every_s / 2) * FPS)) for k in range(int(TL['duration'] / every_s))}
    tiles = []
    for i, fr in enumerate(frames(path, w, h)):
        if i in picks:
            im = cv2.cvtColor(fr, cv2.COLOR_RGB2BGR).copy()
            cv2.putText(im, f'{i / FPS:5.2f}s', (5, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (90, 90, 255), 1, cv2.LINE_AA)
            tiles.append(im)
    while len(tiles) % cols:
        tiles.append(np.zeros_like(tiles[0]))
    gap = 4
    rows = [np.hstack([np.pad(t, ((gap, gap), (gap, gap), (0, 0))) for t in tiles[r:r + cols]]) for r in range(0, len(tiles), cols)]
    cv2.imwrite(out, np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 88])


def main():
    os.makedirs(DOCS_QC, exist_ok=True)
    R = {'copy': {}}
    for c in TL['type']:
        got = ' '.join(c['lines'])
        R['copy'][c['id']] = dict(on_screen=got, brief=BRIEF_COPY[c['id']], match=got == BRIEF_COPY[c['id']])
    for k, fn in FILES.items():
        p = os.path.join(EXPORTS, fn)
        if not os.path.exists(p):
            R[k] = 'missing'
            continue
        r = probe(p)
        r['faststart'] = faststart(p)
        r['integrated_lufs'], r['true_peak_dbtp'] = loudness(p)
        r['pause_peak_dbfs'] = window_peak_dbfs(p, 17.55, 18.45)
        r.update(black_check(p, [(17.45, 18.5)] if k == 'textless' else ()))   # textless: the pause has no line, so it is all black
        sp = SPEC[k]
        r['pass'] = dict(
            format=all(r[x] == sp[x] for x in sp) and (r['width'], r['height']) == SIZE[k] and r['fps'] == f'{FPS}/1'
            and r['frames'] == N and abs(r['duration'] - TL['duration']) < 0.05 and r['sample_rate'] == 48000 and r['channels'] == 2,
            loudness=r['integrated_lufs'] is not None and -14.5 <= r['integrated_lufs'] <= -13.5,
            true_peak=r['true_peak_dbtp'] is not None and r['true_peak_dbtp'] <= -1.0,
            pause_silent=r['pause_peak_dbfs'] is None or r['pause_peak_dbfs'] < -60,
            no_unexpected_black=not r['unexpected_unlit_frames'])
        R[k] = r
        print(k, json.dumps(r, indent=1))
    m, t = (os.path.join(EXPORTS, FILES[x]) for x in ('final', 'textless'))
    if os.path.exists(m) and os.path.exists(t):
        R['textless_vs_master'] = textless_check(m, t)
        print('textless', R['textless_vs_master'])
        contact_sheet(m, os.path.join(DOCS_QC, 'contact_sheet_final_every_0.5s.jpg'))
        contact_sheet(t, os.path.join(DOCS_QC, 'contact_sheet_textless_every_0.5s.jpg'))
    print('copy', json.dumps(R['copy'], indent=1))
    json.dump(R, open(os.path.join(WORK, 'qc_v2.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
