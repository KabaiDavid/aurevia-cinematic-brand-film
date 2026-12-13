// Deterministic frame capture of a live website (S03 · THE DIGITAL WORLD).
//
// The page runs on a virtual clock (Playwright clock: Date, timers,
// requestAnimationFrame, performance.now), so GSAP, Lenis, React and WebGL
// advance exactly one step per captured frame. CSS animations and transitions
// are paused at birth and driven to the same virtual time; videos are seeked.
// Nothing is re-created or altered: what is captured is the real, live site
// (one renderer-level guard against software-GPU NaN pixels, see pageInit).
//
// Film 02 addition: an optional `mouse` track ([[ms, x, y], ...], CSS px, eased like the
// scroll) moves a real pointer over the page, for the sites' interactive details.
//
// usage: node capture.js shots.json [shotName ...]
'use strict';
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const PIPE = path.resolve(__dirname, '..');
const T_START = new Date('2026-12-13T12:00:00Z').getTime();

const DEVICES = {
  desktop: { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2, isMobile: false, hasTouch: false },
  mobile: {
    viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true,
    userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1',
  },
};

const easeInOutSine = (t) => -(Math.cos(Math.PI * t) - 1) / 2;
function scrollAt(keys, ms) {
  if (!keys || !keys.length) return 0;
  if (ms <= keys[0][0]) return keys[0][1];
  for (let i = 1; i < keys.length; i++) {
    const [t0, y0] = keys[i - 1];
    const [t1, y1] = keys[i];
    if (ms <= t1) return y0 + (y1 - y0) * easeInOutSine((ms - t0) / (t1 - t0));
  }
  return keys[keys.length - 1][1];
}

function trackAt(keys, ms) {
  if (!keys || !keys.length) return null;
  if (ms <= keys[0][0]) return keys[0].slice(1);
  for (let i = 1; i < keys.length; i++) {
    const a = keys[i - 1], b = keys[i];
    if (ms <= b[0]) { const u = easeInOutSine((ms - a[0]) / (b[0] - a[0])); return [a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u]; }
  }
  return keys[keys.length - 1].slice(1);
}
async function pointer(page, shot, ms) {
  const m = trackAt(shot.mouse, ms);
  if (m) await page.mouse.move(m[0], m[1]);
}

// Runs inside the page before any of its own scripts.
function pageInit() {
  const first = new WeakMap();
  window.__drive = async (vt) => {
    for (const a of document.getAnimations()) {
      let t0 = first.get(a);
      if (t0 === undefined) { t0 = vt; first.set(a, t0); }
      try { if (a.playState !== 'paused') a.pause(); a.currentTime = Math.max(0, vt - t0); } catch (e) { /* ignore */ }
    }
    const vids = [...document.querySelectorAll('video')].filter((v) => v.readyState >= 1 && v.duration > 0);
    await Promise.all(vids.map((v) => new Promise((res) => {
      try {
        v.pause();
        const target = (vt / 1000) % v.duration;
        if (Math.abs(v.currentTime - target) < 0.0005) return res();
        v.addEventListener('seeked', () => res(), { once: true });
        v.currentTime = target;
      } catch (e) { res(); }
    })));
    return vids.length;
  };
  const css = 'html{scroll-behavior:auto !important}' +
    '*,*::before,*::after{animation-play-state:paused !important;caret-color:transparent !important}';
  const add = () => {
    if (document.getElementById('__cap_style')) return true;
    const host = document.head || document.documentElement;
    if (!host) return false;
    const st = document.createElement('style');
    st.id = '__cap_style';
    st.textContent = css;
    host.appendChild(st);
    return true;
  };
  // load every image up front, so nothing pops in mid-shot; keep our style in place
  new MutationObserver((ms) => {
    add();
    for (const m of ms) for (const n of m.addedNodes) {
      if (n.nodeType !== 1) continue;
      const imgs = n.tagName === 'IMG' ? [n] : (n.querySelectorAll ? n.querySelectorAll('img[loading="lazy"]') : []);
      for (const i of imgs) if (i.loading === 'lazy') i.loading = 'eager';
    }
  }).observe(document, { childList: true, subtree: true });
  add();
  document.addEventListener('DOMContentLoaded', add);
  // Software-GPU guard. The capture renders WebGL on SwiftShader, which can return NaN
  // for a degenerate highlight (e.g. the centre vertex of the hero's lens disc); the
  // site's mip-chain bloom then spreads that one pixel into a fully black frame,
  // which a hardware GPU does not show. Every WebGL2 fragment shader's colour
  // output is sanitised (NaN -> 1.0, the highlight it stands for; ±Inf -> ±65504):
  // valid pixels are untouched, nothing in the site's design changes.
  for (const C of [window.WebGL2RenderingContext, window.WebGLRenderingContext]) {
    if (!C) continue;
    const shaderSource = C.prototype.shaderSource;
    C.prototype.shaderSource = function (sh, src) {
      try {
        if (this.getShaderParameter(sh, this.SHADER_TYPE) === this.FRAGMENT_SHADER && /#version\s+300\s+es/.test(src)) {
          const out = src.match(/(?:^|\n)\s*(?:layout\s*\([^)]*\)\s*)?out\s+(?:highp\s+|mediump\s+|lowp\s+)?vec4\s+(\w+)\s*;/);
          const main = /void\s+main\s*\(\s*(?:void)?\s*\)/;
          if (out && main.test(src)) {
            const v = out[1];
            src = src.replace(main, 'void capMainOrig()') +
              `\nvoid main() { capMainOrig(); vec4 capC = ${v}; capC = mix(capC, vec4(1.0), isnan(capC)); ` +
              `capC = mix(capC, sign(capC) * 65504.0, isinf(capC)); ${v} = capC; }\n`;
            window.__nanGuard = (window.__nanGuard || 0) + 1;
          }
        }
      } catch (e) { /* leave the shader as it is */ }
      return shaderSource.call(this, sh, src);
    };
  }
  // a WebGL context lost under load leaves the canvas blank: count it so the frame can be flagged
  window.__glLost = 0;
  document.addEventListener('webglcontextlost', () => { window.__glLost++; }, true);
}

async function captureShot(browser, shot) {
  const dev = DEVICES[shot.device];
  const out = path.join(PIPE, 'work', 'web', shot.name);
  fs.mkdirSync(out, { recursive: true });
  const ctx = await browser.newContext({ ...dev, reducedMotion: 'no-preference', colorScheme: 'dark', locale: 'en-US' });
  const page = await ctx.newPage();
  await page.clock.install({ time: T_START });
  await page.clock.pauseAt(T_START + 1000);
  await page.addInitScript(pageInit);
  // Motion blur like a film camera: the clock runs at out_fps × subframes and,
  // for every output frame, the `samples` steps centred on it (a 180° shutter
  // when samples = subframes / 2) are captured; blend24.py averages them in linear light.
  const outFps = shot.out_fps || 24;
  const S = shot.subframes || 8;
  const M = shot.samples || S / 2;
  const h = Math.floor(M / 2);
  const step = 1000 / (outFps * S);
  console.log(`[${shot.name}] ${shot.url} (${shot.device}) ${outFps} fps, ${M} of ${S} subframes per frame`);
  await page.goto(shot.url, { waitUntil: 'load', timeout: 90000 });
  await page.evaluate(() => document.fonts && document.fonts.ready);
  try { await page.waitForLoadState('networkidle', { timeout: 20000 }); } catch (e) { /* streams keep it busy */ }

  // pre-roll on the virtual clock (intro animations, hero settles), in coarse steps
  // up to the first sample of frame 0
  const pre = shot.preroll_ms || 0;
  const startAt = pre - h * step;
  let vt = 0;
  const coarse = 1000 / 48;
  while (vt + coarse <= startAt) {
    await page.evaluate((y) => window.scrollTo(0, y), scrollAt(shot.scroll, vt + coarse - pre));
    await pointer(page, shot, vt + coarse - pre);
    await page.clock.runFor(coarse);
    vt += coarse;
    await page.evaluate((t) => window.__drive(t), vt);
  }
  if (startAt - vt > 0.001) { await page.clock.runFor(startAt - vt); vt = startAt; await page.evaluate((t) => window.__drive(t), vt); }
  try { await page.waitForLoadState('networkidle', { timeout: 15000 }); } catch (e) { /* ignore */ }

  const n = Math.round((shot.duration_ms / 1000) * outFps);
  const t0 = Date.now();
  let lost = await page.evaluate(() => window.__glLost || 0);
  const lostFrames = [];
  if (lost) console.log(`  !! WebGL context lost ${lost}x during pre-roll`);
  // grid index g: virtual time pre + g·step; frame k's samples are g = k·S − h … k·S − h + M − 1
  for (let g = -h; g <= (n - 1) * S - h + M - 1; g++) {
    const r = (((g + h) % S) + S) % S;
    const k = (g + h - r) / S;
    if (g > -h) {
      await page.evaluate((y) => window.scrollTo(0, y), scrollAt(shot.scroll, g * step));
      await pointer(page, shot, g * step);
      await page.clock.runFor(step);
      vt += step;
      await page.evaluate((t) => window.__drive(t), vt);
    }
    if (r >= M) continue;
    await page.evaluate(() => new Promise((res) => {
      const imgs = [...document.images].filter((i) => !i.complete);
      if (!imgs.length) return res();
      Promise.all(imgs.map((i) => i.decode().catch(() => {}))).then(res);
    }));
    await page.screenshot({ path: path.join(out, `f${String(k).padStart(4, '0')}_${r}.jpg`), type: 'jpeg', quality: 93 });
    const lostNow = await page.evaluate(() => window.__glLost || 0);
    if (lostNow > lost) { console.log(`  !! WebGL context lost before frame ${k}`); lostFrames.push(k); lost = lostNow; }
    if (r === 0 && k % 12 === 0) console.log(`  frame ${k}/${n}  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  if (lostFrames.length) console.log(`[${shot.name}] WARNING: WebGL context lost at frames ${lostFrames.join(', ')}; re-capture with the CPU free`);
  fs.writeFileSync(path.join(out, 'shot.json'), JSON.stringify({ ...shot, out_fps: outFps, subframes: S, samples: M, frames: n, gl_context_lost_at: lostFrames, captured: new Date().toISOString() }, null, 1));
  await ctx.close();
}

(async () => {
  const shots = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const only = process.argv.slice(3);
  const browser = await chromium.launch({
    args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--hide-scrollbars'],
  });
  for (const s of shots) {
    if (only.length && !only.includes(s.name)) continue;
    try { await captureShot(browser, s); } catch (e) { console.error(`[${s.name}] FAILED`, e.message); }
  }
  await browser.close();
})();
