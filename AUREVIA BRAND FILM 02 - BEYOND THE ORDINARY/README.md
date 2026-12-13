# AUREVIA — BEYOND THE ORDINARY.
**The second official brand film for AUREVIA DEVELOPMENT TECHNOLOGIES.** A 30-second vertical film for Instagram Reels (9:16), with a 10-bit master and a textless version.

> *The digital world is crowded. Attention is earned. Ordinary is easy.* — *Excellence is not.* AUREVIA — Development Technologies. *Digital, redefined.*

## What is in this folder

| Folder | Contents |
| --- | --- |
| `01_FINAL_EXPORTS/` | **`AUREVIA_BEYOND_THE_ORDINARY_30s_REELS_1080x1920_H264.mp4`**: **the Instagram Reels upload.** 1080×1920, 24 fps, H.264 High 4.2, 8-bit 4:2:0, Rec.709, AAC 256 kb/s 48 kHz, fast-start.<br>**`…_MASTER_1080x1920_H265_10bit.mp4`**: the master. HEVC Main10, AAC 320 kb/s.<br>**`…_TEXTLESS_1080x1920_H265_10bit.mp4`**: no supers; keeps the logo and the score. |
| `02_AUDIO/` | The final mix (WAV, 48 kHz / 24-bit): **−14 LUFS integrated, −2.5 dBTP**. Stems (music, drums, SFX, brand sound; 32-bit float) and the loudness report. |
| `03_SCENE_ASSETS/stills/` | 16-bit PNG key frames of every shot. |
| `04_BRAND_ASSETS/` | The AUREVIA mark and lockup exactly as defined in the website's code, the brand tokens, and the two brand typefaces (SIL Open Font Licence). The same assets as film 01. |
| `05_PRODUCTION_DOCS/` | `01_TREATMENT_AND_PRODUCTION_PLAN.md`: the idea, how it differs from film 01, and the scene-by-scene plan.<br>`02_QC_REPORT.md`: the final quality control.<br>`qc/`: contact sheets (a frame every half second). |
| `06_PIPELINE/` | Everything needed to rebuild every frame and every sample: see below. |

## The film

| | Time | Picture | Super |
| --- | --- | --- | --- |
| **S01 · The crowd** | 0–4 s | Darkness. A silver horizon breathes in behind an endless field of identical graphite columns; a line of light sweeps across thousands of identical tops. | THE DIGITAL WORLD / IS CROWDED. |
| **S02 · The difference** | 4–8 s | One column, machined in mirror-polished steel, rises out of the crowd, and the light finds only it. Cut to a macro of its machined face; a line of light crosses it and carries the picture into the work. | ATTENTION / IS EARNED. |
| **S03 · The experience** | 8–16 s | Real AUREVIA websites, filmed as physical objects with a lens, depth of field and parallax: **Wild Swann** (luxury hospitality), **80/20 at Kaelin's** and **Grind** (restaurants), **Garage on Market**'s car sculpture (automotive), **AUREVIA** itself (premium business). | — |
| **S04 · The craft** | 16–22 s | Molly Malone's WebGL pint pours as the page scrolls. Seviche's lime turns to the cursor. **Cut to black and silence.** AUREVIA's real-time 3D lens answers the pointer. | ORDINARY IS EASY. · *(pause)* · EXCELLENCE / IS NOT. |
| **S05 · The brand reveal** | 22–30 s | Black. A moving line of silver light draws the AUREVIA mark, machined in 3D steel, out of the dark; its line of light ignites; it resolves into the exact logo lockup. | AUREVIA / DEVELOPMENT TECHNOLOGIES · DIGITAL, REDEFINED. |

Film 01 (*BEYOND DIGITAL*) was the identity reference: the same palette, typefaces, logo and line-of-light motif. Its structure, scenes, sites, sections and sound are not reused; the treatment has a side-by-side comparison.

## How it was made: honest notes
* **No AI video was generated.** The connected video tool has 5 credits, and one clip costs 35. Every CG frame is a real 3D render: modelled, lit and path-traced in Blender Cycles by the scripts in `06_PIPELINE/blender/` (CPU, 1080×1920, 48 samples, denoised, 180° motion blur).
* **The websites are real and live.** S03 and S04 are frame-by-frame captures of AUREVIA's own site and its live portfolio sites, including their real WebGL and pointer interactions. Nothing is mocked up. The "filmed as objects" look (lens, tilt, depth of field) is applied afterwards to those captures.
* **Industries.** The brief asks for luxury hospitality, restaurants, automotive and premium business. AUREVIA's portfolio has hospitality, restaurant and business work, but **no automotive client**. The automotive beat is **Garage on Market**, a bar in a former auto-service garage whose site features a crashed-car sculpture ("SLOW collision."). It reads as automotive on screen, but it is not a car brand. No industry label or client claim appears on screen. If a true automotive project is added to the portfolio, S03-D is a two-second slot that can be swapped (`capture/shots.json` → `edit/web_shots.py`).
* **Clearance.** AUREVIA's site presents these projects as *website rebuilds, redesigns or digital experience concepts* of existing businesses. **Before publishing, confirm that each business shown (Wild Swann / The Grady Hotel, 80/20 at Kaelin's, Grind Burger Kitchen, Garage on Market, Molly Malone's, Seviche) is cleared to appear.**
* **The logo is the real asset**: the SVG paths and lockup settings from AUREVIA's website code. The 3D mark in S05 is that exact path, extruded. The end card is the flat lockup, not redrawn.
* **The score and sound design are original**: synthesised from scratch for this film (`06_PIPELINE/audio/`), so there is nothing to license.

## Rebuilding (06_PIPELINE)
`timeline.json` is the single source of timing for picture, type and sound. Run from `06_PIPELINE/`:

| Step | Command | Output (in `work/`, git-ignored) |
| --- | --- | --- |
| CG field, S01–S02 | `cd blender && python3 s0102_field.py -- out=../work/render/FIELD res=1080 spp=48 frames=0-191` (resumable) | `render/FIELD` |
| CG mark, S05 | `cd blender && python3 s05_mark.py -- out=../work/render/MARK res=1080 spp=48` (resumable; also writes `mark_screen.json` for the logo hand-off) | `render/MARK` |
| Site captures | `node capture/capture.js capture/shots.json`, then `python3 capture/blend24.py work/web/<shot>` for each shot | `web/<shot>_24` |
| Websites filmed as objects | `python3 edit/web_shots.py [shot …] [preview]` | `render/WEB/<shot>` |
| Type and logo | `node type/render_type.js all` | `type/supers`, `type/logo` |
| Score | `python3 audio/score.py` | `../02_AUDIO/` |
| Finish and encode | `python3 edit/finish.py encode stills` (`preview=f,f,…` for single frames) | `../01_FINAL_EXPORTS/`, `../03_SCENE_ASSETS/stills/` |
| QC | `python3 edit/qc.py` | `work/qc.json`, `../05_PRODUCTION_DOCS/qc/` |

Requirements: Blender 5.3 as a Python module (`pip install bpy`), Node 22 with Playwright and Chromium, Python 3 with NumPy, SciPy and OpenCV, and ffmpeg with libx264 and libx265.
