// The Reels cover's type layers: the film's line (T5, hero style) high in the sky and the exact
// lockup low in the frame, both inside the 3:4 grid crop. → work/type/_cover_supers.png, _cover_logo.png
// edit/finish.py cover composites it over the golden-hour frame.
'use strict';
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const PIPE = path.resolve(__dirname, '..');
const TL = JSON.parse(fs.readFileSync(path.join(PIPE, 'timeline.json'), 'utf8'));
const OUT = path.join(PIPE, 'work', 'type');

(async () => {
  const browser = await chromium.launch();
  const page = await (await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 2 })).newPage();
  await page.goto('file://' + path.join(__dirname, 'type.html'));
  await page.evaluate(() => Promise.all([document.fonts.load("430 56px 'Mona Sans'"), document.fonts.load("720 15px 'Mona Sans'"),
    document.fonts.load("400 8px 'Martian Mono'")]).then(() => document.fonts.ready));
  const t5 = TL.supers.find((c) => c.id === 'T5');
  const cues = [{ ...t5, id: 'C', style: 'hero', top: 360, rule: true, hold: true, in: 0.0, out: 99 }];
  const logo = { line_in: 0.0, mark_in: 0.5, word_in: 0.95, sub_in: 1.2, sheen: [90, 91], mask: null };
  await page.evaluate((cfg) => window.setup(cfg), { cues, logo, maxWidth: 900, logoWidth: 430, logoCenterY: 1530 });
  fs.mkdirSync(OUT, { recursive: true });
  await page.evaluate(() => window.render(6.0, 'supers'));
  await page.screenshot({ path: path.join(OUT, '_cover_supers.png'), omitBackground: true });
  await page.evaluate(() => window.render(6.0, 'logo'));
  await page.screenshot({ path: path.join(OUT, '_cover_logo.png'), omitBackground: true });
  await browser.close();
})();
