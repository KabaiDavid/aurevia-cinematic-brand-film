# AUREVIA — BEYOND THE ORDINARY. Version 2: QC report

Measured with `06_PIPELINE/edit/qc.py` (ffprobe, ffmpeg `ebur128` with true peak, and frame analysis of the decoded files). Raw results: `06_PIPELINE/work/qc_v2.json` (regenerated, not committed).

## Deliverables (`01_FINAL_EXPORTS/V2_FINAL_REVISION/`)

| | FINAL | PREVIEW | TEXTLESS |
| --- | --- | --- | --- |
| File | `…_V2_30s_FINAL_1080x1920_H264.mp4` | `…_V2_30s_PREVIEW_720x1280_H264.mp4` | `…_V2_30s_TEXTLESS_1080x1920_H264.mp4` |
| Video | H.264 High, yuv420p | H.264 High, yuv420p | H.264 High, yuv420p |
| Size / rate | 1080×1920 (9:16), 24 fps | 720×1280 (9:16), 24 fps | 1080×1920 (9:16), 24 fps |
| Frames / duration | 720 / 30.000 s | 720 / 30.000 s | 720 / 30.000 s |
| Colour tags | BT.709 ×3, limited | same | same |
| Video bitrate | 13.2 Mb/s | 1.3 Mb/s | 13.2 Mb/s |
| Audio | AAC-LC 48 kHz stereo, 253 kb/s | AAC-LC 48 kHz stereo, 159 kb/s | AAC-LC 48 kHz stereo, 253 kb/s |
| File size | 47.0 MB | 4.7 MB | 47.2 MB |
| Fast-start | yes | yes | yes |
| **Integrated loudness** | **−14.2 LUFS** | **−14.5 LUFS** | **−14.2 LUFS** |
| **True peak** | **−1.9 dBTP** | **−1.6 dBTP** | **−1.9 dBTP** |
| Result | PASS | PASS | PASS |

Spec: 1080×1920, 9:16, 30 s, H.264 MP4; −14 LUFS ±0.5 LU; true peak ≤ −1 dBTP.
The WAV mix (`02_AUDIO/BEYOND_THE_ORDINARY_V2_30s_MIX_48k24.wav`) measures −14.04 LUFS / −2.5 dBTP before AAC encoding.

## Picture and sound checks

| Check | Result |
| --- | --- |
| Frames with nothing lit | Only where intended: the opening (0–0.375 s), the beat of black before ORDINARY IS EASY. (17.5–17.75 s), the fall to black before the mark (20.96–21.58 s), and the end of the fade (29.5–30 s). In the textless version the whole pause (17.5–18.5 s) is black, as intended. |
| The pause is silent | Peak in 17.55–18.45 s: digital silence (−240 dBFS) in all three files. |
| Textless vs final | Identical except while a super is on screen. |
| On-screen copy vs brief | THE DIGITAL WORLD IS CROWDED. · ATTENTION IS EARNED. · ORDINARY IS EASY. · EXCELLENCE IS NEVER ORDINARY. · DIGITAL. REDEFINED. All five match character for character. |
| Logo | The official SVG mark and lockup from AUREVIA's website code, scaled as one unit (×4.09; proportions untouched), centred horizontally, with its centre at y = 900. |
| Safe zone | Supers sit between y = 300 and 1080 of 1920, clear of the Reels caption and UI area at the bottom. |

## Visual review
A frame every half second: `qc_v2/contact_sheet_final_every_0.5s.jpg` and `qc_v2/contact_sheet_textless_every_0.5s.jpg`. Key frames are in `03_SCENE_ASSETS/stills_v2/`.

Found in review and fixed before delivery:
* **S03:** the first captures drifted 50–70 px down the page, and the next section's cream background crept in at the bottom of the screens. The pages were re-captured static, so each screen shows exactly its hero.
* **S03:** at the end of the orbit the desktop screen touched the frame edge. The pair was re-laid out (desktop 930 units wide, phone 330) so both screens keep a margin on every frame.
* **Type layers:** frames left over from version 1 (the old "EXCELLENCE IS NOT.") were still in the work folder. The folder was emptied and every layer re-rendered. The final copy was verified on the delivered file.
