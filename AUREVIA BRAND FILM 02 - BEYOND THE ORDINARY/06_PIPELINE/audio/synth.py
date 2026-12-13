"""synth.py — the synthesis, mixing and mastering toolkit shared by AUREVIA's brand films.

Band-limited oscillators, modal metal, filtered noise, a synthetic convolution hall,
BS.1770-4 loudness, a true-peak look-ahead limiter and 24-bit WAV writing. Carried
over unchanged from film 01's score.py (where it was written), so both films share one
sonic toolkit; film 02's own arrangement lives in score.py.
"""
import json
import os
import re
import sys
import wave
import zlib

import numpy as np
from scipy import signal as sg
from scipy.ndimage import maximum_filter1d
from scipy.io import wavfile

SR = 48000
PIPE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(PIPE)
AUDIO_OUT = os.path.join(ROOT, '02_AUDIO')
TL = json.load(open(os.path.join(PIPE, 'timeline.json'), encoding='utf-8'))
TARGET_LUFS, CEILING_DBTP = -14.0, -1.0   # the delivery spec, for every delivered file
NAME = 'BEYOND_THE_ORDINARY'
CODEC_HEADROOM_DB = 1.5   # AAC encoding overshoots this mix by up to 1.25 dB on a single transient: the mix is limited
                          # 1.5 dB under the ceiling (-2.5 dBTP), so every MP4 stays under it too, not only the WAV
SUB_TRIM, PAD_TRIM = 0.22, 1.0    # sustained lows sit under the hits; the music lives in the mids (phones)
MID_LIFT = 1.7                    # strings, brass, arp, choir

# ───────────────────────── notes ─────────────────────────
_PC = {'C': 0, 'C#': 1, 'Db': 1, 'D': 2, 'D#': 3, 'Eb': 3, 'E': 4, 'F': 5, 'F#': 6, 'Gb': 6,
       'G': 7, 'G#': 8, 'Ab': 8, 'A': 9, 'A#': 10, 'Bb': 10, 'B': 11}


def hz(name):
    m = re.fullmatch(r'([A-G][b#]?)(-?\d)', name)
    midi = 12 * (int(m.group(2)) + 1) + _PC[m.group(1)]
    return 440.0 * 2 ** ((midi - 69) / 12)


def tsec(dur):
    return np.arange(int(round(dur * SR))) / SR


def rng_for(*key):
    return np.random.default_rng(zlib.crc32(repr(key).encode()))


SEED = 20261212
R = np.random.default_rng(SEED)   # reseeded for each version in __main__, so 'all' renders what each version alone would

# ───────────────────────── DSP ─────────────────────────


def saw(freq, dur, phase=None):
    """Band-limited sawtooth (PolyBLEP); freq is a scalar or a per-sample array."""
    n = int(round(dur * SR))
    fr = np.full(n, float(freq)) if np.isscalar(freq) else np.asarray(freq, float)[:n]
    dt = fr / SR
    ph = (np.cumsum(dt) + (R.random() if phase is None else phase)) % 1.0
    y = 2.0 * ph - 1.0
    m = ph < dt
    x = ph[m] / dt[m]
    y[m] -= x + x - x * x - 1.0
    m = ph > 1.0 - dt
    x = (ph[m] - 1.0) / dt[m]
    y[m] -= x * x + x + x + 1.0
    return y


def sine(freq, dur, phase=0.0):
    n = int(round(dur * SR))
    fr = np.full(n, float(freq)) if np.isscalar(freq) else np.asarray(freq, float)[:n]
    return np.sin(2 * np.pi * np.cumsum(fr) / SR + phase)


def noise(dur, seed=None):
    g = R if seed is None else np.random.default_rng(seed)
    return g.standard_normal(int(round(dur * SR)))


def brown(dur):
    w = noise(dur)
    b = sg.lfilter([1.0], [1.0, -0.995], w)
    return b / (np.abs(b).max() + 1e-9)


def sos(kind, fc, order=2, q=None):
    if kind == 'band':
        return sg.butter(order, fc, 'bandpass', fs=SR, output='sos')
    return sg.butter(order, fc, kind, fs=SR, output='sos')


def filt(x, kind, fc, order=2):
    return sg.sosfilt(sos(kind, fc, order), x)


def rbj(kind, fc, q):
    w0 = 2 * np.pi * fc / SR
    c, s = np.cos(w0), np.sin(w0)
    al = s / (2 * q)
    if kind == 'low':
        b = [(1 - c) / 2, 1 - c, (1 - c) / 2]
    elif kind == 'high':
        b = [(1 + c) / 2, -(1 + c), (1 + c) / 2]
    else:  # constant-peak band-pass
        b = [al, 0.0, -al]
    a = [1 + al, -2 * c, 1 - al]
    return np.array(b) / a[0], np.array(a) / a[0]


def tvf(x, fc, kind='low', q=0.707, block=64):
    """Time-varying biquad: fc is a per-sample cutoff/centre array."""
    y = np.empty_like(x)
    zi = np.zeros(2)
    fc = np.clip(np.asarray(fc, float), 20.0, SR * 0.45)
    for s in range(0, len(x), block):
        b, a = rbj(kind, fc[min(s + block // 2, len(x) - 1)], q)
        y[s:s + block], zi = sg.lfilter(b, a, x[s:s + block], zi=zi)
    return y


def env_ar(dur, att, rel, curve=1.0):
    t = tsec(dur)
    e = np.minimum(1.0, t / max(att, 1e-4)) * np.clip((dur - t) / max(rel, 1e-4), 0, 1)
    return e ** curve


def env_exp(dur, att, decay):
    t = tsec(dur)
    return np.minimum(1.0, t / max(att, 1e-4)) * np.exp(-t / decay)


def fade_tail(x, ms=8):
    n = int(SR * ms / 1000)
    if len(x) > 2 * n:
        x[-n:] *= np.linspace(1, 0, n)
    return x


def pan2(x, pan):
    a = (pan + 1) * np.pi / 4
    return np.vstack([x * np.cos(a), x * np.sin(a)]) * np.sqrt(2)


# ───────────────────────── reverb ─────────────────────────

def make_ir(length, rt_low, rt_high, predelay, seed):
    g = np.random.default_rng(seed)
    t = tsec(length)
    out = []
    for ch in range(2):
        w = g.standard_normal(len(t))
        lo = filt(w, 'low', 350)
        hi = filt(w, 'high', 2800)
        mid = w - lo - hi
        dec = lambda rt: np.exp(-6.9078 * t / rt)
        ir = lo * dec(rt_low) + mid * dec(0.5 * (rt_low + rt_high)) + hi * dec(rt_high)
        ir *= 1 - np.exp(-t / 0.012)
        for d, gain in ((0.011, 0.5), (0.019, 0.35), (0.029, 0.28), (0.041, 0.2)):   # early reflections
            i = int((d + 0.003 * ch) * SR)
            ir[i] += gain * (1 if g.random() > 0.5 else -1) * 6
        ir = np.concatenate([np.zeros(int(predelay * SR)), ir])
        out.append(ir)
    ir = np.array(out)
    return ir / np.sqrt((ir ** 2).sum(axis=1, keepdims=True))


HALL = make_ir(4.2, 3.4, 1.5, 0.024, 7)
ROOM = make_ir(1.4, 1.0, 0.5, 0.008, 11)


def convolve(st, ir):
    n = st.shape[1]
    return np.vstack([sg.fftconvolve(st[0], ir[0])[:n], sg.fftconvolve(st[1], ir[1])[:n]])


# ───────────────────────── buses ─────────────────────────

class Bus:
    def __init__(self, name, dur):
        self.name = name
        self.n = int(round(dur * SR))
        self.dry = np.zeros((2, self.n))
        self.hall = np.zeros((2, self.n))
        self.room = np.zeros((2, self.n))

    def add(self, t0, sig, gain=1.0, pan=0.0, hall=0.0, room=0.0):
        st = pan2(sig, pan) if sig.ndim == 1 else sig
        st = st * gain
        i0 = int(round(t0 * SR))
        a, b = max(0, i0), min(self.n, i0 + st.shape[1])
        if b <= a:
            return
        seg = st[:, a - i0:b - i0]
        self.dry[:, a:b] += seg
        if hall:
            self.hall[:, a:b] += seg * hall
        if room:
            self.room[:, a:b] += seg * room

    def render(self):
        return self.dry + convolve(self.hall, HALL) * 0.9 + convolve(self.room, ROOM) * 0.8


# ───────────────────────── instruments ─────────────────────────

PLATE = [1.0, 1.594, 2.136, 2.296, 2.653, 2.918, 3.156, 3.501, 4.06, 4.65]
BELL = [0.5, 1.0, 1.183, 1.506, 2.0, 2.514, 2.662, 3.011, 4.166]


def metal(f0, dur, decay, ratios=PLATE, bright=0.6, strike=0.15):
    t = tsec(dur)
    y = np.zeros_like(t)
    g = rng_for('metal', round(f0, 2), round(decay, 2))
    for k, r in enumerate(ratios):
        fk = f0 * r
        if fk > SR * 0.45:
            continue
        amp = (bright ** k) * (0.7 + 0.6 * g.random())
        y += amp * np.sin(2 * np.pi * fk * t + g.random() * 6.28) * np.exp(-t / (decay * (1.0 - 0.06 * k)))
    y *= np.minimum(1, t / 0.002)
    s = filt(noise(dur), 'high', 3000) * np.exp(-t / 0.012) * strike
    out = y / (np.abs(y).max() + 1e-9) + s
    return fade_tail(out)


def sub(freq, dur, att=0.03, decay=None, rel=0.3, sat=1.2, drop=0.0, drop_t=0.25):
    t = tsec(dur)
    fr = freq * (1 + drop * np.exp(-t / drop_t))
    y = sine(fr, dur)
    if sat:
        y = np.tanh(sat * y) / np.tanh(sat)
    e = np.minimum(1, t / att) * np.clip((dur - t) / rel, 0, 1)
    if decay:
        e *= np.exp(-t / decay)
    return y * e * SUB_TRIM


def taiko(pitch, dur=1.6, decay=0.42, snap=0.9):
    t = tsec(dur)
    fr = pitch * (1 + 0.9 * np.exp(-t / 0.018))
    body = sine(fr, dur) * np.exp(-t / decay)
    over = sine(pitch * 2.31, dur, 1.0) * np.exp(-t / (decay * 0.35)) * 0.35
    skin = filt(noise(dur), 'band', (180, 1600)) * np.exp(-t / 0.035) * snap
    y = (body + over + skin) * np.minimum(1, t / 0.0015)
    return fade_tail(y / (np.abs(y).max() + 1e-9))


def kick(dur=0.6):
    t = tsec(dur)
    fr = 52 + 120 * np.exp(-t / 0.03)
    y = sine(fr, dur) * np.exp(-t / 0.17)
    y += sine(96, dur, 0.5) * np.exp(-t / 0.05) * 0.45
    y += filt(noise(dur), 'high', 2500) * np.exp(-t / 0.004) * 0.35
    return fade_tail(np.tanh(1.4 * y) / np.tanh(1.4))


def hat(open_=False):
    dur = 0.45 if open_ else 0.12
    t = tsec(dur)
    y = filt(noise(dur), 'high', 7200, 4) * np.exp(-t / (0.11 if open_ else 0.022))
    y += filt(metal(6200, dur, 0.05 if not open_ else 0.2, bright=0.8, strike=0.0), 'high', 5000) * 0.25
    return fade_tail(y / (np.abs(y).max() + 1e-9))


def crash(dur=3.0):
    t = tsec(dur)
    y = filt(noise(dur), 'high', 3200, 2) * np.exp(-t / 0.9)
    y += filt(metal(420, dur, 1.2, bright=0.85, strike=0.0), 'high', 1500) * 0.5 * np.exp(-t / 0.7)
    y *= np.minimum(1, t / 0.004)
    st = np.vstack([y, filt(noise(dur), 'high', 3200, 2) * np.exp(-t / 0.9) * np.minimum(1, t / 0.004) + 0.5 * y])
    return fade_tail(st[0] / (np.abs(st).max() + 1e-9)), fade_tail(st[1] / (np.abs(st).max() + 1e-9))


def cymbal(dur=3.0):
    l, r = crash(dur)
    return np.vstack([l, r])


def tick():
    dur = 0.08
    t = tsec(dur)
    y = filt(noise(dur), 'band', (2500, 9000)) * np.exp(-t / 0.006)
    y += sine(3520, dur) * np.exp(-t / 0.012) * 0.4
    return fade_tail(y / (np.abs(y).max() + 1e-9))


def snare(dur=0.35):
    t = tsec(dur)
    y = filt(noise(dur), 'band', (900, 7000)) * np.exp(-t / 0.07)
    y += sine(190 * (1 + 0.3 * np.exp(-t / 0.01)), dur) * np.exp(-t / 0.05) * 0.6
    return fade_tail(y / (np.abs(y).max() + 1e-9))


def impact(size=1.0, dur=5.0, metal_f=110.0):
    """A cinematic hit: sub drop, body, crack, low metallic bloom."""
    t = tsec(dur)
    drop = sine(27 + 48 * np.exp(-t / 0.22), dur) * np.exp(-t / (1.3 * size)) * np.minimum(1, t / 0.004)
    body = sine(58 * (1 + 1.2 * np.exp(-t / 0.02)), dur) * np.exp(-t / 0.32)
    crack = filt(noise(dur), 'high', 900) * np.exp(-t / 0.05) * 0.55
    boom = filt(noise(dur), 'low', 220) * np.exp(-t / 0.5) * 1.3
    slam = filt(noise(dur), 'band', (250, 2200)) * np.exp(-t / 0.14) * 0.9
    ring = metal(metal_f, dur, 1.8 * size, bright=0.55, strike=0.0) * 0.35
    y = 0.75 * np.tanh(1.3 * drop) + 0.8 * body + 1.3 * crack + boom + slam + ring
    return fade_tail(0.8 * y / (np.abs(y).max() + 1e-9))


def pad(notes, dur, att=0.6, rel=0.8, cutoff=1400.0, voices=5, detune=9.0, cut_end=None, air=0.0):
    """Wide supersaw ensemble (string/synth pad), slowly filtered."""
    t = tsec(dur)
    out = np.zeros((2, len(t)))
    for i, nm in enumerate(notes):
        f0 = hz(nm)
        for v in range(voices):
            c = (v - (voices - 1) / 2) / max(1, (voices - 1) / 2)
            fr = f0 * 2 ** (c * detune / 1200) * (1 + 0.0016 * np.sin(2 * np.pi * (4.6 + 0.37 * v) * t + v))
            x = saw(fr, dur) / voices
            out += pan2(x, 0.75 * c * (1 if i % 2 else -1)) * 0.5
    fc = np.full(len(t), cutoff) if cut_end is None else cutoff * (cut_end / cutoff) ** (t / dur)
    out = np.vstack([tvf(out[0], fc), tvf(out[1], fc)])
    out = np.vstack([filt(out[0], 'high', 110), filt(out[1], 'high', 110)])
    e = env_ar(dur, att, rel, 1.0)
    out *= e / max(1, len(notes) ** 0.5) * PAD_TRIM
    if air:
        a = filt(noise(dur), 'high', 5000) * e * air
        out += pan2(a, 0)
    return out


def brass(notes, dur, att=0.18, rel=0.5, peak=2600.0, base=900.0, swell=1.0):
    t = tsec(dur)
    out = np.zeros((2, len(t)))
    for i, nm in enumerate(notes):
        f0 = hz(nm)
        scoop = 1 - 0.012 * np.exp(-t / 0.06)
        for v in range(3):
            x = saw(f0 * scoop * 2 ** ((v - 1) * 6 / 1200), dur) / 3
            out += pan2(x, (v - 1) * 0.5 * (1 if i % 2 else -1)) * 0.5
    fc = base + (peak - base) * (1 - np.exp(-t / att)) * np.exp(-t / 1.4) + 300 * swell * (t / dur)
    out = np.vstack([tvf(out[0], fc, q=0.9), tvf(out[1], fc, q=0.9)])
    e = np.minimum(1, t / att) ** 1.5 * np.clip((dur - t) / rel, 0, 1) * (0.75 + 0.25 * swell * t / dur)
    out = np.vstack([filt(out[0], 'high', 80), filt(out[1], 'high', 80)])
    return out * e / max(1, len(notes) ** 0.5) * MID_LIFT


def choir(notes, dur, att=0.5, rel=0.8):
    """Formant-filtered saws: a wordless 'ah' for the climax."""
    t = tsec(dur)
    out = np.zeros(len(t))
    for nm in notes:
        for v in range(4):
            out += saw(hz(nm) * 2 ** ((v - 1.5) * 7 / 1200) * (1 + 0.004 * np.sin(2 * np.pi * 5.2 * t + v)), dur)
    y = sum(g * filt(out, 'band', (fc * 0.85, fc * 1.15)) for fc, g in ((780, 1.0), (1150, 0.55), (2850, 0.25)))
    y *= env_ar(dur, att, rel)
    return MID_LIFT * y / (np.abs(y).max() + 1e-9)


def string_note(nm, dur, accent=1.0):
    t = tsec(dur)
    f0 = hz(nm)
    x = (saw(f0, dur) + saw(f0 * 1.004, dur) + 0.6 * saw(f0 * 0.997, dur)) / 2.6
    fc = 700 + 2400 * accent * np.exp(-t / 0.07)
    y = tvf(x, fc, q=0.8)
    e = np.minimum(1, t / 0.006) * np.exp(-t / (0.09 + 0.05 * accent))
    return fade_tail(filt(y, 'high', 90) * e * MID_LIFT)


def pluck(nm, dur, bright=1.0):
    t = tsec(dur)
    x = saw(hz(nm), dur) + 0.5 * saw(hz(nm) * 1.003, dur)
    y = tvf(x, 350 + 3200 * bright * np.exp(-t / 0.06), q=1.1)
    return fade_tail(y * np.minimum(1, t / 0.002) * np.exp(-t / 0.16) * MID_LIFT)


def bass_note(nm, dur):
    t = tsec(dur)
    x = saw(hz(nm), dur)
    y = filt(tvf(x, 320 + 1500 * np.exp(-t / 0.05), q=0.9) + 0.15 * sine(hz(nm), dur), 'high', 40)
    return fade_tail(y * np.minimum(1, t / 0.003) * np.exp(-t / 0.22))


def riser(dur, f_lo=250.0, f_hi=9000.0, tone=None, curve=2.2):
    t = tsec(dur)
    u = t / dur
    fc = f_lo * (f_hi / f_lo) ** (u ** 1.3)
    y = tvf(noise(dur), fc, 'band', q=2.2) * 2.0
    if tone:
        g = hz(tone[0]) * (hz(tone[1]) / hz(tone[0])) ** u
        y += 0.25 * (saw(g, dur) + saw(g * 1.005, dur))
    y *= u ** curve
    y[-int(0.004 * SR):] *= np.linspace(1, 0, int(0.004 * SR))
    return y / (np.abs(y).max() + 1e-9)


def whoosh(dur, f_lo=300.0, f_hi=4500.0, pan_from=-0.6, pan_to=0.6):
    t = tsec(dur)
    u = t / dur
    bell = np.sin(np.pi * u) ** 2
    fc = f_lo * (f_hi / f_lo) ** bell
    y = tvf(noise(dur), fc, 'band', q=1.4) * bell
    y /= np.abs(y).max() + 1e-9
    p = pan_from + (pan_to - pan_from) * (3 * u ** 2 - 2 * u ** 3)
    a = (p + 1) * np.pi / 4
    return np.vstack([y * np.cos(a), y * np.sin(a)]) * np.sqrt(2)


def reverse_swell(dur, bright=False):
    x = np.zeros(int(0.3 * SR))
    x[:int(0.25 * SR)] = noise(0.25) * np.exp(-tsec(0.25) / 0.05)
    if not bright:
        x = filt(x, 'low', 2500)
    pre = int(0.024 * SR)   # skip the hall's pre-delay so the swell lands on the hit
    wet = np.vstack([sg.fftconvolve(x, HALL[0])[pre:], sg.fftconvolve(x, HALL[1])[pre:]])
    n = int(dur * SR)
    seg = wet[:, :n][:, ::-1].copy()
    seg *= np.linspace(0, 1, n) ** 1.6
    seg[:, -int(0.004 * SR):] *= np.linspace(1, 0, int(0.004 * SR))
    return seg / (np.abs(seg).max() + 1e-9)


def shimmer(notes, dur, att=0.6, rel=0.6, trem=5.5):
    t = tsec(dur)
    y = np.zeros(len(t))
    for i, nm in enumerate(notes):
        for d in (-4, 3):
            y += np.sin(2 * np.pi * hz(nm) * 2 ** (d / 1200) * t + i) * (1 + 0.25 * np.sin(2 * np.pi * trem * t + i))
    y *= env_ar(dur, att, rel)
    return y / (np.abs(y).max() + 1e-9)


def slide_rumble(dur, profile):
    """The monolith's halves sliding apart: low mass + faint bowed-metal friction."""
    t = tsec(dur)
    r = filt(brown(dur), 'low', 260) * profile
    g = filt(noise(dur), 'band', (82, 92)) * 6 + filt(noise(dur), 'band', (126, 136)) * 4
    y = r + 0.35 * g * profile * (1 + 0.3 * np.sin(2 * np.pi * 0.7 * t))
    return fade_tail(y / (np.abs(y).max() + 1e-9))


# ───────────────────────── helpers for arrangement ─────────────────────────

def duck(n, hits, depth=0.55, rel=0.13):
    """Sidechain envelope keyed to kick times."""
    g = np.ones(n)
    t = np.arange(n) / SR
    for h in hits:
        m = t >= h
        g[m] = np.minimum(g[m], 1 - depth * np.exp(-(t[m] - h) / rel))
    return g


def cine(x):  # the film's cubic-bezier(0.65,0,0.15,1), sampled
    xs = np.linspace(0, 1, 2001)
    p = 3 * (1 - xs) ** 2 * xs * np.array([0.65, 0.0])[:, None] + 3 * (1 - xs) * xs ** 2 * np.array([0.15, 1.0])[:, None] + xs ** 3
    return np.interp(np.clip(x, 0, 1), p[0], p[1])


def ostinato(bus, t0, t1, roots, step, gain, pan=0.25, hall=0.2, octave_jump=True, accent_every=4):
    k = 0
    t = t0
    while t < t1 - 1e-6:
        root = next(r for (a, b, r) in roots if a - 1e-6 <= t < b)
        nm = root
        if octave_jump and k % 2 == 1:
            nm = root[:-1] + str(int(root[-1]) + 1)
        acc = 1.0 if k % accent_every == 0 else 0.55
        bus.add(t, string_note(nm, 0.4, acc), gain * (0.8 + 0.2 * acc), pan * (1 if k % 2 else -1), hall=hall)
        t += step
        k += 1


def bars(t0, t1, step):
    return list(np.arange(t0, t1 - 1e-6, step))


# ───────────────────────── the master (30 s) ─────────────────────────


# ───────────────────────── loudness, mastering, delivery ─────────────────────────

def k_weight(x):
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585]
    b2, a2 = [1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621]
    return sg.lfilter(b2, a2, sg.lfilter(b1, a1, x, axis=-1), axis=-1)


def lufs_integrated(x):
    y = k_weight(x)
    blk, hop = int(0.4 * SR), int(0.1 * SR)
    z = np.array([(y[:, i:i + blk] ** 2).mean(axis=1).sum() for i in range(0, y.shape[1] - blk + 1, hop)])
    lk = -0.691 + 10 * np.log10(z + 1e-20)
    z1 = z[lk > -70]
    rel = -0.691 + 10 * np.log10(z1.mean()) - 10
    z2 = z1[(-0.691 + 10 * np.log10(z1 + 1e-20)) > rel]
    return -0.691 + 10 * np.log10(z2.mean())


def short_term(x):
    y = k_weight(x)
    blk, hop = int(3.0 * SR), int(0.5 * SR)
    return [(i / SR, -0.691 + 10 * np.log10((y[:, i:i + blk] ** 2).mean(axis=1).sum() + 1e-20))
            for i in range(0, y.shape[1] - blk + 1, hop)]


def true_peak_db(x):
    up = sg.resample_poly(x, 4, 1, axis=-1)
    return 20 * np.log10(np.abs(up).max() + 1e-12)


def limiter(x, ceiling_db, look_ms=1.5, rel_ms=90):
    """Look-ahead brick-wall limiter on 4× oversampled peaks (true-peak safe)."""
    ceil = 10 ** (ceiling_db / 20)
    up = np.abs(sg.resample_poly(x, 4, 1, axis=-1)).max(axis=0)
    pk = up.reshape(-1, 4).max(axis=1)[: x.shape[1]]
    la = int(look_ms * SR / 1000)
    pk = maximum_filter1d(pk, size=2 * la + 1)
    g = np.minimum(1.0, ceil / (pk + 1e-12))
    # smooth: instant attack (already looked ahead), exponential release
    a = np.exp(-1.0 / (rel_ms * SR / 1000))
    g = sg.lfilter([1 - a], [1, -a], g, zi=[a * g[0]])[0]  # one-pole release on the gain (seeded), then keep the minimum
    g = np.minimum(g, np.minimum(1.0, ceil / (pk + 1e-12)))
    gp = np.concatenate([np.full(la, g[0]), g, np.full(la, g[-1])])
    g = np.convolve(gp, np.ones(la) / la, mode='same')[la:-la]   # short centred ramp: the gain never steps
    return x * np.minimum(1.0, g)


def shelf_peak(kind, f0, gain_db, q=0.707):
    A = 10 ** (gain_db / 40)
    w0 = 2 * np.pi * f0 / SR
    c, s_ = np.cos(w0), np.sin(w0)
    al = s_ / (2 * q)
    if kind == 'peak':
        b = [1 + al * A, -2 * c, 1 - al * A]
        a = [1 + al / A, -2 * c, 1 - al / A]
    else:
        sq = 2 * np.sqrt(A) * al
        if kind == 'lowshelf':
            b = [A * ((A + 1) - (A - 1) * c + sq), 2 * A * ((A - 1) - (A + 1) * c), A * ((A + 1) - (A - 1) * c - sq)]
            a = [(A + 1) + (A - 1) * c + sq, -2 * ((A - 1) + (A + 1) * c), (A + 1) + (A - 1) * c - sq]
        else:
            b = [A * ((A + 1) + (A - 1) * c + sq), -2 * A * ((A - 1) + (A + 1) * c), A * ((A + 1) + (A - 1) * c - sq)]
            a = [(A + 1) - (A - 1) * c + sq, 2 * ((A - 1) - (A + 1) * c), (A + 1) - (A - 1) * c - sq]
    return np.array(b) / a[0], np.array(a) / a[0]


def master_eq(x):
    """A gentle mastering tilt: less mud, more presence, a little air (phones first)."""
    for kind, f0, g, q in (('lowshelf', 120, -3.0, 0.7), ('peak', 2800, 2.5, 0.6), ('highshelf', 10000, 1.5, 0.7)):
        b, a = shelf_peak(kind, f0, g, q)
        x = sg.lfilter(b, a, x, axis=-1)
    return x


def glue(x, thresh_db=-18, ratio=1.8, att=0.03, rel=0.25):
    lvl = (x ** 2).mean(axis=0)
    a_a, a_r = np.exp(-1 / (att * SR)), np.exp(-1 / (rel * SR))
    env = sg.lfilter([1 - a_r], [1, -a_r], lvl)          # programme level (mean square)
    env = np.maximum(env, sg.lfilter([1 - a_a], [1, -a_a], lvl))
    db = 10 * np.log10(env + 1e-12)
    over = np.maximum(0, db - thresh_db)
    gr = -over * (1 - 1 / ratio)
    return x * 10 ** (gr / 20)


def write_wav24(path, x):
    y = np.clip(np.round(x.T * 8388607), -8388608, 8388607).astype('<i4')
    raw = np.frombuffer(y.tobytes(), dtype=np.uint8).reshape(-1, 4)[:, :3].tobytes()
    with wave.open(path, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(3)
        w.setframerate(SR)
        w.writeframes(raw)


def finish(buses, dur, tag, silence=None):
    stems = {}
    n = int(round(dur * SR))
    for name, bus in buses.items():
        st = bus.render()[:, :n]
        gate = getattr(bus, 'gate_at', None)
        if gate is not None:
            i = int(round(gate * SR))
            ramp = int(0.006 * SR)
            st[:, i - ramp:i] *= np.linspace(1, 0, ramp)
            st[:, i:] = 0.0
        fader = getattr(bus, 'fader', None)
        if fader:
            tt = np.arange(st.shape[1]) / SR
            st *= 10 ** (np.interp(tt, [k for k, _ in fader], [v for _, v in fader]) / 20)
        fade = getattr(bus, 'fade', None)
        if fade:
            a, b = int(fade[0] * SR), int(fade[1] * SR)
            st[:, a:b] *= 0.5 * (1 + np.cos(np.pi * np.linspace(0, 1, b - a)))
            st[:, b:] = 0.0
        st = np.vstack([filt(st[0], 'high', 30), filt(st[1], 'high', 30)])
        stems[name] = st
    mix = sum(stems.values())
    mix = glue(master_eq(mix))
    # loudness: find the gain that puts the limited mix at the target
    gain_db = TARGET_LUFS - lufs_integrated(mix)
    for _ in range(4):
        out = limiter(mix * 10 ** (gain_db / 20), CEILING_DBTP - CODEC_HEADROOM_DB)
        err = TARGET_LUFS - lufs_integrated(out)
        if abs(err) < 0.05:
            break
        gain_db += err
    if silence:   # the cut to black is true digital silence, after every filter and the limiter
        a, b = int(round(silence[0] * SR)), int(round(silence[1] * SR))
        ramp = int(0.006 * SR)
        out[:, a - ramp:a] *= np.linspace(1, 0, ramp)
        out[:, a:b] = 0.0
    st_l = short_term(out)
    report = {
        'version': tag, 'duration_s': dur, 'sample_rate': SR, 'bit_depth': 24,
        'integrated_lufs': round(lufs_integrated(out), 2), 'true_peak_dbtp': round(true_peak_db(out), 2),
        'max_short_term_lufs': round(max(v for _, v in st_l), 2),
        'pre_limiter_gain_db': round(gain_db, 2),
        'limiter_max_gain_reduction_db': None,
    }
    pre = np.abs(mix * 10 ** (gain_db / 20)).max(axis=0)
    lim_ratio = np.where(pre > 1e-3, np.abs(out).max(axis=0) / (pre + 1e-12), 1.0)
    if silence:
        lim_ratio[int(silence[0] * SR) - int(0.006 * SR):int(silence[1] * SR)] = 1.0
    i_min = int(np.argmin(lim_ratio))
    report['limiter_max_gain_reduction_db'] = round(float(-20 * np.log10(max(1e-6, lim_ratio[i_min]))), 2)
    report['limiter_max_gain_reduction_at_s'] = round(i_min / SR, 2)
    gr_db = -20 * np.log10(np.maximum(1e-6, lim_ratio))
    report['limiter_time_over_3db_s'] = round(float((gr_db > 3).sum() / SR), 3)
    os.makedirs(os.path.join(AUDIO_OUT, 'stems'), exist_ok=True)
    name = f'{NAME}_{int(round(dur))}s'
    write_wav24(os.path.join(AUDIO_OUT, f'{name}_MIX_48k24.wav'), out)
    g = 10 ** (gain_db / 20)
    for k, st in stems.items():
        wavfile.write(os.path.join(AUDIO_OUT, 'stems', f'{name}_STEM_{k.upper()}_48k_float.wav'), SR, (st * g).T.astype(np.float32))
    with open(os.path.join(AUDIO_OUT, f'{name}_loudness.json'), 'w') as fh:
        json.dump({**report, 'short_term_lufs': [[round(a, 2), round(b, 2)] for a, b in st_l]}, fh, indent=1)
    print(json.dumps(report))
    return out

