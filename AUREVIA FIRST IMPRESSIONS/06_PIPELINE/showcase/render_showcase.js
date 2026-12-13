// Renders S03 · THE DIGITAL EXPERIENCE from showcase.html, one frame per film frame.
// usage: node showcase/render_showcase.js [first last] [--test]   (film frames; default 270–509)
'use strict';
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const PIPE = path.resolve(__dirname, '..');
const TL = JSON.parse(fs.readFileSync(path.join(PIPE, 'timeline.json'), 'utf8'));
const FPS = TL.fps;
const args = process.argv.slice(2).filter((a) => !a.startsWith('--'));
const test = process.argv.includes('--test');
const first = args[0] ? +args[0] : Math.round(9.0 * FPS);
const last = args[1] ? +args[1] : Math.round(17.0 * FPS) - 1;
const out = path.join(PIPE, 'work', test ? 'test' : 'render/S03');
fs.mkdirSync(out, { recursive: true });

(async () => {
  const browser = await chromium.launch({ args: ['--allow-file-access-from-files', '--hide-scrollbars'] });
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 2 });
  await page.goto('file://' + path.join(__dirname, 'showcase.html'));
  const t0 = Date.now();
  for (let f = first; f <= last; f++) {
    const file = path.join(out, test ? `S03_f${String(f).padStart(4, '0')}.png` : `f${String(f).padStart(4, '0')}.png`);
    if (!test && fs.existsSync(file)) continue;
    const id = await page.evaluate((t) => window.setTime(t), f / FPS);
    await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
    await page.screenshot({ path: file });
    if (f % 15 === 0) console.log(`S03 frame ${f} ${id} ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  await browser.close();
})();
