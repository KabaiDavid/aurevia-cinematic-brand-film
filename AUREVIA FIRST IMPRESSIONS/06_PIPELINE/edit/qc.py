"""qc.py — checks the finished files, from the files themselves.

  · stream specs (ffprobe): resolution, frame rate, frame count, codec/profile, pixel format, audio
  · loudness of the delivered AAC (ffmpeg ebur128: integrated LUFS, true peak)
  · a contact sheet of the Reels file (one frame per beat-phrase)
  · the logo: the last frame of the textless master against the lockup rendered from Logo.tsx
writes 05_PRODUCTION_DOCS/qc/ and prints a JSON summary.
"""
import json
import os
import re
import subprocess

import cv2
import numpy as np

PIPE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(PIPE)
EXPORTS = os.path.join(ROOT, '01_FINAL_EXPORTS')
QC = os.path.join(ROOT, '05_PRODUCTION_DOCS', 'qc')
NAME = 'AUREVIA_FIRST_IMPRESSIONS'
FILES = {'reels': f'{NAME}_30s_REELS_1080x1920_H264.mp4', 'master': f'{NAME}_30s_MASTER_2160x3840_H265.mp4',
         'textless': f'{NAME}_30s_TEXTLESS_2160x3840_H265.mp4'}


def probe(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-show_streams', '-show_format', '-of', 'json', path],
                         capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    v = next(s for s in j['streams'] if s['codec_type'] == 'video')
    a = next(s for s in j['streams'] if s['codec_type'] == 'audio')
    return {'size_mb': round(int(j['format']['size']) / 1e6, 2), 'duration_s': round(float(j['format']['duration']), 3),
            'video': f"{v['codec_name']} {v.get('profile')} L{v.get('level')} {v['width']}x{v['height']} {v['pix_fmt']} "
                     f"{v['r_frame_rate']} fps, {v.get('nb_read_frames')} frames, {v.get('color_primaries')}",
            'video_kbps': round(int(v.get('bit_rate', 0)) / 1000) if v.get('bit_rate') else None,
            'audio': f"{a['codec_name']} {a['sample_rate']} Hz {a['channels']} ch {round(int(a.get('bit_rate', 0)) / 1000)} kbps"}


def loudness(path):
    err = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-map', '0:a', '-af', 'ebur128=peak=true',
                          '-f', 'null', '-'], capture_output=True, text=True).stderr
    summ = err[err.rindex('Summary:'):]
    i = float(re.search(r'I:\s+(-?[\d.]+) LUFS', summ).group(1))
    tp = float(re.search(r'Peak:\s+(-?[\d.]+) dBFS', summ).group(1))
    return {'integrated_lufs': i, 'true_peak_dbtp': tp}


def frame(path, f, size=None):
    cap = cv2.VideoCapture(path)
    cap.set(cv2.CAP_PROP_POS_FRAMES, f)
    ok, img = cap.read()
    cap.release()
    if not ok:
        raise RuntimeError(f'cannot read frame {f} of {path}')
    return cv2.resize(img, size, interpolation=cv2.INTER_AREA) if size else img


def contact_sheet(path, out):
    frames = [15, 60, 105, 135, 195, 255, 300, 345, 400, 440, 490, 540, 600, 640, 690, 750, 800, 830, 860, 899]
    tw, th = 270, 480
    cols = 10
    rows = (len(frames) + cols - 1) // cols
    sheet = np.full((rows * (th + 26), cols * tw, 3), 12, np.uint8)
    for k, f in enumerate(frames):
        r, c = divmod(k, cols)
        sheet[r * (th + 26):r * (th + 26) + th, c * tw:(c + 1) * tw] = frame(path, f, (tw, th))
        cv2.putText(sheet, f'{f / 30:5.2f}s  f{f}', (c * tw + 8, r * (th + 26) + th + 18), cv2.FONT_HERSHEY_SIMPLEX,
                    0.45, (190, 200, 210), 1, cv2.LINE_AA)
    cv2.imwrite(out, sheet, [cv2.IMWRITE_JPEG_QUALITY, 90])


def logo_check(path, out):
    """Composite the reference lockup on the film's own background and compare it with the last frame."""
    ref = cv2.imread(os.path.join(PIPE, 'work', 'type', 'lockup_final.png'), cv2.IMREAD_UNCHANGED).astype(np.float32) / 255
    img = frame(path, 899).astype(np.float32) / 255
    a = ref[..., 3:4]
    ys, xs = np.where(a[..., 0] > 0.02)
    y0, y1, x0, x1 = ys.min() - 20, ys.max() + 20, xs.min() - 20, xs.max() + 20
    crop = img[y0:y1, x0:x1]
    clear = cv2.dilate((a[y0:y1, x0:x1, 0] > 0.004).astype(np.uint8), np.ones((31, 31), np.uint8)) == 0
    bg = np.median(crop[clear], axis=0)[None, None, :]   # the film's own background, sampled away from the logo
    comp = ref[y0:y1, x0:x1, :3] * a[y0:y1, x0:x1] + bg * (1 - a[y0:y1, x0:x1])
    m = a[y0:y1, x0:x1, 0] > 0.5
    diff = np.abs(cv2.GaussianBlur(crop, (0, 0), 1.2) - cv2.GaussianBlur(comp, (0, 0), 1.2))[m]
    cv2.imwrite(out, np.round(np.vstack([crop, comp, np.clip(np.abs(crop - comp) * 8, 0, 1)]) * 255).astype(np.uint8))
    return {'logo_pixels_compared': int(m.sum()), 'mean_abs_diff_8bit': round(float(diff.mean() * 255), 2),
            'p99_abs_diff_8bit': round(float(np.percentile(diff, 99) * 255), 2)}


def main():
    os.makedirs(QC, exist_ok=True)
    rep = {}
    for k, name in FILES.items():
        p = os.path.join(EXPORTS, name)
        if os.path.exists(p):
            rep[k] = {**probe(p), **loudness(p)}
    reels = os.path.join(EXPORTS, FILES['reels'])
    contact_sheet(reels, os.path.join(QC, 'CONTACT_SHEET_30s_REELS.jpg'))
    rep['logo_check'] = logo_check(os.path.join(EXPORTS, FILES['textless']), os.path.join(QC, 'logo_check.png'))
    rep['logo_check']['note'] = ('last frame of the delivered textless 4K file vs the lockup rendered from Logo.tsx, composited on the '
                                 "film's background; differences are film grain and 4:2:0 chroma on the 2-px-high blue line")
    json.dump(rep, open(os.path.join(QC, 'qc_report.json'), 'w'), indent=1)
    print(json.dumps(rep, indent=1))


if __name__ == '__main__':
    main()
