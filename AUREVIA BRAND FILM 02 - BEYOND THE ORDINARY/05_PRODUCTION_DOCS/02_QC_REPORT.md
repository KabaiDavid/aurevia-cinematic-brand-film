# AUREVIA — BEYOND THE ORDINARY. QC report

Measured with `06_PIPELINE/edit/qc.py` (ffprobe, ffmpeg `ebur128` with true peak, frame analysis of the decoded files). Raw results are in `06_PIPELINE/work/qc.json`, which is regenerated and not committed.

## Deliverables

| | REELS (upload) | MASTER | TEXTLESS |
| --- | --- | --- | --- |
| File | `…_REELS_1080x1920_H264.mp4` | `…_MASTER_1080x1920_H265_10bit.mp4` | `…_TEXTLESS_1080x1920_H265_10bit.mp4` |
| Video | H.264 High 4.2, yuv420p | HEVC Main 10, yuv420p10le | HEVC Main 10, yuv420p10le |
| Size / rate | 1080×1920, 24 fps | 1080×1920, 24 fps | 1080×1920, 24 fps |
| Frames / duration | 720 / 30.000 s | 720 / 30.000 s | 720 / 30.000 s |
| Colour tags | BT.709 / BT.709 / BT.709, limited | same | same |
| Video bitrate | 14.0 Mb/s | 16.6 Mb/s | 16.8 Mb/s |
| Audio | AAC-LC 48 kHz stereo, 258 kb/s | AAC-LC 48 kHz stereo, 314 kb/s | same |
| File size | 49.9 MB | 59.5 MB | 60.1 MB |
| Fast-start (moov first) | yes | yes | yes |
| **Integrated loudness** | **−14.2 LUFS** | **−14.1 LUFS** | **−14.1 LUFS** |
| **True peak** | **−1.9 dBTP** | **−1.6 dBTP** | **−1.6 dBTP** |
| Result | PASS | PASS | PASS |

Spec: Instagram Reels 9:16, 1080×1920 minimum, about 30 s; −14 LUFS ±0.5 LU; true peak ≤ −1 dBTP.
The WAV mix in `02_AUDIO` measures −14.03 LUFS / −2.5 dBTP before AAC encoding.

## Picture and sound checks

| Check | Result |
| --- | --- |
| Frames with nothing lit | Only where intended: the opening darkness (0–0.375 s), **the pause** (18.25–19.0 s), and the fall to black before the mark (22.08–22.58 s). No unintended black frames. |
| The pause is silent | Peak in 18.30–18.95 s: digital silence (−240 dBFS) in every file. |
| Textless vs master | Identical except while a super is on screen (allowing for each super's ~0.3 s exit). Differences under 1 level are compression noise and are not counted. |
| On-screen copy vs brief | THE DIGITAL WORLD IS CROWDED. · ATTENTION IS EARNED. · ORDINARY IS EASY. · EXCELLENCE IS NOT. · DIGITAL, REDEFINED. All five match character for character. |
| Logo | The SVG mark and lockup settings from AUREVIA's website code: Mona Sans 125 % / 720 / 0.2 em, Martian Mono descriptor, line of light `#3b7bff`. The S05 3D mark is the same path, extruded. |
| Safe zone | Supers sit between y = 290 and 1060 of 1920, clear of the Reels caption and UI area at the bottom. The lockup is centred at y = 888. |

## Visual review
Every half second of the master and of the textless version: `qc/contact_sheet_master_every_0.5s.jpg`, `qc/contact_sheet_textless_every_0.5s.jpg`.

Issues found in review and fixed before delivery:
* **S02:** the steel column's key reflection was clipped to white and read as a glowing tube. Re-lit with a longer, softer, far dimmer reflection-only key and re-rendered; the column now reads as polished steel.
* **S04:** "ORDINARY IS EASY." was lost over the lit pint glass. Moved into the dark top of frame, made a little larger and lighter; S04-A/B reframed so the glass and lime sit below it.
* **S04-C:** "EXCELLENCE / IS NOT." competed with the bright chrome blades of the lens. The upper half of the shot is shaded so the chrome type reads.
