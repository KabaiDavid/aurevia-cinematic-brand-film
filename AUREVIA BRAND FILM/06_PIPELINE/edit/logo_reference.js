// logo_reference.js — the AUREVIA lockup rendered straight from the website's own source,
// for QC: the film's settled logo (work/type/lockup_final.png) must match it.
//
// The markup and text come from 04_BRAND_ASSETS/logo/SOURCE_Logo.tsx, the styles from
// SOURCE_Logo.module.css (verbatim), the colours and fonts from aurevia-tokens.json and
// 04_BRAND_ASSETS/fonts. Nothing here is shared with the film's own type page
// (06_PIPELINE/type/type.html) except the size and position the film gives the lockup:
// 676 CSS px wide, centred at y = 888 on the 1080×1920 frame, rendered at 2× (2160×3840).
//
// usage: node logo_reference.js   → work/qc/logo_reference.png
'use strict';
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const PIPE = path.resolve(__dirname, '..');
const ROOT = path.resolve(PIPE, '..');
const LOGO = path.join(ROOT, '04_BRAND_ASSETS', 'logo');
const FONTS = path.join(ROOT, '04_BRAND_ASSETS', 'fonts');
const OUT = path.join(PIPE, 'work', 'qc', 'logo_reference.png');

const tsx = fs.readFileSync(path.join(LOGO, 'SOURCE_Logo.tsx'), 'utf8');
const css = fs.readFileSync(path.join(LOGO, 'SOURCE_Logo.module.css'), 'utf8');
const tok = JSON.parse(fs.readFileSync(path.join(LOGO, 'aurevia-tokens.json'), 'utf8'));

// The Mark's SVG body (two blades and the line of light) and the two lines of text, as written in the component.
const svgOpen = tsx.match(/<svg [^>]*viewBox="([^"]+)"[^>]*>/);
const svgBody = tsx.match(/<svg [^>]*>([\s\S]*?)<\/svg>/)[1].replace(/\s*\n\s*/g, '');
const word = tsx.match(/styles\.word\}>([^<]+)</)[1];
const sub = tsx.match(/styles\.sub\}>([^<]+)</)[1];
if (!svgOpen || !svgBody.includes('<path') || !word || !sub) throw new Error('could not read the Logo component');

const html = `<!doctype html><html><head><meta charset="utf-8"><style>
@font-face { font-family: 'Mona Sans'; src: url('file://${FONTS}/MonaSans-Variable-latin.woff2') format('woff2');
             font-weight: 200 900; font-stretch: 75% 125%; font-display: block; }
@font-face { font-family: 'Martian Mono'; src: url('file://${FONTS}/MartianMono-Variable-latin.woff2') format('woff2');
             font-weight: 100 800; font-stretch: 75% 112.5%; font-display: block; }
:root { --platinum: ${tok.color.platinum}; --titanium: ${tok.color.titanium};
        --font-sans: 'Mona Sans', sans-serif; --font-mono: 'Martian Mono', monospace; --ease-out: ${tok.easing.out}; }
html, body { margin: 0; width: 1080px; height: 1920px; overflow: hidden; background: transparent; }
#wrap { position: absolute; left: 0; right: 0; top: 0; display: flex; justify-content: center; }
/* SOURCE_Logo.module.css, verbatim */
${css}
</style></head><body>
<div id="wrap"><span class="logo" id="lockup"><svg class="mark" width="28" height="28" viewBox="${svgOpen[1]}" fill="none">${svgBody}</svg><span class="words"><span class="word">${word}</span><span class="sub">${sub}</span></span></span></div>
</body></html>`;

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 2 });
  const page = await ctx.newPage();
  const tmp = path.join(PIPE, 'work', 'qc', 'logo_reference.html');
  fs.mkdirSync(path.dirname(tmp), { recursive: true });
  fs.writeFileSync(tmp, html);
  await page.goto('file://' + tmp);
  await page.evaluate(() => Promise.all([document.fonts.load("720 15px 'Mona Sans'"), document.fonts.load("400 8px 'Martian Mono'")])
    .then(() => document.fonts.ready));
  const ok = await page.evaluate(() => [document.fonts.check("720 15px 'Mona Sans'"), document.fonts.check("400 8px 'Martian Mono'")]);
  if (!ok.every(Boolean)) throw new Error('brand fonts failed to load');
  const info = await page.evaluate(() => {
    const lk = document.getElementById('lockup');
    const w0 = lk.getBoundingClientRect().width;
    lk.style.zoom = 676 / w0;
    const h = lk.getBoundingClientRect().height;
    document.getElementById('wrap').style.top = (888 - h / 2) + 'px';
    const r = lk.getBoundingClientRect();
    return { zoom: 676 / w0, left: r.left, top: r.top, width: r.width, height: r.height };
  });
  await page.screenshot({ path: OUT, omitBackground: true });
  console.log('reference lockup', JSON.stringify(info), '->', OUT);
  await browser.close();
})();
