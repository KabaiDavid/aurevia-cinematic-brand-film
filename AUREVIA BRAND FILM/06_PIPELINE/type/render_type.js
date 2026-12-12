// Renders the film's supers and the end logo as transparent 2160×3840 PNG layers.
//   work/type/supers/f####.png  — every on-screen line (left out of the textless version)
//   work/type/logo/f####.png    — the exact AUREVIA lockup: build, sheen and hold (S05)
// Frames with nothing on screen are not written; the edit treats a missing frame as empty.
//
// usage: node render_type.js [supers|logo|all] [cutdown] [preview] [frames=a-b[:step] | frames=n,n,…]
//   cutdown  renders the 15 s cutdown's re-timed supers and logo (timeline.json → cutdown)
//            to work/type/supers_cut/ and work/type/logo_cut/.
//   preview  renders a handful of frames to work/type/<mode>[_cut]_preview/ for review.
'use strict';
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const PIPE = path.resolve(__dirname, '..');
const TL = JSON.parse(fs.readFileSync(path.join(PIPE, 'timeline.json'), 'utf8'));
const LIGHT_JSON = JSON.parse(fs.readFileSync(path.join(PIPE, 'work', 's01_light_line.json'), 'utf8'));
const MODE = ['supers', 'logo', 'all'].includes(process.argv[2]) ? process.argv[2] : 'all';
const PREVIEW = process.argv.includes('preview');
const CUT = process.argv.includes('cutdown');
const SRC = CUT ? TL.cutdown : TL;           // cues and logo timings of the version being rendered
const SUFFIX = CUT ? '_cut' : '';
// frames=a-b[:step] or frames=1,2,3 — render only these (previews)
const FARG = (process.argv.find((x) => x.startsWith('frames=')) || '').slice(7);
const FRAMES = !FARG ? null : FARG.includes('-')
  ? (([r, st]) => { const [a, b] = r.split('-').map(Number); const o = []; for (let f = a; f <= b; f += Number(st || 1)) o.push(f); return o; })(FARG.split(':'))
  : FARG.split(',').map(Number);
const OUTROOT = process.env.TYPE_OUT || path.join(PIPE, 'work', 'type');   // TYPE_OUT: render elsewhere, e.g. to swap in later
const FPS = TL.fps, NF = Math.round(SRC.duration * TL.fps);

// Layout, in CSS px of the 1080×1920 frame (rendered at 2× = 2160×3840).
// Instagram Reels covers the top ~14 % and bottom ~35 % with UI: all type sits
// between 17 % and 60 % of the height, inside 8 % side margins.
//  T1  is written by the S01 line of light as it passes (top-down mask, synced to the CG camera).
//  T2  stacks over the parting monolith, above the canyon's bright floor.
//  T4b sits above the S04-B line of light; T5 sits under the logo.
const TOP = { T1: 326, T2a: 392, T2b: 482, T2c: 572, T3: 326, T4a: 500, T4b: 596, T5: 1068 };
const cues = SRC.type.map((c) => ({
  ...c,
  top: TOP[c.id],
  reveal: c.id === 'T1' ? 'light' : 'rise',
  glint: c.id === 'T1',
}));
// The S01 light line, per master frame. The cutdown opens later in the same shot
// (T1's light_offset), so its line starts that many frames in.
const T1 = SRC.type.find((c) => c.id === 'T1') || {};
const lightOffset = Math.round((T1.light_offset || 0) * FPS);
const light = Object.keys(LIGHT_JSON).map(Number).sort((a, b) => a - b)
  .map((k) => LIGHT_JSON[k].y_screen_from_top).slice(lightOffset);

function visible(mode, t) {
  if (mode === 'logo') return t >= SRC.logo.line_draw[0] - 0.001;
  return cues.some((c) => t >= c.in - 0.001 && t < c.out + (c.cut ? -0.001 : 0.45));
}

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 2 });
  const page = await ctx.newPage();
  page.on('console', (m) => console.log('[page]', m.text()));
  page.on('pageerror', (e) => console.log('[page error]', e.message));
  await page.goto('file://' + path.join(__dirname, 'type.html'));
  await page.evaluate(() => Promise.all([
    document.fonts.load("620 60px 'Mona Sans'"), document.fonts.load("720 15px 'Mona Sans'"),
    document.fonts.load("400 8px 'Martian Mono'")]).then(() => document.fonts.ready));
  const fontsOk = await page.evaluate(() => [document.fonts.check("620 60px 'Mona Sans'"), document.fonts.check("400 8px 'Martian Mono'")]);
  if (!fontsOk.every(Boolean)) throw new Error('brand fonts failed to load: ' + fontsOk);
  const info = await page.evaluate((cfg) => window.setup(cfg),
    { cues, light, logo: { ...SRC.logo, mask: null }, maxWidth: 900, logoWidth: 676, logoCenterY: 888 });
  console.log('layout', JSON.stringify(info));

  // The sheen is masked by the lockup itself: render its settled state once and
  // hand it back to the page as the sheen's mask (a data URL, so no file-origin rules apply).
  fs.mkdirSync(OUTROOT, { recursive: true });
  const maskPath = path.join(OUTROOT, `lockup_final${SUFFIX}.png`);
  await page.evaluate((t) => window.render(t, 'logo'), SRC.duration - 0.5);
  await page.screenshot({ path: maskPath, omitBackground: true });
  const maskUrl = 'data:image/png;base64,' + fs.readFileSync(maskPath).toString('base64');
  await page.evaluate((m) => window.setMask(m), maskUrl);

  const modes = MODE === 'all' ? ['supers', 'logo'] : [MODE];
  for (const mode of modes) {
    const out = path.join(OUTROOT, `${mode}${SUFFIX}${PREVIEW ? '_preview' : ''}`);
    fs.mkdirSync(out, { recursive: true });
    const frames = FRAMES || (PREVIEW
      ? (CUT ? [0, 12, 24, 40, 136, 150, 165, 190, 205, 240, 255, 265, 290, 300, 312, 320, 336, 345, 355]
        : [30, 36, 40, 44, 48, 120, 140, 160, 176, 250, 300, 420, 450, 530, 560, 588, 594, 600, 606, 615, 640, 666, 672, 700])
      : [...Array(NF).keys()]);
    let n = 0;
    const t0 = Date.now();
    for (const f of frames) {
      const t = f / FPS;
      if (!visible(mode, t)) continue;
      await page.evaluate(([tt, m]) => window.render(tt, m), [t, mode]);
      await page.screenshot({ path: path.join(out, `f${String(f).padStart(4, '0')}.png`), omitBackground: true });
      n++;
    }
    console.log(`${mode}: ${n} frames in ${((Date.now() - t0) / 1000).toFixed(0)}s -> ${out}`);
  }
  await browser.close();
})();
