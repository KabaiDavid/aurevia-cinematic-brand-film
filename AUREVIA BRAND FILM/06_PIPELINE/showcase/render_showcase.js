// Renders S03 · THE DIGITAL WORLD (00:09–00:16, 168 frames) at 2160×3840.
// The real site captures (work/web/<name>_24) play on floating displays in
// showcase.html; this script moves the "camera" (device transforms) per frame.
//
// usage: node render_showcase.js [out_dir] [first-last]
'use strict';
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const PIPE = path.resolve(__dirname, '..');
const WEB = path.join(PIPE, 'work', 'web');
const OUT = process.argv[2] || path.join(PIPE, 'work', 'render', 'S03');
const RANGE = (process.argv[3] || '0-167').split('-').map(Number);
fs.mkdirSync(OUT, { recursive: true });

const lerp = (a, b, t) => a + (b - a) * t;
const ease = (t) => -(Math.cos(Math.PI * Math.min(1, Math.max(0, t))) - 1) / 2;   // in-out sine: a slow, even glide
const frameSrc = (name, i) => 'file://' + path.join(WEB, `${name}_24`, `f${String(i).padStart(4, '0')}.jpg`);

// Screen sizes keep each capture's exact aspect (desktop 1440×900, mobile 390×844).
const DESK = (w) => ({ w, h: w * 900 / 1440 });
const MOB = (w) => ({ w, h: w * 844 / 390 });

// Each shot: [first, last] global S03 frame; devices with start → end poses.
const SHOTS = [
  { id: 'S03-A', f: [0, 47], horizon: 1440, devices: {
      d1: { src: 'aurevia_scroll', s0: 8, ...DESK(1000), x: [540, 540], y: [1020, 1004], z: [0, 70],
            rx: [4, 1.5], ry: [-8, -2.5], glare: [78, 34] } } },
  { id: 'S03-B', f: [48, 83], horizon: 1460, devices: {
      p1: { src: 'havana_mobile', s0: 8, ...MOB(468), x: [548, 536], y: [1088, 1076], z: [0, 55],
            rx: [3, 1], ry: [9, 3.5], glare: [70, 30] } } },
  { id: 'S03-C', f: [84, 119], horizon: 1460, devices: {
      d1: { src: 'seviche_desktop', s0: 8, ...DESK(860), x: [452, 470], y: [930, 924], z: [-90, -40],
            rx: [3, 1.5], ry: [13, 8], glare: [72, 40], zi: 1 },
      p1: { src: 'seviche_mobile', s0: 8, ...MOB(318), x: [822, 806], y: [1150, 1138], z: [70, 110],
            rx: [2, 1], ry: [-11, -6], glare: [30, 62], zi: 2 } } },
  { id: 'S03-D1', f: [120, 131], horizon: 1500, devices: {
      d1: { src: 'molly_desktop', s0: 4, ...DESK(1010), x: [540, 540], y: [1010, 1004], z: [0, 80], rx: [3, 1.5], ry: [-7, -3], glare: [75, 45] } } },
  { id: 'S03-D2', f: [132, 143], horizon: 1500, devices: {
      p1: { src: 'garage_mobile', s0: 4, ...MOB(430), x: [540, 540], y: [1030, 1022], z: [0, 80], rx: [3, 1.5], ry: [8, 3.5], glare: [70, 40] } } },
  { id: 'S03-D3', f: [144, 155], horizon: 1500, devices: {
      d1: { src: 'varanese_desktop', s0: 4, ...DESK(1010), x: [540, 540], y: [1010, 1004], z: [0, 80], rx: [3, 1.5], ry: [7, 3], glare: [30, 60] } } },
  { id: 'S03-D4', f: [156, 167], horizon: 1500, devices: {
      p1: { src: 'wildswann_mobile', s0: 4, ...MOB(430), x: [540, 540], y: [1030, 1022], z: [0, 80], rx: [3, 1.5], ry: [-8, -3.5], glare: [30, 60] } } },
];

function stateAt(g) {
  const shot = SHOTS.find((s) => g >= s.f[0] && g <= s.f[1]);
  const n = shot.f[1] - shot.f[0];
  const u = ease((g - shot.f[0]) / Math.max(1, n));
  const k = g - shot.f[0];
  const devices = {};
  for (const [id, d] of Object.entries(shot.devices)) {
    const s0 = d.s0;
    devices[id] = {
      show: true, src: frameSrc(d.src, s0 + k), w: d.w, h: d.h,
      x: lerp(d.x[0], d.x[1], u), y: lerp(d.y[0], d.y[1], u), z: lerp(d.z[0], d.z[1], u),
      rx: lerp(d.rx[0], d.rx[1], u), ry: lerp(d.ry[0], d.ry[1], u), glare: lerp(d.glare[0], d.glare[1], u),
      zi: d.zi || 1, dim: 0.94,
    };
  }
  return { shot: shot.id, horizonY: shot.horizon, devices };
}

(async () => {
  const browser = await chromium.launch({ args: ['--hide-scrollbars'] });
  const ctx = await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 2 });
  const page = await ctx.newPage();
  await page.goto('file://' + path.join(__dirname, 'showcase.html'));
  const t0 = Date.now();
  for (let g = RANGE[0]; g <= RANGE[1]; g++) {
    const st = stateAt(g);
    await page.evaluate((s) => window.setFrame(s), st);
    const file = path.join(OUT, `f${String(g).padStart(4, '0')}.png`);
    await page.screenshot({ path: file + '.tmp.png', type: 'png' });
    fs.renameSync(file + '.tmp.png', file);
    if (g % 12 === 0) console.log(`S03 frame ${g} ${st.shot} ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  await browser.close();
})();
