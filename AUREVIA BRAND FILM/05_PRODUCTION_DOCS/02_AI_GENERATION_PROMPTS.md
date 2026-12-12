# AUREVIA — BEYOND DIGITAL.
## AI generation prompts for an alternate take of the CG scenes

The delivered film contains **no AI-generated footage**. Every CG frame is a Cycles path-traced render made by the scripts in `06_PIPELINE/blender/`. When this project was produced, the connected video tool (Higgsfield) had 5 credits, and one 5-second vertical clip quoted at 35 credits, so nothing was generated.

These prompts are here for an **alternate take** of the CG plates, if you later want one. They are written to match the delivered film shot for shot, so a generated clip can replace a rendered plate without changing the edit, the type, the logo or the sound.

### Ground rules for any generated plate
* **No text, no logo, no UI in the generation.** The supers, the AUREVIA lockup and the website footage are composited from the real layers in the finish. A generator must never draw or approximate the logo.
* **9:16, 24 fps**, the longest clip the model allows at the highest resolution it offers. The finish upscales any size to 2160×3840.
* Generate from a **start frame** where the model allows it. Use the matching still from `03_SCENE_ASSETS/stills/` so the generated plate continues the delivered look.
* Reject any take that shows: generic sci-fi, neon, random particles, lens-flare clutter, glitch, warped geometry, melting edges, flicker, cartoon or plastic 3D, or a camera that shakes or drifts.

### Shared style block (append to every prompt)
> Photoreal architectural cinematography, luxury automotive and premium technology film language. Palette strictly obsidian black, deep graphite, metallic silver, chrome and cold white highlights; no colour except, at most, a faint cool edge on the light. Polished black obsidian and machined chrome, hairline seams, chamfered edges, a mirror-still black liquid floor reflecting everything. Light only as narrow strip lights and thin lines, subtle volumetric beams. Slow, exact, level camera with architectural lens shift (vertical lines stay parallel), anamorphic-grade lens character, 180-degree shutter motion blur, fine film grain, deep neutral blacks. Minimal, monumental, precise, quiet.

### Shared negative prompt
> text, letters, logo, watermark, UI, HUD, screens, neon, rainbow, saturated colour, particles, sparks, smoke clutter, lens flare streaks, glitch, chromatic aberration, handheld shake, dutch angle, whip pan, fisheye, warped or melting geometry, flicker, cartoon, plastic, low poly, people, cars, sky, trees, city.

---

### S01 — THE DARKNESS · 00:00–00:04 (96 frames)
**Prompt:** Total darkness. A hairline of cold white light ignites along the top edge of a monumental polished obsidian monolith, 42 metres tall, its face a louvre of twelve tall machined blades separated by hairline seams. The light is the reflection of a thin strip light sweeping downward, so a precise horizontal line of light travels slowly down the black glass face from top to bottom, catching each seam and chamfer as it passes. A soft graded light, seen only in reflection, slowly reveals the monolith's mass. A mirror-still black floor doubles the monolith and the line. The camera, level and low, dollies forward very slowly; the monolith fills the vertical frame.
**Start frame:** `S01_THE_DARKNESS_monolith_f0060.jpg` (or pure black for a cold open).
**Duration:** 4 s.

### S02 — THE CREATION · 00:04–00:09 (120 frames, continuous with S01)
**Prompt:** The same obsidian monolith. A vertical seam of white light cracks open down its centre, then the two halves of the monolith slide apart sideways with heavy, precise, mechanical grace, like a camera aperture opening. Cold white light from a hall behind pours through the widening gap. A slow ripple crosses the black liquid floor and bends the reflections. The camera accelerates smoothly forward, aligns with the gap and passes through the narrow polished canyon between the two halves into a hall of pure light, which floods the frame to white at the end.
**Start frame:** `S02_THE_CREATION_halves_part_f0150.jpg`. **End:** frame floods to pure white.
**Duration:** 5 s. If the model allows only 5 s clips, generate S01 and S02 separately and join them on the 4.0 s hit.

### S04-A — THE IMPACT · THE NAVE · 00:16–00:20 (96 frames)
**Prompt:** A vast nave of A-shaped arches, each arch two leaning slabs of polished obsidian that lean together at 21 degrees but never touch; the narrow gap at every apex is a skylight, and a thin silver beam of light falls through each one onto a black mirror floor. The far end of the nave glows white. The camera glides fast, low and perfectly level down the centre of the nave, the arches rushing past in strict rhythm, reflections streaming in the liquid floor. Powerful, monumental, precise.
**Start frame:** `S04_THE_IMPACT_nave_f0420.jpg`.
**Duration:** 4 s.

### S04-B — THE IMPACT · THE MARK · 00:20–00:24 (96 frames)
**Prompt:** Two monumental blades of polished obsidian stand on a black mirror floor: one 67 metres tall leaning to the right, one shorter leaning to the left with its top cut parallel to the first, so they never touch. Between them is a narrow empty gap. The camera cranes up slowly and swings round to a frontal view. Then a single line of cold white light draws itself horizontally across the gap between the blades, left to right, joining them like a crossbar, and swells brighter and brighter. End on the swelling light.
**Start frame:** `S04_THE_IMPACT_mark_before_light_f0508.jpg`. The light should ignite 1.5 s into the clip (21.5 s film time), on the score's biggest hit.
**Duration:** 4 s. The film hard-cuts to black at 24.0 s, so the end of the clip is not used.

### S05 — THE BRAND REVEAL
**Do not generate.** The end card is the real AUREVIA lockup, built from the SVG paths and font settings in the website's code (`04_BRAND_ASSETS/logo/`), on an obsidian-black background.

---

### Swapping a generated plate into the edit
1. Export the clip as a PNG sequence named `f0000.png`, `f0001.png`, … at 24 fps.
2. Put it in `06_PIPELINE/work/render/<shot>/` in place of the rendered plate: `S0102` (216 frames for S01+S02), `S04A` (96) or `S04B` (96 or more). Keep the frame count; trim or retime the clip if needed.
   For S04-B, the line of light must be lit on film frame 516 (21.5 s, the score's biggest hit). The edit shows plate frame *k* + `slip_frames` at film frame 480 + *k* (`timeline.json`, shot S04-B). The rendered plate's light is first lit on its frame 37, so its slip is 1. For a generated clip whose light is first lit on clip frame *g*, set `slip_frames` to *g* − 36 and supply frames up to 95 + `slip_frames`.
3. Run `python3 06_PIPELINE/edit/finish.py all`. The finish upscales the plate, grades it with the rest of the film, composites the real type and logo, and re-encodes every deliverable. The S01 super is revealed by the rendered line of light (`work/s01_light_line.json`). With a generated S01, check that its line passes the text at about the same moment, or re-time T1 in `timeline.json`.
