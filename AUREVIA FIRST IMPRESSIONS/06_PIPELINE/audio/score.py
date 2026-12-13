"""score.py — the original score, sound design and mix for AUREVIA · FIRST IMPRESSIONS ARE EVERYTHING.

Everything here is synthesized from first principles (band-limited oscillators,
modal synthesis for the felt piano and glass, filtered noise, a synthetic
convolution hall). No samples, no loops, no licensed material: the music is
original to this film, so it is cleared for Instagram and every other use.

Warm cinematic electronic-orchestral, 120 BPM (one beat = 15 frames at 30 fps),
F minor / A-flat major. A felt-piano motif opens the film on frame one, returns
alone in the dark at 24 s, and resolves to A-flat major on the logo at 27 s.
The DSP, voices and mastering chain are carried over from the previous AUREVIA
film (BEYOND DIGITAL) so the brand sounds like one family; the composition is new.

usage: python3 audio/score.py
writes 02_AUDIO/FIRST_IMPRESSIONS_30s_MIX_48k24.wav, 32-bit float stems in
02_AUDIO/stems/, and a loudness report (BS.1770-4 integrated loudness, true peak).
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


SEED = 20261213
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



# ───────────────────────── new voices for this film ─────────────────────────

GLASS = [1.0, 2.32, 4.25, 6.63, 9.38]


def felt_piano(nm, dur, vel=0.8):
    """A felted upright: stretched partials, two-stage decay, soft hammer."""
    f0 = hz(nm)
    t = tsec(dur)
    y = np.zeros_like(t)
    for k in range(1, 14):
        fk = f0 * k * np.sqrt(1 + 0.00035 * k * k)
        if fk > SR * 0.45:
            break
        amp = k ** -1.15 * np.exp(-(k - 1) * 0.22 * (1.25 - vel))
        dec = 3.2 / (1 + 0.32 * k) * (262.0 / f0) ** 0.35
        y += amp * np.sin(2 * np.pi * fk * t + 0.7 * k) * np.exp(-t / dec)
    y *= 0.6 * np.exp(-t / 0.3) + 0.4
    y += filt(noise(dur), 'band', (180, 2200)) * np.exp(-t / 0.005) * 0.05 * vel
    y = filt(y, 'low', 1800 + 2600 * vel)
    y *= np.minimum(1, t / 0.0025)
    return fade_tail(y / (np.abs(y).max() + 1e-9) * vel)


def glass(nm, dur=2.4, decay=1.1):
    return metal(hz(nm), dur, decay, ratios=GLASS, bright=0.42, strike=0.04)


def clap(dur=0.45):
    t = tsec(dur)
    n = filt(noise(dur), 'band', (850, 4200))
    y = np.zeros_like(t)
    for d, tau in ((0.0, 0.006), (0.010, 0.006), (0.021, 0.11)):
        i = int(d * SR)
        e = np.zeros_like(t)
        e[i:] = np.exp(-(t[i:] - d) / tau)
        y += n * e
    return fade_tail(y / (np.abs(y).max() + 1e-9))


def cello(nm, dur, att=0.08, rel=0.25, bright=900.0):
    t = tsec(dur)
    f0 = hz(nm)
    vib = 1 + 0.003 * np.sin(2 * np.pi * 5.0 * t) * np.minimum(1, t / 0.4)
    x = (saw(f0 * vib, dur) + saw(f0 * 1.003 * vib, dur)) / 2
    y = tvf(x, bright + 600 * np.exp(-t / 0.15), q=0.8)
    return fade_tail(filt(y, 'high', 50) * env_ar(dur, att, rel) * MID_LIFT)


def piano_line(bus, t0, notes, step, gain, vel=0.75, pan=0.15, hall=0.4, room=0.25, length=2.2):
    """notes: list of names or None (rest), one per step."""
    for k, nm in enumerate(notes):
        if nm:
            bus.add(t0 + k * step, felt_piano(nm, length, vel * (1.0 if k % 2 == 0 else 0.86)), gain,
                    pan * np.sin(1.3 * k), hall=hall, room=room)


# chords: (pad voicing, bass root, arpeggio cell)
CH = {
    'Fm9':    (['F2', 'C3', 'Ab3', 'Eb4', 'G4'], 'F1', ['F4', 'Ab4', 'C5', 'Eb5', 'G5', 'Eb5', 'C5', 'Ab4']),
    'Dbmaj9': (['Db2', 'Ab2', 'F3', 'C4', 'Eb4'], 'Db2', ['Db4', 'F4', 'Ab4', 'C5', 'Eb5', 'C5', 'Ab4', 'F4']),
    'Ab':     (['Ab1', 'Eb2', 'C3', 'Eb3', 'Bb3'], 'Ab1', ['Ab4', 'C5', 'Eb5', 'Bb4', 'C5', 'Eb5', 'Ab5', 'Eb5']),
    'Ebsus':  (['Eb2', 'Bb2', 'Ab3', 'Bb3', 'F4'], 'Eb2', ['Eb4', 'Ab4', 'Bb4', 'F5', 'Eb5', 'Bb4', 'Ab4', 'F4']),
    'Bbm9':   (['Bb1', 'F2', 'Db3', 'Ab3', 'C4'], 'Bb1', ['Bb3', 'Db4', 'F4', 'Ab4', 'C5', 'Ab4', 'F4', 'Db4']),
    'AbM':    (['Ab1', 'Eb2', 'C3', 'G3', 'Bb3', 'Eb4'], 'Ab1', None),
}


def lower(nm, octs=1):
    return nm[:-1] + str(int(nm[-1]) - octs)


def upper(nm, octs=1):
    return nm[:-1] + str(int(nm[-1]) + octs)


# ───────────────────────── the master (30 s) ─────────────────────────

def arrange_master():
    D = TL['duration']
    LG = TL['logo']
    M, Dr, S, B = (Bus(n, D) for n in ('music', 'drums', 'sfx', 'brand'))
    arp, bassb = Bus('arp', D), Bus('bass', D)

    # S01 · 0–4 · THE CITY AT GOLDEN HOUR: the hook is on frame one, a warm downbeat and the motif
    S.add(0.0, impact(0.55, dur=4.0, metal_f=hz('F2')), 0.42, 0.0, hall=0.45)
    Dr.add(0.0, taiko(58, 2.4, 0.8, snap=0.35), 0.40, 0.0, hall=0.4)
    M.add(0.0, sub(hz('F1'), 2.05, att=0.01, rel=0.3, sat=1.4), 0.50)
    M.add(2.0, sub(hz('Db2') / 2, 2.0, att=0.05, rel=0.1, sat=1.3), 0.46)
    M.add(0.0, pad(CH['Fm9'][0], 2.1, att=0.04, rel=0.25, cutoff=700, cut_end=1500), 0.34, hall=0.5)
    M.add(2.0, pad(CH['Dbmaj9'][0], 2.0, att=0.15, rel=0.05, cutoff=1300, cut_end=2400, air=0.04), 0.36, hall=0.5)
    M.add(0.0, cello('F2', 2.05, att=0.05, rel=0.3), 0.20, -0.25, hall=0.45)
    M.add(2.0, cello('Db2', 2.0, att=0.15, rel=0.05), 0.20, -0.25, hall=0.45)
    #   the motif — it returns in the dark at 24 and resolves on the logo
    MOTIF = ['C5', 'Eb5', 'Ab5', 'G5', 'F5', None, 'Eb5', 'C5']
    piano_line(M, 0.0, MOTIF, 0.25, 0.30, vel=0.8, length=2.0)
    piano_line(M, 2.0, ['Ab4', 'C5', 'F5', 'Eb5', 'Db5', None, 'C5', 'Ab4'], 0.25, 0.28, vel=0.78, length=2.0)
    piano_line(M, 0.0, ['F3', 'Db3'], 2.0, 0.22, vel=0.7, length=2.2)
    S.add(0.55, shimmer(['C6', 'G6'], 2.4, att=0.25, rel=1.2), 0.03, 0.0, hall=0.6)     # T1 in
    air = filt(noise(3.6), 'high', 6000) * np.linspace(0.3, 1, int(3.6 * SR)) ** 2
    S.add(0.2, fade_tail(air), 0.010, 0.0, hall=0.4)
    for t_ in bars(1.0, 4.0, 1.0):
        Dr.add(t_, kick(0.5), 0.18, 0.0, room=0.2)
    S.add(3.05, reverse_swell(0.95, bright=True), 0.34)
    S.add(3.3, riser(0.7, 900, 12000, curve=2.6), 0.06)

    # 4.0 · the light-flash cut into the restaurant: a crystal ting and the room opens
    S.add(4.0, impact(0.45, dur=3.0, metal_f=hz('Db2')), 0.36, 0.0, hall=0.5)
    S.add(4.0, glass('Ab6', 3.0, 1.4), 0.10, 0.25, hall=0.6)
    S.add(4.03, glass('Eb7', 2.4, 1.0), 0.05, -0.3, hall=0.6)
    Dr.add(4.0, cymbal(2.5), 0.05, hall=0.5)

    # S02 · 4–9 · THE ROOM: an unhurried pulse, piano eighths, strings breathing
    prog2 = [(4.0, 6.0, 'Dbmaj9'), (6.0, 8.0, 'Bbm9'), (8.0, 9.0, 'Ebsus')]
    for a, b, c in prog2:
        voic, root, cell = CH[c]
        M.add(a, pad(voic, b - a + 0.1, att=0.35, rel=0.15, cutoff=1100, cut_end=1700), 0.30, hall=0.5)
        M.add(a, sub(hz(root) if root.endswith('1') else hz(lower(root)), b - a, att=0.05, rel=0.1, sat=1.2), 0.34)
        M.add(a, cello(lower(root, 0) if root.endswith('1') else root, b - a, att=0.2, rel=0.12), 0.16, -0.3, hall=0.45)
        piano_line(M, a, [cell[k % 8] for k in range(int(round((b - a) / 0.25)))], 0.25, 0.17, vel=0.6, pan=0.3, length=1.4)
    S.add(5.1, shimmer(['Ab5', 'Eb6'], 2.6, att=0.3, rel=1.4), 0.025, 0.0, hall=0.6)   # T2 in
    for t_ in bars(5.0, 9.0, 1.0):
        Dr.add(t_, kick(0.5), 0.30, 0.0, room=0.2)
    for k, t_ in enumerate(bars(5.0, 9.0, 0.125)):
        Dr.add(t_, hat(False), 0.035 * [0.9, 0.35, 0.6, 0.35][k % 4], 0.35, room=0.3)
    for t_ in (6.5, 7.5, 8.5):
        Dr.add(t_, clap(), 0.05, -0.15, hall=0.35)
    S.add(7.6, riser(1.4, 320, 11000, tone=('Eb3', 'Eb5')), 0.17, hall=0.3)
    S.add(8.1, reverse_swell(0.9), 0.38)
    for k, t_ in enumerate(bars(8.5, 9.0, 1 / 16)):
        Dr.add(t_, snare(0.22), 0.03 + 0.12 * (k / 8) ** 2, 0.1, room=0.3)

    # S03 · 9–17 · THE WORK: the groove, every cut on a beat
    S.add(9.0, impact(0.75, dur=3.0, metal_f=hz('F2')), 0.55, 0.0, hall=0.35)
    Dr.add(9.0, cymbal(2.5), 0.08, hall=0.4)
    kicks = bars(9.0, 17.0, 0.5)
    for t_ in kicks:
        Dr.add(t_, kick(), 0.44, 0.0, room=0.15)
    for t_ in bars(9.5, 17.0, 1.0):
        Dr.add(t_, clap(), 0.16, 0.0, hall=0.25, room=0.3)
    for k, t_ in enumerate(bars(9.0, 17.0, 0.125)):
        Dr.add(t_, hat(False), 0.06 * [0.5, 0.2, 0.85, 0.2][k % 4], 0.3, room=0.25)
    for t_ in bars(13.25, 17.0, 0.5):
        Dr.add(t_, hat(True), 0.025, -0.3, room=0.3)
    prog3 = [(9.0, 11.0, 'Fm9'), (11.0, 13.0, 'Dbmaj9'), (13.0, 15.0, 'Ab'), (15.0, 17.0, 'Ebsus')]
    for a, b, c in prog3:
        voic, root, cell = CH[c]
        M.add(a, pad(voic, b - a + 0.12, att=0.12, rel=0.15, cutoff=1300, cut_end=1800), 0.28, hall=0.4)
        for k, t_ in enumerate(bars(a, b, 0.125)):
            bright = 0.45 + 0.5 * (t_ - 9.0) / 8.0
            arp.add(t_, pluck(cell[k % 8], 0.28, bright), 0.06, 0.35 * np.sin(k * 1.7), hall=0.25, room=0.2)
        for k, t_ in enumerate(bars(a, b, 0.25)):
            r1 = root if root.endswith('1') else lower(root)
            bassb.add(t_, bass_note(r1 if k % 2 == 0 else upper(r1), 0.3), 0.30)
        M.add(a, sub(hz(root if root.endswith('1') else lower(root)), b - a, att=0.02, rel=0.1), 0.26)
    #   the piano answers the arp once per chord: the motif, higher
    piano_line(M, 9.0, MOTIF, 0.25, 0.16, vel=0.85, pan=0.25, length=1.6)
    piano_line(M, 13.0, ['Eb5', 'Ab5', 'C6', 'Bb5', 'Ab5', None, 'Eb5', 'C5'], 0.25, 0.15, vel=0.85, pan=0.25, length=1.6)
    S.add(9.45, shimmer(['F5', 'C6'], 2.6, att=0.25, rel=1.4), 0.022, 0.0, hall=0.6)   # T3 in
    for t_ in (11.0, 12.5, 14.0, 15.5):
        S.add(t_ - 0.14, whoosh(0.32, 900, 7000, -0.45, 0.45), 0.085)
        S.add(t_, tick(), 0.09, 0.0, room=0.4)
        S.add(t_, glass('C7', 1.2, 0.5), 0.022, 0.3, hall=0.6)
    for k, t_ in enumerate(bars(16.0, 17.0, 1 / 16)):
        Dr.add(t_, snare(0.22), 0.04 + 0.2 * (k / 16) ** 2, 0.1, room=0.3)
    S.add(15.6, riser(1.4, 400, 12000, tone=('Eb3', 'Eb5')), 0.22, hall=0.3)
    S.add(16.15, reverse_swell(0.85, bright=True), 0.42)

    # S04 · 17–24 · THE IMPACT: brass and strings arrive; hits on the device cuts
    S.add(17.0, impact(1.15, metal_f=hz('F1') * 2), 0.95, 0.0, hall=0.4)
    for dt_, p_ in ((0.0, 60), (0.012, 72), (0.02, 54)):
        Dr.add(17.0 + dt_, taiko(p_, 2.0, 0.6), 0.42, (dt_ - 0.01) * 40, hall=0.35)
    Dr.add(17.0, cymbal(3.0), 0.14, hall=0.4)
    prog4 = [(17.0, 19.0, 'Fm9'), (19.0, 20.5, 'Dbmaj9'), (20.5, 22.0, 'Ab'), (22.0, 23.5, 'Ebsus')]
    for i, (a, b, c) in enumerate(prog4):
        voic, root, cell = CH[c]
        r1 = root if root.endswith('1') else lower(root)
        M.add(a, brass([r1 if False else upper(r1)] + voic[1:4], b - a + 0.1, att=0.1, rel=0.25, swell=1.0 + 0.4 * i), 0.36 + 0.03 * i, hall=0.45)
        M.add(a, pad(voic + [upper(voic[2])], b - a + 0.1, att=0.08, rel=0.15, cutoff=1600, cut_end=2800), 0.28, hall=0.45)
        M.add(a, sub(hz(r1), b - a, att=0.01, rel=0.1, sat=1.4), 0.40)
        M.add(a, cello(upper(r1), b - a, att=0.05, rel=0.1, bright=1200), 0.17, -0.3, hall=0.4)
        if i:
            S.add(a, impact(0.6, dur=2.5, metal_f=hz(r1) * 2), 0.38, 0.0, hall=0.4)
            Dr.add(a, cymbal(1.8), 0.07, hall=0.4)
            S.add(a - 0.25, whoosh(0.4, 300, 4500, 0.5, -0.5), 0.16)
        for k, t_ in enumerate(bars(a, b, 0.125)):
            arp.add(t_, pluck(cell[k % 8], 0.28, 0.95), 0.055, 0.4 * np.sin(k * 1.7), hall=0.3, room=0.2)
        for k, t_ in enumerate(bars(a, b, 0.25)):
            bassb.add(t_, bass_note(r1 if k % 2 == 0 else upper(r1), 0.3), 0.30)
    k4 = bars(17.0, 23.0, 0.5)
    for t_ in k4:
        Dr.add(t_, kick(), 0.46, 0.0, room=0.15)
    for t_ in bars(17.5, 23.0, 1.0):
        Dr.add(t_, clap(), 0.18, 0.0, hall=0.3, room=0.3)
    for k, t_ in enumerate(bars(17.0, 23.0, 0.125)):
        Dr.add(t_, hat(False), 0.06 * [0.55, 0.22, 0.9, 0.22][k % 4], 0.3, room=0.25)
    for off, v in ((0.0, 1.0), (0.75, 0.6), (1.0, 0.9), (1.5, 0.7), (1.75, 0.5)):
        Dr.add(19.0 + off, taiko(78 if v > 0.8 else 96, 1.4, 0.4), 0.30 * v, 0.2 * np.sign(off - 0.9), hall=0.3)
    M.add(20.5, choir(['C4', 'Eb4', 'Ab4'], 1.6, att=0.2, rel=0.3), 0.06, -0.2, hall=0.6)
    M.add(22.0, choir(['Bb3', 'Eb4', 'F4'], 1.6, att=0.2, rel=0.6), 0.065, 0.2, hall=0.6)
    S.add(17.45, shimmer(['Ab5', 'Eb6'], 3.0, att=0.25, rel=1.4), 0.02, 0.0, hall=0.6)   # T4 in
    #   the lights go out (23.0–23.93): the band drops away, only the strings and a long tail remain
    M.add(22.6, felt_piano('Eb5', 3.0, 0.7), 0.20, 0.2, hall=0.6)
    M.add(23.0, felt_piano('Bb4', 3.0, 0.6), 0.16, -0.2, hall=0.6)

    # S05 · 24–27 · IN THE DARK: a heartbeat, the motif alone, the breath before the name
    S.add(24.0, impact(0.7, dur=3.0, metal_f=hz('F1') * 2), 0.42, 0.0, hall=0.5)
    M.add(24.0, sub(hz('F1'), 2.75, att=0.02, rel=0.4, sat=1.5), 0.46)
    M.add(24.0, pad(['F2', 'C3', 'Ab3', 'C4', 'G4'], 2.78, att=0.4, rel=0.15, cutoff=500, cut_end=1500), 0.30, hall=0.6)
    M.add(24.0, cello('F2', 2.78, att=0.3, rel=0.15), 0.18, -0.25, hall=0.5)
    for t_ in (24.0, 24.35, 25.0, 25.35, 26.0, 26.35):
        Dr.add(t_, kick(0.5), 0.30 if (t_ % 1) < 0.1 else 0.18, 0.0, room=0.2)
    piano_line(M, 24.0, MOTIF[:5] + [None, None, None] + ['Ab4', 'C5', 'Eb5', None], 0.25, 0.26, vel=0.7, hall=0.6, length=2.2)
    S.add(24.35, shimmer(['C6', 'Ab6'], 2.3, att=0.3, rel=0.8), 0.03, 0.0, hall=0.6)   # T5 in
    S.add(25.4, riser(1.38, 220, 13000, tone=('Eb2', 'Eb5'), curve=2.4), 0.30, hall=0.25)
    S.add(25.98, reverse_swell(0.8, bright=True), 0.50)
    for k, t_ in enumerate(bars(26.0, 26.78, 1 / 16)):
        Dr.add(t_, snare(0.2), 0.04 + 0.2 * (k / 12) ** 2, 0.0, room=0.3)

    # 26.78–27.0 · a held breath of true silence; 27.0 · the name
    for bus in (M, Dr, S):
        bus.gate_at = 26.78
    M.dry += arp.render() * duck(arp.n, kicks + k4) + bassb.render() * duck(bassb.n, kicks + k4, 0.7, 0.1)
    M.fader = [(0, -3.5), (3.9, -3.5), (4.0, -4.5), (8.9, -3.5), (9.0, -5.0), (16.9, -3.5), (17.0, -2.0), (22.9, -1.5),
               (23.5, -4.0), (24.0, -5.0), (26.7, -2.0), (27, -2.0)]
    Dr.fader = [(0, -3.0), (9.0, -4.0), (16.9, -3.0), (17.0, -1.5), (22.8, -1.5), (23.3, -12), (23.99, -30), (24.0, -4), (27, -2)]
    S.fader = [(0, -1.5), (9.0, -2.5), (17.0, -0.5), (24, -1.0), (27, 0)]
    brand_sound(B, LG, end=D)
    return {'music': M, 'drums': Dr, 'sfx': S, 'brand': B}


def brand_sound(B, L, end):
    """27.0: the warm line of light on a low A-flat; it becomes the mark; the name; the reflection."""
    t0 = L['line_in']
    dur = end - t0
    B.add(t0, sub(hz('Ab1') / 2 * 2, dur, att=0.012, decay=1.5, rel=0.5, sat=1.8, drop=0.3, drop_t=0.08), 1.0)
    B.add(t0, sub(hz('Ab1'), dur, att=0.02, decay=1.2, rel=0.5, sat=1.4), 0.5)
    B.add(t0, impact(1.0, dur=3.0, metal_f=hz('Ab1')), 0.55, 0.0, hall=0.55)
    B.add(t0, taiko(50, 3.0, 0.9, snap=0.25), 0.45, 0.0, hall=0.5)
    B.add(t0 + 0.03, brass(['Ab1', 'Eb2', 'Ab2', 'C3', 'Eb3'], dur - 0.03, att=0.25, rel=1.6, peak=1500, base=520), 0.26, hall=0.65)
    B.add(t0 + 0.05, pad(CH['AbM'][0], dur - 0.05, att=0.5, rel=1.6, cutoff=500, cut_end=2000), 0.5, hall=0.6)
    B.add(t0 + 0.08, pad(['Ab4', 'Eb5', 'C6'], dur - 0.08, att=1.0, rel=1.6, cutoff=2500, cut_end=4200, voices=3, detune=5), 0.07, hall=0.7)
    # the line of light: a warm tone that opens wide, then gathers into the mark (a glide up a fifth)
    gl = L['mark_in'] - t0 + 0.6
    tt = tsec(gl)
    f = hz('Eb5') * (1.5 ** np.clip((tt - 0.45) / 0.55, 0, 1))
    line = (sine(f, gl) + 0.3 * sine(f * 2.003, gl)) * env_ar(gl, 0.04, 0.5)
    B.add(t0, line, 0.026, -0.2, hall=0.7)
    B.add(L['mark_in'], glass('Bb6', 2.6, 1.2), 0.07, 0.1, hall=0.7)
    B.add(L['mark_in'] - 0.2, whoosh(0.5, 180, 1400, -0.2, 0.2), 0.08, hall=0.4)
    B.add(L['word_in'], felt_piano('C5', 2.0, 0.65), 0.20, -0.15, hall=0.7)
    B.add(L['word_in'] + 0.25, felt_piano('Eb5', 1.8, 0.6), 0.17, 0.15, hall=0.7)
    B.add(L['sub_in'] + 0.25, felt_piano('Ab5', 1.6, 0.55), 0.15, 0.0, hall=0.7)
    B.add(L['sub_in'], tick(), 0.04, 0.2, room=0.4)
    s0, s1 = L['sheen']
    B.add(s0, whoosh(s1 - s0, 2600, 9500, -0.75, 0.75), 0.07, hall=0.5)
    B.add(0.5 * (s0 + s1), glass('Eb7', 1.4, 0.6), 0.025, 0.15, hall=0.7)
    B.fader = [(0, 0), (t0 + 1.5, 0), (end - 1.2, -4), (end, -5)]
    B.fade = (end - 0.7, end - 0.02)



# ───────────────────────── mix and master ─────────────────────────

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
    name = f'FIRST_IMPRESSIONS_{int(round(dur))}s'
    write_wav24(os.path.join(AUDIO_OUT, f'{name}_MIX_48k24.wav'), out)
    g = 10 ** (gain_db / 20)
    for k, st in stems.items():
        wavfile.write(os.path.join(AUDIO_OUT, 'stems', f'{name}_STEM_{k.upper()}_48k_float.wav'), SR, (st * g).T.astype(np.float32))
    with open(os.path.join(AUDIO_OUT, f'{name}_loudness.json'), 'w') as fh:
        json.dump({**report, 'short_term_lufs': [[round(a, 2), round(b, 2)] for a, b in st_l]}, fh, indent=1)
    print(json.dumps(report))
    return out

if __name__ == '__main__':
    R = np.random.default_rng(SEED)
    finish(arrange_master(), TL['duration'], 'master_30s', silence=(26.78, 27.0))
