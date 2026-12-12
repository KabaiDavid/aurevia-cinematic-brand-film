# QC report: AUREVIA · BEYOND DIGITAL.

Final quality control of the five films in `01_FINAL_EXPORTS/`, checked on 12 December 2026 against the brief's QC list and the delivery spec.

**How it was checked**
* **Measured.** `06_PIPELINE/edit/qc.py` decodes every export and checks it against the delivery spec; against the moments where the film is meant to be black, white, still or silent; for sync; and, from the type and logo layers, against the brief's copy, the Reels safe zone and the website's own logo. The tables below are its output (`06_PIPELINE/work/qc.json`). Re-run it at any time with `python3 06_PIPELINE/edit/qc.py`.
* **Looked at.** Every shot was reviewed at full 2160×3840 resolution as it was made, fast moves frame by frame. The finished files were reviewed again: full-resolution frames decoded from the HEVC master and from the 8-bit Reels file, and the contact sheets in `qc/` (`CONTACT_SHEET_30s_MASTER.jpg`, a frame every half second; `CONTACT_SHEET_15s_CUTDOWN.jpg`, every quarter second).

## Verdict
* **Delivery spec:** all five exports pass (codec, size, 24 fps, 720 and 360 frames, Rec.709 tags, 48 kHz audio).
* **Picture:** no unintended black, white or frozen frames in any export. The only black is the opening instant and the cut to black before the logo; the only white is the S02 whiteout (and the cutdown's flash frame); the only held picture is the end card.
* **Sound:** all five exports meet the sound spec (−14 LUFS ±0.5 LU and a true peak of at most −1 dBTP, measured on the delivered AAC): −14.2, −14.1 LUFS integrated, true peak −2.2 to −1.8 dBTP; digital silence under the cut to black; sound and picture in sync to within 0.1 ms at every point that can be measured exactly.
* **Logo:** the held end card is the website's own logo component, pixel for pixel (same bounding box, alpha overlap 0.99982, 16 of 37834 pixels off by more than 5 %, all antialiasing).
* **Copy:** all 13 on-screen lines (master and cutdown) match the brief character for character; every super and the logo sit inside the Instagram Reels safe zone.
* **Textless:** differs from the master only where a super is on screen (confirmed).

## Review by eye
* **Every shot, at full resolution.**
  * **S01–S02:** black, then the line ignites with the first sound and travels down the louvred face of the monolith, revealing the first line of type as it passes. The seam cracks at 3.86 s and the halves part on the 4.0 s hit. The camera passes through the canyon and the hall floods white.
  * **S03:** the AUREVIA site and the portfolio sites are sharp where they hold still, and carry exactly one step of motion blur where they scroll. Fixed headers and buttons stay sharp.
  * **S04-A:** clean motion blur at speed.
  * **S04-B:** the line ignites on the hit and swells; picture, type and music cut to black together.
  * **S05:** black and silence, then the exact lockup and its silver pass.
* **The encoded files.** Full-resolution frames decoded from the HEVC master show no blocking, ringing or banding. Even boosted six times, the obsidian gradient behind the logo is smooth. The 8-bit Reels file shows faint contouring in near-black gradients only when the image is boosted three to six times; at normal brightness it is invisible.
* **Type.** Every super is legible over its background: a soft shadow keeps it clear over the brightest frames. Each is held long enough to read. In the film that is at least 1.5 s for a single word and 2.5 s for a line; in the cutdown, 1.5–2.5 s per line. The film's end card holds the complete composition, logo and endline, for about 3.2 s.

## 1. The brief's checklist
| The brief asks for | Result |
| --- | --- |
| Cinematic and premium, never a small web shop | One continuous architectural world built from the AUREVIA mark itself: obsidian blades, lines of light, mirror floors, path-traced with 180° motion blur. One grade for the whole film. Slow, exact camera work; no stock, no clip-art 3D. |
| Intentional transitions | Every cut sits on the 120 BPM grid and on an accent of the score. Only three devices, each motivated: hard cuts on hits; the S02 hall flooding white *in the render itself*, with S03 resolving out of that white on the 9.0 s downbeat (the cutdown, which leaves S02 earlier, uses one flash frame there instead); and the hard cut to black and silence before the logo. No dissolves, wipes, glitches or zooms. |
| No generic AI look | No frame or sound in the film is AI-generated (§8). The CG is modelled, lit and path-traced in Blender; the web footage is captured from the live sites; type and logo come from the brand's own fonts and SVG. |
| An accurate logo | Pixel for pixel the website's own component, in the same place on every frame of the hold (§6). |
| Correct spelling | 13 of 13 lines match the brief exactly, including the typographic apostrophe in DON’T (§6). |
| A consistent identity | The brand's typefaces (Mona Sans, Martian Mono) and colour tokens throughout; the brand blue appears only as the logo's line of light. |
| Real projects only | S03 shows AUREVIA's live site and live portfolio sites, captured frame by frame from the real pages; nothing is mocked up. The film names no client and makes no claim beyond what AUREVIA's own site states. |
| Synchronised sound | Every cut and light event is placed from the same timeline as the score. Measured on the delivered files at the two moments that come out of digital silence and black: opening +0 ms, brand reveal +0 ms (master); cutdown brand reveal +0 ms (§4). |
| No black frames or artefacts | None unintended (§3); encoded frames reviewed at full resolution. |

## 2. Delivery spec
| Export | Spec | Size | Video | Frames | Duration | Colour | Audio |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `AUREVIA_BEYOND_DIGITAL_15s_CUTDOWN_2160x3840_H265.mp4` | pass | 44.0 MB, 23.44 Mb/s | hevc Main 10, yuv420p10le, 2160×3840, 24/1 fps | 360 | 15.0 s | bt709/bt709/bt709, tv | aac 308 kb/s, 48000 Hz, 2 ch |
| `AUREVIA_BEYOND_DIGITAL_15s_CUTDOWN_REELS_1080x1920_H264.mp4` | pass | 19.7 MB, 10.49 Mb/s | h264 High, yuv420p, 1080×1920, 24/1 fps | 360 | 15.0 s | bt709/bt709/bt709, tv | aac 253 kb/s, 48000 Hz, 2 ch |
| `AUREVIA_BEYOND_DIGITAL_30s_MASTER_2160x3840_H265.mp4` | pass | 85.1 MB, 22.68 Mb/s | hevc Main 10, yuv420p10le, 2160×3840, 24/1 fps | 720 | 30.0 s | bt709/bt709/bt709, tv | aac 311 kb/s, 48000 Hz, 2 ch |
| `AUREVIA_BEYOND_DIGITAL_30s_REELS_1080x1920_H264.mp4` | pass | 40.6 MB, 10.82 Mb/s | h264 High, yuv420p, 1080×1920, 24/1 fps | 720 | 30.0 s | bt709/bt709/bt709, tv | aac 254 kb/s, 48000 Hz, 2 ch |
| `AUREVIA_BEYOND_DIGITAL_30s_TEXTLESS_2160x3840_H265.mp4` | pass | 85.0 MB, 22.67 Mb/s | hevc Main 10, yuv420p10le, 2160×3840, 24/1 fps | 720 | 30.0 s | bt709/bt709/bt709, tv | aac 311 kb/s, 48000 Hz, 2 ch |

The 4K files are HEVC Main 10 (`hvc1`, so they play in QuickTime and on Apple devices) at constant quality (CRF 16) under a 22 Mb/s rate cap with a two-second buffer, so a file can average a little above it (the table's rates include the sound). The Reels files are 8-bit H.264 High at 1080×1920 with fast-start, which is what Instagram ingests; upload them as they are.

## 3. Picture: black, white and still frames
| Export | Empty frames (nothing lit) | ffmpeg blackdetect | White frames | Static ≥ 0.5 s | Unintended |
| --- | --- | --- | --- | --- | --- |
| `AUREVIA_BEYOND_DIGITAL_15s_CUTDOWN_2160x3840_H265.mp4` | 11.5–12.0 s | 11.5–14.958 s | 4.458–4.542 s | none | none |
| `AUREVIA_BEYOND_DIGITAL_15s_CUTDOWN_REELS_1080x1920_H264.mp4` | 11.5–12.0 s | 11.5–14.958 s | 4.458–4.542 s | none | none |
| `AUREVIA_BEYOND_DIGITAL_30s_MASTER_2160x3840_H265.mp4` | 0.0–0.25 s, 24.0–24.5 s | 0.0–0.25 s, 24.0–29.958 s | 9.0–9.042 s | 27.0–27.833 s, 28.417–30.0 s | none |
| `AUREVIA_BEYOND_DIGITAL_30s_REELS_1080x1920_H264.mp4` | 0.0–0.25 s, 24.0–24.5 s | 0.0–0.25 s, 24.0–29.958 s | 9.0–9.042 s | 27.0–27.833 s, 28.417–30.0 s | none |
| `AUREVIA_BEYOND_DIGITAL_30s_TEXTLESS_2160x3840_H265.mp4` | 0.0–0.25 s, 24.0–24.5 s | 0.0–0.25 s, 24.0–29.958 s | 9.0–9.042 s | 26.083–27.833 s, 28.417–30.0 s | none |

How to read this table:
* **Empty frames** are frames in which nothing at all is lit. They must fall inside the intended black moments: 0–0.25 s, before the first light, and the cut to black under the silence before the logo (24.0–24.5 s; cutdown 11.5–12.0 s).
* **ffmpeg blackdetect** is the standard broadcast measure. It counts a frame as black when 98 % of its pixels are near black, so it also flags the end card: the lockup covers less than 2 % of the frame on obsidian. That is intended; the empty-frame column shows those frames are not empty.
* **White frames** must be the S02 whiteout into S03 (and the cutdown's flash frame).
* **Static runs** are half seconds in which no frame departs from the first, measured over the parts of the frame that hold picture (cells of a 135×240 image), so a thin logo animating on black counts as much as a moving camera, and a highlight that passes and is gone within the half second still counts. Grain alone changes those cells by about 0.34 levels; a picture is static below 1 level, and the slowest moment of the film before the logo changes by about 3. Only the end card may hold, once the lockup has landed (26.1 s; cutdown 13.6 s): before its silver pass and after it. In the master, DIGITAL, REDEFINED. keeps the picture moving until 27.0 s; the textless end card, which has no super, holds from the moment the lockup lands; the cutdown never holds for half a second, because its silver pass follows the super straight away.

## 4. Sound
| Export | Spec | Loudness | True peak | Silence under the cut to black | Brand sound against its cue | Sync: first sound against first light (+ = sound later) |
| --- | --- | --- | --- | --- | --- | --- |
| `AUREVIA_BEYOND_DIGITAL_15s_CUTDOWN_2160x3840_H265.mp4` | pass | −14.1 LUFS (LRA 5.5 LU) | −2.0 dBTP | 11.5–12.0 s: peak −240.0 dBFS | +0.0 ms | brand reveal: +0.0 ms (12.0 s / 12.0 s) |
| `AUREVIA_BEYOND_DIGITAL_15s_CUTDOWN_REELS_1080x1920_H264.mp4` | pass | −14.2 LUFS (LRA 5.5 LU) | −1.9 dBTP | 11.5–12.0 s: peak −240.0 dBFS | +0.0 ms | brand reveal: +0.0 ms (12.0 s / 12.0 s) |
| `AUREVIA_BEYOND_DIGITAL_30s_MASTER_2160x3840_H265.mp4` | pass | −14.1 LUFS (LRA 6.2 LU) | −2.2 dBTP | 24.0–24.5 s: peak −240.0 dBFS | +0.0 ms | opening: +0.0 ms (0.25 s / 0.25 s); brand reveal: +0.0 ms (24.5 s / 24.5 s) |
| `AUREVIA_BEYOND_DIGITAL_30s_REELS_1080x1920_H264.mp4` | pass | −14.1 LUFS (LRA 6.2 LU) | −1.8 dBTP | 24.0–24.5 s: peak −240.0 dBFS | +0.0 ms | opening: +0.0 ms (0.25 s / 0.25 s); brand reveal: +0.0 ms (24.5 s / 24.5 s) |
| `AUREVIA_BEYOND_DIGITAL_30s_TEXTLESS_2160x3840_H265.mp4` | pass | −14.1 LUFS (LRA 6.2 LU) | −2.2 dBTP | 24.0–24.5 s: peak −240.0 dBFS | +0.0 ms | opening: +0.0 ms (0.25 s / 0.25 s); brand reveal: +0.0 ms (24.5 s / 24.5 s) |

* The spec applies to every delivered file, not only to the WAV mixes. AAC encoding raises single transients above the mix, so the mixes (`02_AUDIO/`: −14.03 and −14.04 LUFS, −2.5 dBTP) are limited 1.5 dB under the −1 dBTP ceiling, and every file's sound is encoded once, straight from the 24-bit mix.
* "Silence under the cut to black" is the peak level between the last note of the crescendo and the brand sound: digital silence.
* Sync is measured where it can be measured exactly, at the two moments where both sound and picture come out of nothing: the first sound against the first lit frame of the film, and the brand sound against the first lit frame of the logo. Picture times are whole frames (41.7 ms apart).

## 5. Textless version
| Textless against master | Result |
| --- | --- |
| Frames that differ with no super on screen | none (largest difference there: 4.38 levels) |
| Frames with a super on screen that do not differ | none (smallest difference there: 79.88 levels) |

The textless film is the master without the supers. It keeps the logo and the score, and is finished, graded and grained identically, so it can be re-titled or localised.

## 6. Type and logo
| Logo against the website component | Same bounding box | Alpha overlap (IoU) | Mean difference | Pixels off by > 5 % |
| --- | --- | --- | --- | --- |
| master | yes (1695, 1856, 418, 1741) | 0.99982 | 5.7e-07 | 16 of 37834 |
| cutdown | yes (1695, 1856, 418, 1741) | 0.99982 | 5.7e-07 | 16 of 37834 |

![The website's logo component rendered at the film's size, the film's held lockup, and their difference ×8](qc/logo_check.png)

The reference is rendered straight from the website's source (`04_BRAND_ASSETS/logo/SOURCE_Logo.tsx` and `SOURCE_Logo.module.css`, with the brand tokens and fonts) by `06_PIPELINE/edit/logo_reference.js`, which shares nothing with the film's type page except the size and position of the lockup. The few pixels that differ are antialiasing at the edges of the blades.

| Layer | Frames | Top | Bottom | Left | Right | Inside the Reels safe zone |
| --- | --- | --- | --- | --- | --- | --- |
| `supers` | 495 | 15.9% | 58.9% | 11.5% | 87.2% | yes |
| `logo` | 133 | 43.8% | 48.8% | 18.9% | 80.8% | yes |
| `supers_cut` | 228 | 15.9% | 59.0% | 11.5% | 87.2% | yes |
| `logo_cut` | 73 | 43.7% | 48.8% | 18.7% | 80.6% | yes |

Instagram Reels covers the top 14 % and the bottom 35 % of the frame with its interface. Every super and the logo stay between those bands and inside 8 % side margins, on every frame.

| Cue | On screen | Matches the brief |
| --- | --- | --- |
| master/T1 | NOTHING GREAT BEGINS ORDINARY. | yes |
| master/T2a | VISION. | yes |
| master/T2b | PRECISION. | yes |
| master/T2c | INNOVATION. | yes |
| master/T3 | WE CREATE DIGITAL EXPERIENCES. | yes |
| master/T4a | WE DON’T FOLLOW THE FUTURE. | yes |
| master/T4b | WE BUILD IT. | yes |
| master/T5 | DIGITAL, REDEFINED. | yes |
| cutdown/T1 | NOTHING GREAT BEGINS ORDINARY. | yes |
| cutdown/T3 | WE CREATE DIGITAL EXPERIENCES. | yes |
| cutdown/T4a | WE DON’T FOLLOW THE FUTURE. | yes |
| cutdown/T4b | WE BUILD IT. | yes |
| cutdown/T5 | DIGITAL, REDEFINED. | yes |

## 7. Found and fixed during QC
1. **Fast scrolls showed four stacked copies of text** (four shutter samples per frame). `capture/blend24.py` now measures the scroll step from the images and smears only the scrolling layer by exactly that step; fixed elements (sticky headers, buttons) are found by motion compensation and stay sharp.
2. **Black frames in the AUREVIA site capture.** The capture browser's software GPU produced invalid (NaN) pixels in the site's 3D lens, which its bloom spread over whole frames. `capture/capture.js` clamps non-finite shader outputs; valid frames are unchanged.
3. **"WE CREATE DIGITAL EXPERIENCES." competed with the site's own headline** ("WE CREATE WHAT'S NEXT."). The super now arrives with the client work at 11.2 s.
4. **The end card's ground read as a grey haze.** The obsidian lift behind the logo was lowered about fivefold.
5. **The held logo carried a faint residual glow** around its line of light. The glow now belongs to the ignition only and is gone before the lockup settles, so the hold is the exact logo (§6).
6. **The logo's line of light appeared one frame after the brand sound** (it began drawing at zero length on the sound's frame). It now starts one frame earlier, so its first lit frame lands on the first sample of the brand sound.
7. **The S04-B line of light appeared one frame after the score's biggest hit** (the CG light ramps up from zero at 21.5 s). The edit slips the plate by one frame (`slip_frames` in `timeline.json`), with one extra plate frame rendered for the tail.
8. **"WE BUILD IT." lingered over the black.** Its exit animation ran 0.27 s past the hard cut at 24.0 s, so it was still fading over the black for five frames. It now holds until the cut and goes with the picture and the music (the cutdown matches at 11.5 s).
9. **The Reels sound was a second lossy generation.** The Reels files took their sound from the 4K master's AAC rather than from the mix, so the 15-second Reels peaked at −0.1 dBTP and the 30-second Reels had codec noise (−70.7 dBFS) in the silence before the logo. Both now encode their sound from the 24-bit mix.
10. **AAC encoding pushed the peaks over the spec.** The mixes were limited at −1.15 dBTP, but encoding raised single transients by 0.3–1.25 dB, so the delivered files peaked between −0.7 and −1.0 dBTP. The mixes are now limited at −2.5 dBTP at the same −14 LUFS (the limiter's extra work is confined to the hits: more than 3 dB of gain reduction for 0.075 s in 30 s), and the files peak at −2.2 to −1.8 dBTP. Only the sound was replaced (`finish.py layback`); every picture stream is bit-identical to the one reviewed (MD5 checked before and after).
11. **`score.py all` rendered a different 15-second mix from `score.py cutdown`.** One random generator was shared by both versions, so the cutdown's noise depended on whether the master had been rendered first. It is now reseeded for each version: all three commands render bit-identical mixes, and the cutdown keeps the sound it was mixed and reviewed with.
12. **The static check could not see the logo build.** It averaged the change over the whole frame, which a thin line drawing on black barely moves, so it reported the logo's first second as frozen. It now measures over the parts of the frame that hold picture, against every frame of the half second (§3).
13. **A container restart interrupted the CG render.** The plate render is resumable (`blender/render_plates.sh`): it resumed where it stopped, with the same settings, and no frame was lost.

## 8. Limits to know about
* **No AI-generated footage.** The connected video tool had 5 credits and one clip costs 35. Every CG frame is a real 3D render. Prompts for an optional AI alternate take are in `02_AI_GENERATION_PROMPTS.md`.
* **CG resolution.** The CG was path-traced on CPU at 1080×1920 (S04-A at 900×1600) and upscaled to 2160×3840 with Lanczos and light sharpening; type, logo and website footage are native 4K. On a phone, and in the 1080×1920 Reels export, the CG is at or above its native resolution; on a large 4K screen it is softer than native 4K CG would be. Re-rendering at 4K needs only `res=2160` in `blender/render_plates.sh` and render time.
* **Clearance.** The portfolio sites appear as AUREVIA's own site presents them: website rebuilds, redesigns or digital-experience concepts of existing businesses' sites. Before publishing, confirm that each business shown is cleared to appear.
* **Music.** The score is original and synthesised (no samples, no licences needed), in a cinematic electronic-orchestral style; it is not a recorded orchestra.
* **Platform re-encoding.** Instagram re-encodes every upload. The Reels files are prepared for that: fast-start, 24 fps, Rec.709, 1080×1920, −14 LUFS, with peaks at −1.8 dBTP or lower, which leaves room for one more AAC encode.
