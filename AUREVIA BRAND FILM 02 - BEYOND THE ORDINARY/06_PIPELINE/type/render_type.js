// Renders film 02's supers and end logo as transparent PNG layers (1080×1920 CSS px at 2× = 2160×3840;
// the finish downsamples them, so every edge is supersampled).
//   work/type/supers/f####.png   every super (left out of the textless version)
//   work/type/logo/f####.png     the flat mark resolving over the CG mark, the lockup, the sheen
// Frames with nothing on screen are not written; the edit treats a missing frame as empty.
//
// usage: node render_type.js [supers|logo|all] [preview] [frames=a-b[:step] | frames=n,n,…]
'use strict';
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const PIPE = path.resolve(__dirname, '..');
const TL = JSON.parse(fs.readFileSync(path.join(PIPE, 'timeline.json'), 'utf8'));
const MODE = ['supers', 'logo', 'all'].includes(process.argv[2]) ? process.argv[2] : 'all';
const PREVIEW = process.argv.includes('preview');
const FARG = (process.argv.find((x) => x.startsWith('frames=')) || '').slice(7);
const FRAMES = !FARG ? null : FARG.includes('-')
  ? (([r, st]) => { const [a, b] = r.split('-').map(Number); const o = []; for (let f = a; f <= b; f += Number(st || 1)) o.push(f); return o; })(FARG.split(':'))
  : FARG.split(',').map(Number);
const OUTROOT = path.join(PIPE, 'work', 'type');
const FPS = TL.fps, NF = Math.round(TL.duration * FPS);

// Layout (CSS px of the 1080×1920 frame). Instagram Reels covers the top ~14 % and the
// bottom ~35 % with its UI: type sits between 17 % and 60 % of the height.
//  T1  in the black sky above the silver horizon · T2 above the rising steel column
//  T3  alone on black, at the optical centre · T4 in the black above AUREVIA's floating hero screen
//  T5  under the lockup; lockup + T5 are centred on the frame as one group
const TOP = { T1: 352, T2: 352, T3: 918, T4: 300, T5: 1036 };
const cues = TL.type.map((c) => ({ ...c, top: TOP[c.id] }));

// the CG mark's viewBox on screen at its held frame (written by blender/s05_mark.py)
const ms = JSON.parse(fs.readFileSync(path.join(PIPE, 'work', 'render', 'MARK', 'mark_screen.json'), 'utf8'));
const k = 1080 / ms.res[0];
const cgRect = { x: ms.tl[0] * k, y: ms.tl[1] * k, s: (ms.br[0] - ms.tl[0]) * k };

function visible(mode, t) {
  if (mode === 'logo') return t >= TL.logo.dissolve[0] - 0.001;
  return cues.some((c) => t >= c.in - 0.001 && t < c.out + (c.cut ? -0.001 : 0.5));
}

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 2 });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => console.log('[page error]', e.message));
  await page.goto('file://' + path.join(__dirname, 'type.html'));
  await page.evaluate(() => Promise.all([
    document.fonts.load("600 58px 'Mona Sans'"), document.fonts.load("720 15px 'Mona Sans'"),
    document.fonts.load("400 8px 'Martian Mono'")]).then(() => document.fonts.ready));
  const ok = await page.evaluate(() => [document.fonts.check("600 58px 'Mona Sans'"), document.fonts.check("400 8px 'Martian Mono'")]);
  if (!ok.every(Boolean)) throw new Error('brand fonts failed to load');
  const info = await page.evaluate((cfg) => window.setup(cfg),
    { cues, logo: { ...TL.logo }, cgRect, logoWidth: 840, logoCenterY: 900 });
  console.log('layout', JSON.stringify(info));

  fs.mkdirSync(OUTROOT, { recursive: true });
  const maskPath = path.join(OUTROOT, 'lockup_final.png');
  await page.evaluate((t) => window.render(t, 'logo'), TL.duration - 0.2);
  await page.screenshot({ path: maskPath, omitBackground: true });
  await page.evaluate((m) => window.setMask(m), 'data:image/png;base64,' + fs.readFileSync(maskPath).toString('base64'));

  const modes = MODE === 'all' ? ['supers', 'logo'] : [MODE];
  for (const mode of modes) {
    const out = path.join(OUTROOT, `${mode}${PREVIEW ? '_preview' : ''}`);
    fs.mkdirSync(out, { recursive: true });
    const frames = FRAMES || (PREVIEW ? [50, 125, 425, 432, 440, 446, 452, 458, 470, 490, 590, 600, 606, 615, 630, 650, 668, 680, 700, 710, 719] : [...Array(NF).keys()]);
    let n = 0;
    for (const f of frames) {
      const t = f / FPS;
      if (!visible(mode, t)) continue;
      await page.evaluate(([tt, m]) => window.render(tt, m), [t, mode]);
      await page.screenshot({ path: path.join(out, `f${String(f).padStart(4, '0')}.png`), omitBackground: true });
      n++;
    }
    console.log(`${mode}: ${n} frames -> ${out}`);
  }
  await browser.close();
})();
