"""qc.py — automated QC of the BEYOND DIGITAL deliverables.

usage: python3 qc.py            → prints the results and writes work/qc.json
                                  plus a contact sheet of each export to work/qc/

Checks, per export in 01_FINAL_EXPORTS:
  * container / codec / profile / pixel format / size / frame rate / frame count /
    duration / colour tags / audio format, against the delivery spec;
  * black frames (ffmpeg blackdetect) and frozen frames (freezedetect), reported
    as time ranges so they can be compared with the intended ones;
  * loudness of the delivered (AAC) soundtrack: integrated LUFS and true peak;
and, from the layers:
  * every super and the logo inside the Instagram Reels safe zone;
  * the on-screen copy, character for character, against the brief.
"""
import glob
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
EXPORTS = os.path.join(ROOT, '01_FINAL_EXPORTS')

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
                                         'nb_frames', 'color_range', 'color_space', 'color_transfer',
                                         'color_primaries', 'codec_tag_string')},
        'audio': {k: a.get(k) for k in ('codec_name', 'sample_rate', 'channels', 'bit_rate')},
    }


def intervals(stderr, key):
    out, start = [], None
    for line in stderr.splitlines():
        if key == 'black' and 'black_start' in line:
            m = re.search(r'black_start:([\d.]+) black_end:([\d.]+)', line)
            out.append((round(float(m.group(1)), 3), round(float(m.group(2)), 3)))
        if key == 'freeze':
            m = re.search(r'freeze_start: ([\d.]+)', line)
            if m:
                start = float(m.group(1))
            m = re.search(r'freeze_end: ([\d.]+)', line)
            if m and start is not None:
                out.append((round(start, 3), round(float(m.group(1)), 3)))
                start = None
    if key == 'freeze' and start is not None:
        out.append((round(start, 3), 'end'))
    return out


def picture_checks(path):
    r = run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-an',
             '-vf', 'scale=540:960,blackdetect=d=0.04:pix_th=0.05:pic_th=0.98,freezedetect=n=0.0005:d=0.5',
             '-f', 'null', '-'])
    return {'black': intervals(r.stderr, 'black'), 'freeze': intervals(r.stderr, 'freeze')}


def loudness(path):
    r = run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-vn', '-filter:a', 'ebur128=peak=true', '-f', 'null', '-'])
    tail = r.stderr[r.stderr.rfind('Summary:'):]
    i = re.search(r'I:\s+(-?[\d.]+) LUFS', tail)
    tp = re.search(r'Peak:\s+(-?[\d.]+) dBFS', tail)
    lra = re.search(r'LRA:\s+([\d.]+) LU', tail)
    return {'integrated_lufs': float(i.group(1)) if i else None, 'true_peak_dbtp': float(tp.group(1)) if tp else None,
            'lra_lu': float(lra.group(1)) if lra else None}


def contact(path, out, every):
    """12 x 5 sheet: every 12th frame of the 30 s versions, every 6th of the 15 s ones."""
    os.makedirs(os.path.dirname(out), exist_ok=True)
    run(['ffmpeg', '-y', '-v', 'error', '-i', path, '-vf',
         f"select='not(mod(n\\,{every}))',scale=216:384,tile=12x5", '-frames:v', '1', '-q:v', '3', out])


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


def main():
    res = {'exports': {}, 'layers': {}, 'copy': {}}
    for path in sorted(glob.glob(os.path.join(EXPORTS, '*.mp4'))):
        name = os.path.basename(path)
        spec = next((s for k, s in SPEC.items() if k in name), None)
        p = probe(path)
        v = p['video']
        ok = spec is not None and v['codec_name'] == spec['codec'] and v['width'] == spec['w'] and v['height'] == spec['h'] \
            and v['pix_fmt'] == spec['pix'] and v['r_frame_rate'] == '24/1' and int(v['nb_frames']) == round(spec['dur'] * 24) \
            and abs(p['duration_s'] - spec['dur']) < 0.05 and v['color_space'] == 'bt709' and p['audio'].get('sample_rate') == '48000'
        p['meets_spec'] = bool(ok)
        p.update(picture_checks(path))
        p['loudness'] = loudness(path)
        contact(path, os.path.join(WORK, 'qc', name.replace('.mp4', '_contact.jpg')), 12 if '30s' in name else 6)
        res['exports'][name] = p
        print(name, json.dumps(p))
    for layer in ('supers', 'logo', 'supers_cut', 'logo_cut'):
        res['layers'][layer] = safe_zone(layer)
        print(layer, res['layers'][layer])
    for version, cues in (('master', TL['type']), ('cutdown', TL['cutdown']['type'])):
        for c in cues:
            text = ' '.join(c['lines'])
            res['copy'][f"{version}/{c['id']}"] = {'text': text, 'matches_brief': text == BRIEF_COPY[c['id']]}
    res['copy']['all_match'] = all(v['matches_brief'] for v in res['copy'].values())
    print('copy matches brief:', res['copy']['all_match'])
    json.dump(res, open(os.path.join(WORK, 'qc.json'), 'w'), indent=1, ensure_ascii=False)


if __name__ == '__main__':
    main()
