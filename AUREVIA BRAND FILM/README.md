# AUREVIA — BEYOND DIGITAL.
**30-second vertical brand film for AUREVIA DEVELOPMENT TECHNOLOGIES**, made for Instagram Reels (9:16), with a textless version and a 15-second cutdown.

> *Nothing great begins ordinary. Vision. Precision. Innovation. We create digital experiences. We don't follow the future. We build it.* AUREVIA — Development Technologies. *Digital, redefined.*

## What is in this folder

| Folder | Contents |
| --- | --- |
| `01_FINAL_EXPORTS/` | **`AUREVIA_BEYOND_DIGITAL_30s_MASTER_2160x3840_H265.mp4`**: the film. 2160×3840, 24 fps, HEVC Main10 4:2:0, Rec.709, AAC 320 kb/s 48 kHz.<br>**`…_30s_REELS_1080x1920_H264.mp4`**: the Instagram Reels upload. 1080×1920, 24 fps, H.264 High 4.2, AAC 256 kb/s, fast-start.<br>**`…_30s_TEXTLESS_2160x3840_H265.mp4`**: no supers, with the logo and score.<br>**`…_15s_CUTDOWN_2160x3840_H265.mp4`** and **`…_15s_CUTDOWN_REELS_1080x1920_H264.mp4`**: the 15-second cutdown, with its own edit of the score. |
| `02_AUDIO/` | Final mixes (WAV, 48 kHz / 24-bit): **−14 LUFS integrated, −2.5 dBTP**, 1.5 dB under the −1 dBTP delivery ceiling so that the AAC sound of every MP4 stays under it too (−1.8 to −2.2 dBTP measured). Stems for each version (music, drums, SFX, brand sound; 32-bit float) and a loudness report per version. |
| `03_SCENE_ASSETS/` | `plates/`: clean per-scene clips (textless).<br>`stills/`: 4K key frames.<br>`web_captures/`: the real site recordings used in S03.<br>`type_layers/`: every super and the logo reveal with alpha (WebM VP9), plus transparent 4K PNGs of each super and of the final lockup. |
| `04_BRAND_ASSETS/` | The AUREVIA mark and lockup exactly as defined in the website's code, the brand tokens, and the two brand typefaces with their SIL Open Font Licences. |
| `05_PRODUCTION_DOCS/` | `01_TREATMENT_AND_PRODUCTION_PLAN.md`: the creative treatment and the scene-by-scene plan.<br>`02_AI_GENERATION_PROMPTS.md`: prompts for an optional AI-generated alternate take of the CG scenes.<br>`03_QC_REPORT.md`: the final quality control.<br>`qc/`: contact sheets of the master (a frame every half second) and of the cutdown (every quarter second), and the logo check. |
| `06_PIPELINE/` | Everything needed to rebuild every frame and every sample: see below. |

## The film
| | Time | Picture | Super |
| --- | --- | --- | --- |
| **S01 · The darkness** | 0–4 s | Black. A line of light ignites on a 42 m polished obsidian monolith and travels down its face. | NOTHING GREAT / BEGINS ORDINARY. |
| **S02 · The creation** | 4–9 s | The monolith's halves part like the AUREVIA site's aperture; the camera passes through the canyon between them into light. | VISION. · PRECISION. · INNOVATION. |
| **S03 · The digital world** | 9–16 s | AUREVIA's own site, then real portfolio work on floating displays: Havana Rumba, Seviche (desktop and mobile), Molly Malone's, Garage on Market, Varanese, Wild Swann. | WE CREATE / DIGITAL EXPERIENCES. |
| **S04 · The impact** | 16–24 s | A nave of leaning obsidian blades; then the two blades of the AUREVIA mark at monumental scale, and the line of light ignites between them. | WE DON'T FOLLOW / THE FUTURE. → WE BUILD IT. |
| **S05 · The brand reveal** | 24–30 s | Cut to black and silence. The real AUREVIA lockup builds from its line of light; a silver reflection crosses it. | DIGITAL, REDEFINED. |

## How it was made: honest notes
* **No AI video was generated.** The connected video tool had 5 credits, and one 5-second clip costs 35. Every CG frame is a real 3D render: modelled, lit and path-traced in Blender Cycles by the scripts in `06_PIPELINE/blender/`. Cycles ran on CPU, so the plates were rendered at 1080×1920 (S04-A at 900×1600) and upscaled to 2160×3840 in the finish. Type, logo and web footage are native 2160×3840.
* **The logo is the real asset**: the SVG paths and lockup settings from AUREVIA's website code, scaled uniformly. It is not redrawn. The held end card was checked against the website's own logo component rendered at the same size: the same pixels in the same place (`05_PRODUCTION_DOCS/qc/logo_check.png`).
* **The work shown is real.** S03 is AUREVIA's live site and live portfolio sites, captured frame by frame. AUREVIA's own site presents these projects as *website rebuilds, redesigns or digital experience concepts* of existing businesses' sites. The film makes no claim about clients, results or awards, and names no client in its typography. **Before publishing, confirm that each business shown is cleared to appear.**
* **The score and sound design are original**: synthesised from scratch for this film (`06_PIPELINE/audio/score.py`), so there is nothing to license.

## Rebuilding (06_PIPELINE)
`timeline.json` is the single source of timing for picture, type and sound. Run from `06_PIPELINE/`:

| Step | Command | Output (in `work/`, git-ignored) |
| --- | --- | --- |
| CG plates | `blender/render_plates.sh` (Blender 5.3 Python module; resumable) | `render/S0102`, `S04A`, `S04B` |
| Site captures | `node capture/capture.js capture/shots.json`, then `python3 capture/blend24.py work/web/<shot>` for each shot | `web/<shot>_24` |
| S03 showcase | `node showcase/render_showcase.js` | `render/S03` |
| Type and logo | `node type/render_type.js all` and `node type/render_type.js all cutdown` | `type/…` |
| Score | `python3 audio/score.py all` | `../02_AUDIO/` |
| Finish and encode | `python3 edit/finish.py all`, then `stills`, `layers`, `plates`. After a change to the sound alone, `python3 edit/finish.py all layback` lays the new mix onto the finished files without re-encoding the picture. | `../01_FINAL_EXPORTS/`, `../03_SCENE_ASSETS/` |
| QC | `python3 edit/qc.py` (runs `edit/logo_reference.js` for the logo check) | `work/qc.json`, `work/qc_tables.md`, contact sheets, `../05_PRODUCTION_DOCS/qc/` |

Requirements: Blender 5.3 as a Python module (`bpy`), Node 22 with Playwright and Chromium, Python 3 with NumPy, SciPy and OpenCV, and ffmpeg with libx265, libx264 and libvpx.
