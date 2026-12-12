// Renders the film's supers and the end logo as transparent 2160×3840 PNG layers.
//   work/type/supers/f####.png  — every on-screen line (left out of the textless version)
//   work/type/logo/f####.png    — the exact AUREVIA lockup: build, sheen and hold (S05)
// Frames with nothing on screen are not written; the edit treats a missing frame as empty.
//
// usage: node render_type.js [supers|logo|all] [preview] [frames=a-b[:step] | frames=n,n,…]
//   preview renders a handful of frames to work/type/<mode>_preview/ for review.
'use strict';
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const PIPE = path.resolve(__dirname, '..');
const TL = JSON.parse(fs.readFileSync(path.join(PIPE, 'timeline.json'), 'utf8'));
const LIGHT_JSON = JSON.parse(fs.readFileSync(path.join(PIPE, 'work', 's01_light_line.json'), 'utf8'));
const MODE = process.argv[2] || 'all';
const PREVIEW = process.argv.includes('preview');
// frames=a-b[:step] or frames=1,2,3 — render only these (previews)
const FARG = (process.argv.find((x) => x.startsWith('frames=')) || '').slice(7);
const FRAMES = !FARG ? null : FARG.includes('-')
  ? (([r, st]) => { const [a, b] = r.split('-').map(Number); const o = []; for (let f = a; f <= b; f += Number(st || 1)) o.push(f); return o; })(FARG.split(':'))
  : FARG.split(',').map(Number);
const OUTROOT = path.join(PIPE, 'work', 'type');
const FPS = TL.fps, NF = Math.round(TL.duration * TL.fps);

// Layout, in CSS px of the 1080×1920 frame (rendered at 2× = 2160×3840).
// Instagram Reels covers the top ~14 % and bottom ~35 % with UI: all type sits
// between 17 % and 60 % of the height, inside 8 % side margins.
//  T1  is written by the S01 line of light as it passes (top-down mask, synced to the CG camera).
//  T2  stacks over the parting monolith, above the canyon's bright floor.
//  T4b sits above the S04-B line of light; T5 sits under the logo.
const TOP = { T1: 326, T2a: 392, T2b: 482, T2c: 572, T3: 326, T4a: 500, T4b: 596, T5: 1068 };
const cues = TL.type.map((c) => ({
  ...c,
  top: TOP[c.id],
  reveal: c.id === 'T1' ? 'light' : 'rise',
  glint: c.id === 'T1',
}));
const light = Object.keys(LIGHT_JSON).map(Number).sort((a, b) => a - b).map((k) => LIGHT_JSON[k].y_screen_from_top);

function visible(mode, t) {
  if (mode === 'logo') return t >= TL.logo.line_draw[0] - 0.001;
  return cues.some((c) => t >= c.in - 0.001 && t < c.out + 0.45);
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
    { cues, light, logo: { ...TL.logo, mask: null }, maxWidth: 900, logoWidth: 676, logoCenterY: 888 });
  console.log('layout', JSON.stringify(info));

  // The sheen is masked by the lockup itself: render its settled state once and
  // hand it back to the page as the sheen's mask (a data URL, so no file-origin rules apply).
  fs.mkdirSync(OUTROOT, { recursive: true });
  const maskPath = path.join(OUTROOT, 'lockup_final.png');
  await page.evaluate(() => window.render(29.5, 'logo'));
  await page.screenshot({ path: maskPath, omitBackground: true });
  const maskUrl = 'data:image/png;base64,' + fs.readFileSync(maskPath).toString('base64');
  await page.evaluate((m) => window.setMask(m), maskUrl);

  const modes = MODE === 'all' ? ['supers', 'logo'] : [MODE];
  for (const mode of modes) {
    const out = path.join(OUTROOT, PREVIEW ? `${mode}_preview` : mode);
    fs.mkdirSync(out, { recursive: true });
    const frames = FRAMES || (PREVIEW
      ? [30, 36, 40, 44, 48, 120, 140, 160, 176, 250, 300, 420, 450, 530, 560, 588, 594, 600, 606, 615, 640, 666, 672, 700]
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
