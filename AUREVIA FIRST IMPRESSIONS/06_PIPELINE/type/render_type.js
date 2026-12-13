// Renders the supers and the end logo as transparent 2160×3840 PNG layers.
//   work/type/supers/f####.png  — every on-screen line (left out of the textless version)
//   work/type/logo/f####.png    — the exact AUREVIA lockup: line of light, build, sheen, hold (S06)
// Frames with nothing on screen are not written; the edit treats a missing frame as empty.
// usage: node type/render_type.js [supers|logo|all] [frames=a-b[:step] | frames=n,n,…] [preview]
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

// Layout in CSS px of the 1080×1920 frame (rendered at 2× = 2160×3840). Reels covers
// the top ~14 % and bottom ~35 % with its UI, so every line sits between 17 % and 60 %
// of the height, inside 8 % side margins.
const STYLE = {
  T1: { style: 'statement', top: 330, rule: true }, T2: { style: 'statement', top: 330, rule: true },
  T3: { style: 'statement', top: 330, rule: true }, T4: { style: 'statement', top: 330, rule: true },
  T5: { style: 'hero', top: 790, rule: true }, T6: { style: 'tag', top: 1012, rule: false, hold: true },
};
const cues = TL.supers.map((c) => ({ ...c, ...STYLE[c.id] }));

function visible(mode, t) {
  if (mode === 'logo') return t >= TL.logo.line_in - 0.001;
  return cues.some((c) => t >= c.in - 0.001 && t < c.out + (c.hold ? 1 : 0.5));
}

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 2 });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => console.log('[page error]', e.message));
  await page.goto('file://' + path.join(__dirname, 'type.html'));
  await page.evaluate(() => Promise.all([
    document.fonts.load("430 56px 'Mona Sans'"), document.fonts.load("720 15px 'Mona Sans'"),
    document.fonts.load("400 8px 'Martian Mono'")]).then(() => document.fonts.ready));
  const ok = await page.evaluate(() => [document.fonts.check("430 56px 'Mona Sans'"), document.fonts.check("400 8px 'Martian Mono'")]);
  if (!ok.every(Boolean)) throw new Error('brand fonts failed to load: ' + ok);
  const info = await page.evaluate((cfg) => window.setup(cfg), { cues, logo: { ...TL.logo, mask: null }, maxWidth: 900, logoWidth: 640, logoCenterY: 900 });
  console.log('layout', JSON.stringify(info));
  fs.mkdirSync(OUTROOT, { recursive: true });
  // the settled lockup, alone: the sheen's mask and the logo check's reference
  const maskPath = path.join(OUTROOT, 'lockup_final.png');
  await page.evaluate((t) => window.render(t, 'logo'), TL.duration - 0.1);
  await page.screenshot({ path: maskPath, omitBackground: true });
  await page.evaluate((m) => window.setMask(m), 'data:image/png;base64,' + fs.readFileSync(maskPath).toString('base64'));
  fs.writeFileSync(path.join(OUTROOT, 'layout.json'), JSON.stringify(info, null, 1));

  const modes = MODE === 'all' ? ['supers', 'logo'] : [MODE];
  for (const mode of modes) {
    const out = path.join(OUTROOT, mode + (PREVIEW ? '_preview' : ''));
    fs.mkdirSync(out, { recursive: true });
    const frames = FRAMES || [...Array(NF).keys()];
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
