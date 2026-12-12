# AUREVIA — BEYOND DIGITAL.
## Creative treatment and scene-by-scene production plan

30-second vertical brand film for Instagram Reels (9:16), plus a textless version and a 15-second cutdown.

---

## 1. What was found before anything was made

| Item | Source | Result |
| --- | --- | --- |
| **Original logo** | `KabaiDavid/aurevia-website`, branch `claude/nice-ptolemy-urpcj6`: `src/components/Logo.tsx`, `public/favicon.svg` | Found. The mark is an SVG: an "A" drawn as two machined blades that do not quite meet, held together by a single line of light (`#3b7bff`). The lockup sets **AUREVIA** in Mona Sans (width 125 %, weight 720, tracking 0.2 em) beside **DEVELOPMENT TECHNOLOGIES** in Martian Mono. The film uses these exact paths and settings. Nothing is redrawn. |
| **Brand tokens** | `src/styles/global.css` | Obsidian `#050608`, graphite `#0c0e11`→`#23272d`, steel `#3a4048`, titanium `#8a919b`, silver `#b6bcc4`, platinum `#e7e9ec`, white `#f6f7f8`, accent blue `#3b7bff` / `#8fb3ff`, a chrome gradient, and the easing curves the site uses. |
| **Typefaces** | site dependencies | **Mona Sans** (variable, SIL OFL) and **Martian Mono** (variable, SIL OFL). They are the brand's own faces and sit squarely in the brief's "premium grotesque" direction, so the film uses them instead of Helvetica or Inter. |
| **Real projects** | `src/content/projects.ts` + live previews | AUREVIA's own site (`aurevia-website.pages.dev`) and nine portfolio projects, eight of them live. The site labels each one truthfully as a *website rebuild*, *redesign* or *digital experience concept* of an existing business's site. |
| **Video generation** | Higgsfield MCP | Connected, but the account holds **5 credits**. One 5-second vertical clip quotes at **35 credits**. **No AI footage was generated** and none is presented as generated. |
| **Rendering capacity** | this machine | 4 CPU cores, no GPU. Blender 5.3 (Cycles path tracer) installed as a Python module, Chromium + Playwright, ffmpeg 6.1, NumPy/SciPy. |

### Consequence for the production
Every CG frame in the film is a **real 3D render** made here: geometry, materials, lights and cameras built in Blender, then path-traced in Cycles. Website footage is **captured frame by frame from the real, live AUREVIA sites**. Typography and the logo are rendered from the brand's own fonts and SVG paths. The score and sound design are **original**, synthesised from scratch, so there are no licensing questions.

Prompts for an AI-generated alternate take of each CG scene are in `02_AI_GENERATION_PROMPTS.md`, ready for when the account has credits. The edit can swap those plates in without changing anything else.

---

## 2. The idea: the world is built from the mark

AUREVIA's mark is two machined blades held together by a single line of light. Its website opens with an aperture of machined blades and a line of light. So the film doesn't borrow a generic sci-fi world. Its architecture is built from the brand's own geometry:

* **S01.** One monumental obsidian blade in darkness. A line of light finds it.
* **S02.** The monolith is revealed to be two machined halves. On the hit they part like the site's aperture, and the camera passes through the polished canyon between them into light.
* **S03.** Through the light, into the work: AUREVIA's real digital experiences.
* **S04.** A nave of leaning blades, then two monumental blades. The line of light ignites between them, and the viewer has just watched the mark being built at architectural scale.
* **S05.** Black. Silence. The real logo, exactly as AUREVIA defines it.

The story is the brand line itself: *we don't follow the future, we build it.* The viewer sees the A assembled before they read the name.

## 3. Visual identity rules for every frame

* **Palette:** obsidian black, deep graphite, metallic silver, chrome, cold white highlights. The brand blue appears **only** as the logo's line of light and as a faint cool edge on the film's light lines, as on the website intro. No neon, no colour washes.
* **Materials:** polished obsidian (black dielectric, very low roughness, hairline seams), machined chrome (metallic, slight anisotropy), mirror-still liquid floor.
* **Light:** narrow strip lights and slits only. Light is always motivated and always a *line*, which is the brand's motif. Beams are subtle.
* **Camera:** slow, precise dollies and cranes. No handheld shake, no Dutch angles, no whip pans. 24 fps, 180° shutter motion blur.
* **Composition:** built for 9:16. Tall blades use the full height. Type and logo stay inside the Reels safe zone: centre column, top 14 % and bottom 35 % kept clear, 8 % side margins.
* **Finishing:** one grade for the whole film, with neutral deep blacks, cool highlights, gentle bloom on light sources, light film grain and a soft vignette.
* **Never:** random particles, glitch transitions, fake HUD interfaces, lens-flare clutter, stock footage, invented UI.

## 4. Typography

* **Faces:** Mona Sans (wide, 125 %) for statements, Martian Mono for small technical labels. Both are the brand's own.
* **Treatment:** all caps, generous tracking, platinum `#e7e9ec`, chrome gradient on the hero line ("WE BUILD IT."). The logo keeps its own flat platinum and titanium. Text enters by *light*: a sweep or line reveal, with tracking settling and blur resolving to sharp. It exits on a short tracking-and-fade, except `WE BUILD IT.`, which goes with the picture on the hard cut to black. No bouncing, no typewriter.
* **Copy (exactly as briefed; spelling verified):**
  `NOTHING GREAT BEGINS ORDINARY.` · `VISION. PRECISION. INNOVATION.` · `WE CREATE DIGITAL EXPERIENCES.` · `WE DON'T FOLLOW THE FUTURE.` · `WE BUILD IT.` · `DIGITAL, REDEFINED.`
  The apostrophe in DON'T is the typographic ’ (U+2019).

## 5. Scene-by-scene specification

Timings are locked in `06_PIPELINE/timeline.json` (24 fps; 720 frames).

### S01 — THE DARKNESS · 00:00–00:04
* **Visual:** total black. At 0.25 s a hairline of cold-white light ignites at the top edge of a monumental obsidian monolith (42 m tall in scene scale, its face a louvre of twelve machined blades). The light is the reflection of a thin strip light sweeping down the polished face, so it travels down the monolith as a precise horizontal line. Hairline seams and chamfered edges glint as it passes. A mirror-still black floor doubles everything.
* **Camera:** 30 mm, level, framed with architectural lens shift so verticals stay parallel. An exact, slow dolly forward. It holds scale and doesn't drift.
* **Hook (first 2 s):** the ignition flash on the top chamfer, the line falling across 40 m of black glass, and a sub-bass bloom with a metallic ring.
* **Type:** `NOTHING GREAT / BEGINS ORDINARY.` is revealed by the passing light line (in 1.05 s, out 3.6 s).
* **Sound:** deep atmospheric bass, metallic resonance at the ignition, air.

### S02 — THE CREATION · 00:04–00:09 (continuous with S01)
* **Visual:** at 3.86 s the centre seam cracks and the hall's light escapes. On the 4.0 s hit the two halves of the monolith part (2.8 s, on the website's own cinematic ease), like the aperture on AUREVIA's site. A slow ripple crosses the liquid-metal floor and bends the reflections.
* **Camera:** the dolly accelerates, aligns with the widening gap and passes through the polished obsidian canyon between the halves into a hall of light.
* **Type:** `VISION.` (4.75 s) · `PRECISION.` (5.5 s) · `INNOVATION.` (6.25 s), stacked, each on a metallic hit, out together at 7.4 s.
* **Transition:** the hall floods white from 8.4 s (in the render itself, not a dissolve). The first website resolves out of that white at 9.0 s.
* **Sound:** gradual cinematic tension: rising strings and synth, ticking metal, a low braam on 4.0 s, and a riser into 9.0 s.

### S03 — THE DIGITAL WORLD · 00:09–00:16
Real AUREVIA work only, captured frame by frame from the live sites (desktop 1440 px wide at 2×, mobile 390 px wide at 3×), with deterministic smooth scrolling.
* **A (9.0–11.0):** AUREVIA's own site, hero with the live 3D aperture, on a floating obsidian-and-chrome display, scrolling from the hero down to *Selected Work*, which hands over to the client work. No super here: the site's own headline is on screen, and a second "WE CREATE …" line would compete with it.
* **B (11.0–12.5):** Havana Rumba (website rebuild), mobile, smooth scroll, phone slowly yawing.
* **C (12.5–14.0):** Seviche (website redesign), desktop and mobile together to show responsiveness.
* **D (14.0–16.0):** on the beat, every 0.5 s: Molly Malone's · Garage on Market · Varanese · Wild Swann, each a close, moving detail.
* **Type:** `WE CREATE / DIGITAL EXPERIENCES.` (11.2–15.45 s), arriving with the client work and holding over the montage, placed clear of the screens.
* **Rule:** no client names in the typography and no claims beyond what AUREVIA's own site states. The screens show the work.
* **Sound:** a rhythmic electronic pulse at 120 BPM, with cuts on the beat.

### S04 — THE IMPACT · 00:16–00:24
* **A (16.0–20.0):** a nave of leaning obsidian blades forming A-shaped arches. Narrow skylights drop subtle silver beams, and the mirror floor carries every reflection. The camera glides fast and low down the nave. Type: `WE DON'T FOLLOW / THE FUTURE.` (16.6–19.85 s).
* **B (20.0–24.0):** the two monumental blades: one tall, leaning right; one shorter, leaning left, its top cut parallel to the first so they never touch. This is the mark's geometry at monumental scale. A crane rises slowly. **21.5 s:** the line of light ignites between them on the biggest hit of the score. Type: `WE BUILD IT.` in chrome from 21.5 s, held until the cut. The light swells, then a **hard cut to black at 24.0 s** takes picture, type and music together.
* **Sound:** a powerful orchestral and electronic crescendo with braams, low drums and a string ostinato, stopping dead at 24.0 s.

### S05 — THE BRAND REVEAL · 00:24–00:30
* **Visual:** complete black and silence (24.0–24.5 s). The logo's line of light draws itself (24.5 s), then the two blades of the mark resolve (24.8 s), the wordmark settles in (25.2 s) and DEVELOPMENT TECHNOLOGIES follows (25.6 s). `DIGITAL, REDEFINED.` appears beneath (26.4 s). A silver reflection sweeps across the logo (27.55 s). Held to the last frame, with the full composition on screen for about 3 seconds.
* **Logo:** the exact SVG paths and font settings from AUREVIA's code, including the blue line of light, scaled uniformly. It isn't redrawn, re-spaced or recoloured. The soft glow that accompanies the line's ignition fades out before the lockup settles, so the held frame is the logo exactly as the website draws it (checked pixel for pixel against the website's own component: see `03_QC_REPORT.md`).
* **Sound:** silence, then the AUREVIA brand sound: a deep boom with a struck metallic chord whose tail resolves to the end.

## 6. Production pipeline (all in `06_PIPELINE/`)

| Stage | Tool | Output |
| --- | --- | --- |
| CG scenes S01–S02, S04 | Blender 5.3 / Cycles (CPU, path traced, OIDN denoise, 180° motion blur), `blender/render_plates.sh` | 16-bit PNG sequences: 1080×1920 (S04-A 900×1600), upscaled in the finish |
| Web captures | Playwright + Chromium, virtual clock (rAF, timers, CSS/WAAPI and video all driven frame by frame); 4 shutter samples per frame (180° at 24 fps), averaged in linear light, then a scroll-aware smear of exactly one sample step on the scrolling layer only | 2880×1800 desktop and 1170×2532 mobile 24 fps sequences |
| S03 showcase | HTML/CSS 3D in Chromium: floating displays with chrome edges, glare and floor reflections; camera moves eased per frame | 2160×3840 frames |
| Type + logo | HTML/CSS in Chromium with the brand fonts, rendered frame by frame with transparency (master and cutdown timings) | 2160×3840 alpha layers |
| Score + sound design | Python (NumPy/SciPy) synthesis, convolution reverb, bus processing, BS.1770-4 loudness and true-peak limiting | 48 kHz / 24-bit mixes + 32-bit float stems |
| Edit, grade, finishing | `edit/finish.py`: OpenCV/NumPy (Lanczos upscale, bloom in linear light, shoulder, vignette, grain, type composite) piped into ffmpeg (x265 10-bit, x264) | 2160×3840 master, textless, 1080×1920 Reels export, 15 s cutdown |

**Two capture problems solved on the way.** (1) The software GPU in the capture browser (SwiftShader) produces NaN pixels at the centre of the website's 3D lens, and the site's bloom spreads them into fully black frames. `capture.js` patches every WebGL fragment shader so non-finite outputs are clamped before they reach the bloom. It changes nothing on frames that were already valid. (2) Four discrete shutter samples still showed four stacked copies of text during fast scrolls. `blend24.py` measures the scroll step from the images and smears the scrolling layer by exactly that step, turning the copies into one continuous blur. Fixed elements (sticky headers, buttons) are detected by motion compensation and stay sharp.

## 7. Deliverables

1. `01_FINAL_EXPORTS/` — 30 s master (2160×3840, 24 fps, H.265), Instagram Reels export (1080×1920, H.264, AAC), textless version, 15 s cutdown.
2. `02_AUDIO/` — final mix (WAV 48 kHz / 24-bit) and stems.
3. `03_SCENE_ASSETS/` — clean scene plates, look-dev stills, type layers, web captures.
4. `04_BRAND_ASSETS/` — the exact logo SVGs taken from the website code, fonts and their licences, brand tokens.
5. `05_PRODUCTION_DOCS/` — this plan, AI generation prompts and the QC report.
6. `06_PIPELINE/` — everything needed to rebuild every frame and sample.
