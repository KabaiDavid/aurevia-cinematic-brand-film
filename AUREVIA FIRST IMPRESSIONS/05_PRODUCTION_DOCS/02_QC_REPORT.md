# QC report — AUREVIA · FIRST IMPRESSIONS ARE EVERYTHING

These figures were measured from the delivered files by `06_PIPELINE/edit/qc.py`. Raw numbers are in `qc/qc_report.json`.

## Delivery files

| File | Video | Bitrate | Audio | Loudness | True peak |
|---|---|---|---|---|---|
| `AUREVIA_FIRST_IMPRESSIONS_30s_REELS_1080x1920_H264.mp4` (**post this**) | H.264 High L4.2, 1080×1920, 8-bit 4:2:0, 30 fps, 900 frames, BT.709 | 15.5 Mbit/s | AAC 48 kHz stereo, 256 kbit/s | −14.1 LUFS | −2.2 dBTP |
| `AUREVIA_FIRST_IMPRESSIONS_30s_MASTER_2160x3840_H265.mp4` | HEVC Main10, 2160×3840, 10-bit 4:2:0, 30 fps, 900 frames, BT.709 | 22.6 Mbit/s | AAC 48 kHz stereo, 320 kbit/s | −14.0 LUFS | −2.0 dBTP |
| `AUREVIA_FIRST_IMPRESSIONS_30s_TEXTLESS_2160x3840_H265.mp4` | as the master, without the supers (logo kept) | 22.6 Mbit/s | as the master | −14.0 LUFS | −2.0 dBTP |
| `02_AUDIO/FIRST_IMPRESSIONS_30s_MIX_48k24.wav` | — | — | PCM 48 kHz / 24-bit stereo | −14.0 LUFS | −2.5 dBTP |

- Every file is exactly 30.000 s and 900 frames. All MP4s have `faststart` (moov atom at the front).
- The Reels file is the platform spec: 9:16, 1080×1920, 30 fps, H.264, AAC 48 kHz.
- Pipeline: frames are finished in float, then encoded once to CRF-14 H.264 masters (~60 Mbit/s, kept in `06_PIPELINE/work/mezzanine/`, not committed). Every delivery file is made from those masters. The 4K deliveries are HEVC so each file stays under GitHub's 100 MB limit; the AAC in every file is encoded from the 24-bit mix, not from another AAC.
- Loudness: −14 LUFS integrated is Instagram's normalisation target, so the platform won't turn the film down. The mix itself is limited to −2.5 dBTP so that AAC overshoot stays under −1 dBTP in every MP4. The worst measured is −2.0.

## Logo

`qc/logo_check.png` compares three images: the last frame of the delivered textless 4K file (top), the lockup rendered from the unmodified SVG paths and CSS of `Logo.tsx` on the same background (middle), and their difference ×8 (bottom).

Over the 33,867 logo pixels, the mean absolute difference is 1.4 levels out of 255 and the 99th percentile is 5.3. That residue is film grain and 4:2:0 chroma subsampling on the thin blue line. Geometry, proportions, colours and spacing are the brand's own.

## Picture

`qc/CONTACT_SHEET_30s_REELS.jpg` shows 20 frames of the Reels file. Each was checked by eye:

- **Safe area:** every super sits between 17 % and 60 % of the frame height, clear of the Reels UI.
- **Super timing:** one super at a time, and each holds at least 2.3 s at full opacity.
- **Cuts:** all land on the beat (120 BPM: 0, 4, 9, 11, 12.5, 14, 15.5, 17, 19, 20.5, 22, 24, 27 s).
- **No banding** in the dark end card (10-bit master; fine grain in the 8-bit Reels file).
- **Real websites only:** no interface is mocked up, and each site's text matches its live site on the capture date.

## Fixes made during production

| Found | Fix |
|---|---|
| Buck's Moon Garden's hero headline is the same as Varanese's ("An Evening Worth Remembering"), so it would have appeared three times | Buck's shots recaptured from other real sections: the Moon Garden (phone) and the bourbon bar (laptop) |
| S02's first render tracked past the tables and spent 2.5 s on an empty, mirror-like floor | Camera re-planned as a slow push on one set table with a rack focus to the skyline; floor honed; S02 re-rendered |
| S01's sky was pale and cool for golden hour | Graded down the frame: dusky slate at the top (density for the supers), amber at the horizon |
| Site captures scrolled into blank sections | Five shots recaptured with shorter scrolls |
| 4K H.264 masters were 230 MB each | Kept as mezzanine; the 4K deliveries are HEVC Main10 |

## Known limits (honest)

- **CG resolution:** the CG plates were rendered at 900×1600 (CPU only, no GPU) and upscaled with Lanczos plus a light sharpen. They are fully sharp on a phone at 1080×1920. On the 4K master they are softer than the S03 website pass, which is native 4K.
- **Furniture detail:** the restaurant tables are simple geometry: round linen tables, crystal, candles, brass. They read well at Reels size but not in a 4K close inspection.
- **Score not heard:** the score is synthesized and was checked by measurement (loudness, true peak, spectrum), not on studio monitors. A listen on phone speakers and headphones before posting is recommended.
