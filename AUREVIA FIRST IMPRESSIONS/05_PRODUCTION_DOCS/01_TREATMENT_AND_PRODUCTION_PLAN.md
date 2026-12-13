# AUREVIA — FIRST IMPRESSIONS ARE EVERYTHING
### Treatment and production plan · Instagram Reel 03 · 30 s · 9:16 · 30 fps

## The idea

A first impression is light arriving before words do. The film follows one beam of
golden-hour light. It starts as the sun at the end of a city avenue, then lights a table
at the top of a tower. Next it is the glow of the screens that carry AUREVIA's real work,
then a last ember on the horizon in the dark. Finally it gathers into the one blue line
inside the AUREVIA mark.

The previous reel, *BEYOND DIGITAL*, was night, obsidian and electric blue: a monolith in
the dark. This one keeps the brand's discipline (the same type system, exact logo, same
120 BPM, the same sound family) but moves into warmth: sunset, candlelight, champagne gold.
It is the hospitality-facing face of the studio.

## Look

- **Palette:** deep black, charcoal, champagne gold, warm amber, a little silver in glass and
  titanium. The one cool colour is the logo's own blue line (#3b7bff), and it arrives last.
- **Light:** low sun, about 6.5° above the horizon. We look into it, so buildings become
  silhouettes with lit edges and a gold haze in the distance. Inside, the only light is
  candles, brass pendants and the last of the sun.
- **Camera:** slow, weighted, architectural. Level verticals with lens shift; no
  shake, no whip pans, no speed ramps.
- **Type:** Mona Sans (expanded) for statements, Martian Mono for the descriptor, the
  logo exactly as `Logo.tsx` draws it. One super at a time, inside the Reels safe area.
- **Not used:** particles, HUDs, lens-flare presets, glitch, template transitions, stock footage.

## Structure (120 BPM: one beat = 0.5 s = 15 frames; every cut lands on a beat)

| Time | Scene | Picture | Super | Sound |
|---|---|---|---|---|
| 0–4 s | S01 The opening | Dolly along a city avenue at golden hour, rising toward a tower whose restaurant floor glows through the glass | FIRST IMPRESSIONS / MATTER. | Downbeat on frame 1; a felt-piano motif over F minor 9 |
| 4.0 s | cut | The frame overexposes into warm light and opens inside the tower | — | Crystal ting, the room opens |
| 4–9 s | S02 The emotion | The restaurant at sunset: linen, crystal, candles, brass; a slow track along the tables with a rack focus | YOUR BRAND / DESERVES MORE. | Piano eighths, a soft pulse, strings breathing |
| 9–17 s | S03 The digital experience | Five real AUREVIA sites, captured live, floating in a dark space as large angled panes, one cut per beat-phrase | DESIGNED TO / STAND OUT. | The groove: kick, clap, pluck arpeggio, bass |
| 17–24 s | S04 The impact | The same sites on a laptop and a phone on honed basalt; the studio lights go down at 23 s | BUILT TO MAKE / AN IMPACT. | Brass and strings arrive; hits on each device cut |
| 24–27 s | S05 The brand statement | Darkness and one ember on the horizon | FIRST IMPRESSIONS / ARE EVERYTHING. | Heartbeat, the motif alone, a riser, a breath of silence |
| 27–30 s | S06 Final brand reveal | A warm beam opens, gathers into the mark and becomes its blue line; the lockup resolves; one reflection crosses it | BEYOND THE EXPECTED. | A-flat major at last; the motif resolves |

Shots in S03 and S04 (all from the live sites, scrolled frame by frame):

| Shot | Time | Site | Device |
|---|---|---|---|
| S03-A | 9.0–11.0 | Varanese | desktop |
| S03-B | 11.0–12.5 | Havana Rumba | mobile |
| S03-C | 12.5–14.0 | Seviche | desktop + mobile |
| S03-D | 14.0–15.5 | Buck's Moon Garden | mobile |
| S03-E | 15.5–17.0 | Wild Swann | desktop |
| S04-A | 17.0–19.0 | Buck's Moon Garden | laptop |
| S04-B | 19.0–20.5 | Havana Rumba (menu) | phone, macro |
| S04-C | 20.5–22.0 | NM Autotech | laptop |
| S04-D | 22.0–24.0 | Wild Swann + Seviche | laptop and phone together |

`06_PIPELINE/timeline.json` holds every time above; picture, type and sound are all built from it.

## Production plan: tools and why

| Need | Tool used | Why |
|---|---|---|
| City and restaurant (S01, S02) | Blender 5.3 Cycles, procedural, CPU | No AI video credits were available (5 credits; one 5 s clip costs 35). A path-traced CG world is also controllable, consistent and free of the "AI look" |
| Real websites | Playwright + Chromium, virtual clock, 8 sub-frames per frame, blended in linear light | The brief requires the real sites, not mock-ups; frame-accurate scrolling gives real motion blur |
| Showcase (S03) | HTML/CSS 3D panes rendered by Chromium at 2160×3840 | The pages stay pixel-sharp at 4K |
| Devices (S04) | Blender Cycles; the captures are the screen textures, swapped per frame | Real UI on believable hardware |
| Type and logo | HTML + brand fonts; logo SVG paths taken verbatim from `Logo.tsx` | The logo is the real one, not redrawn |
| Music and sound | Original synthesis in Python (`audio/score.py`) | Fully owned, cleared for Instagram; mixed to −14 LUFS |
| Grade, finish, encode | Python/OpenCV in linear light, ffmpeg x264 | One pass, timeline-locked |
