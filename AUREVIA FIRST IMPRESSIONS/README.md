# AUREVIA — FIRST IMPRESSIONS ARE EVERYTHING.

The third AUREVIA Instagram Reel: a 30-second cinematic brand film for
**AUREVIA DEVELOPMENT TECHNOLOGIES**. It is 9:16, 30 fps, H.264, with an original score.

## What is in this folder

| Folder | Contents |
|---|---|
| `01_FINAL_EXPORTS/` | `…_REELS_1080x1920_H264.mp4`: **the file to post**. `…_MASTER_2160x3840_H265.mp4`: 4K master (HEVC Main10). `…_TEXTLESS_2160x3840_H265.mp4`: the same picture without supers (logo kept) |
| `02_AUDIO/` | Final mix (48 kHz / 24-bit WAV), loudness report, `stems/` (music, drums, sfx, brand; 32-bit float, pre-master gain applied) |
| `03_SCENE_ASSETS/` | `scene_exports/`: each scene, with and without type. `stills/`: textless key frames. `type_layers/`: supers and the logo reveal as alpha WebM, plus PNGs of each super and the final lockup. `web_captures/`: one frame of every site capture |
| `04_BRAND_ASSETS/` | The real logo source (`Logo.tsx`, copied byte-for-byte from the aurevia-website repo), brand fonts (OFL) and tokens |
| `05_PRODUCTION_DOCS/` | Treatment and production plan, QC report (measured specs, loudness, logo check, known limits), `qc/` |
| `06_PIPELINE/` | Everything needed to rebuild the film from source (see below) |
| `07_SOCIAL/` | Instagram caption, hashtags, alt text, the cover (1080×1920) and its 3:4 grid crop |

## The film

| | | |
|---|---|---|
| 0–4 s | **The opening.** A city avenue at golden hour, rising toward the tower | FIRST IMPRESSIONS MATTER. |
| 4–9 s | **The emotion.** The restaurant at the top of the tower at sunset | YOUR BRAND DESERVES MORE. |
| 9–17 s | **The digital experience.** Five real AUREVIA sites, captured live | DESIGNED TO STAND OUT. |
| 17–24 s | **The impact.** The sites on a laptop and a phone; the lights go down | BUILT TO MAKE AN IMPACT. |
| 24–27 s | **The brand statement.** Darkness and one ember on the horizon | FIRST IMPRESSIONS ARE EVERYTHING. |
| 27–30 s | **The reveal.** The light gathers into the AUREVIA mark's blue line | AUREVIA · DEVELOPMENT TECHNOLOGIES · BEYOND THE EXPECTED. |

The full treatment is in `05_PRODUCTION_DOCS/01_TREATMENT_AND_PRODUCTION_PLAN.md`.

**Delivered and measured** (`05_PRODUCTION_DOCS/02_QC_REPORT.md`):

| File | Spec | Loudness / true peak |
|---|---|---|
| Reels | 1080×1920, 30 fps, 900 frames, H.264 High 4.2, AAC 48 kHz, 59 MB | −14.1 LUFS / −2.2 dBTP |
| 4K master and textless | 2160×3840, 30 fps, HEVC Main10, 86 MB each | −14.0 LUFS / −2.0 dBTP |

## How it was made: honest notes

- **No AI video.** The Higgsfield account had 5 credits, and one 5-second clip costs 35.
  Instead, the city (S01) and restaurant (S02) are original 3D scenes path-traced in Blender
  Cycles on CPU. They were rendered at 900×1600, then upscaled and finished to 2160×3840. The
  device shots (S04) are rendered the same way. There is no stock footage.
- **Every website is real.** Each was opened in Chromium and scrolled frame by frame on a
  virtual clock, with 8 sub-frames blended per frame for true motion blur. No interface was
  mocked up or redrawn. Two notes:
  - `wild-swann-premium-website.pages.dev` (the URL in the brief) does not resolve. The site
    is live at `wild-swann-premium.pages.dev`, the URL listed in the aurevia-website
    project data, and that is what was captured.
  - `bucks-moon-garden.pages.dev` returned Cloudflare error 522 (origin down) throughout
    production. Buck's Moon Garden was captured from its own repository's committed production
    build (`site/`), served locally. It is the same code the live site serves.
- **The logo is exact.** The mark and lockup are drawn from the SVG paths and CSS in
  `Logo.tsx`, unmodified. `05_PRODUCTION_DOCS/qc/logo_check.png` compares the last frame
  of the film against that reference.
- **The music is original.** It was composed and synthesized for this film (`06_PIPELINE/audio/score.py`):
  no samples, loops or library tracks, so there is nothing to license.
- **Continuity.** Only one earlier reel was found in the repositories (*BEYOND DIGITAL*,
  `../AUREVIA BRAND FILM/`). This film keeps its type system, logo treatment, tempo and sound
  family, and deliberately changes its world: warm instead of blue, day's end instead of night.
- **Clients.** The film shows six client sites by name. Confirm each client is happy to be
  featured before posting. The sites are public, but this is the studio's advertising.

## Rebuilding (`06_PIPELINE/`)

Requirements: Python 3 with `bpy==5.3.1`, numpy, scipy, opencv-python-headless and pillow;
Node 22 with Playwright (Chromium); ffmpeg 6.

```
cd 06_PIPELINE
node capture/capture.js capture/shots.json             # real sites → work/web/<shot>/ (sub-frames)
python3 capture/blend24.py work/web/<shot> work/web/<shot>_30   # → 30 fps frames with motion blur
python3 blender/s0102_city.py -- shot=S01 w=900 h=1600 spp=16 thr=0.03   # → work/render/S01
python3 blender/s0102_city.py -- shot=S02 w=900 h=1600 spp=20 thr=0.03   # → work/render/S02
node showcase/render_showcase.js                        # → work/render/S03 (2160x3840)
python3 blender/s04_devices.py -- w=900 h=1600 spp=32   # → work/render/S04
node type/render_type.js all                            # → work/type/supers, work/type/logo
node type/render_cover.js                               # → the cover's type layer
python3 audio/score.py                                  # → 02_AUDIO
python3 edit/finish.py                                  # → work/mezzanine (CRF-14 H.264), then 01_FINAL_EXPORTS
python3 edit/finish.py stills | cover | layers | scenes # → assets
python3 edit/qc.py                                      # → 05_PRODUCTION_DOCS/qc
```

`timeline.json` is the single source of timing for picture, type and sound. `work/` holds
intermediate frames (several GB) and is not committed.
