"""score.py — the original score, sound design and mix for AUREVIA · BEYOND THE ORDINARY.

Everything is synthesized here (synth.py): no samples, no loops, nothing licensed.

Where film 01 was orchestral-electronic (strings, brass, choir in D), film 02 is
cinematic electronic in A minor, built like a luxury-automotive spot: restraint first.

  S01  the crowd      a sub swell out of silence; a texture of thousands of identical
                      micro-clicks thickening (the crowd); a silver sweep of air with the light
  S02  the difference the crowd stops dead on the 4.0 hit; one clear metallic tone answers the
                      light on the steel; the rise is a slow mechanical lift; a pulse begins
  S03  the work       a precise 120 BPM pulse: sub kick, muted plucked motif, bass, 16th ticks;
                      Am9 → Fmaj9 → Cmaj7 → G6, one chord per site; a soft shutter accent on every cut
  S04  the experience the groove tightens on AUREVIA's own site (an air whip with the fast scroll),
                      then stops: true silence under ORDINARY IS EASY. (17.5–18.5);
                      EXCELLENCE IS NEVER ORDINARY. lands on a deep impact and a wide F(add9)/A chord
  S05  the reveal     a low drone; the silver line crossing the mark; on 23.0 the AUREVIA brand
                      sound, kept subtle (a soft sub bloom, struck steel, a pure tone for the line of
                      light); the lockup resolves on A major add9 and fades with the picture

Version 2 (the final revision) writes BEYOND_THE_ORDINARY_V2_30s_*; version 1's files are kept.

usage: python3 score.py   → 02_AUDIO/BEYOND_THE_ORDINARY_V2_30s_MIX_48k24.wav, stems, loudness report
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import synth as S  # noqa: E402
from synth import (BELL, Bus, env_ar, env_exp, fade_tail, filt, hz, impact, kick, metal, noise, pad,  # noqa: E402
                   pan2, pluck, reverse_swell, riser, shimmer, sine, sub, taiko, tick, tsec, tvf, whoosh)

TL = S.TL
DUR = TL['duration']
Q = TL['sound_cues']
L = TL['logo']
BEAT = 60.0 / TL['tempo_bpm']
S.NAME = 'BEYOND_THE_ORDINARY_V2'
SEED = 20261213


def crowd(dur, density0, density1, seed=7):
    """Thousands of identical micro-clicks, scattered in time and space: the crowd."""
    g = np.random.default_rng(seed)
    n = int(dur * S.SR)
    out = np.zeros((2, n))
    click = filt(noise(0.006, seed=99), 'band', (2200, 7000)) * np.exp(-tsec(0.006) / 0.0012)
    click /= np.abs(click).max()
    t = 0.0
    while t < dur:
        u = t / dur
        rate = density0 + (density1 - density0) * u ** 1.6
        t += g.exponential(1.0 / rate)
        i = int(t * S.SR)
        if i + len(click) >= n:
            break
        p = g.uniform(-0.9, 0.9)
        a = (p + 1) * np.pi / 4
        amp = 0.5 + 0.5 * g.random()
        out[0, i:i + len(click)] += click * np.cos(a) * amp
        out[1, i:i + len(click)] += click * np.sin(a) * amp
    return out


def air_sweep(dur, f_lo=600.0, f_hi=7000.0, pan_from=-0.8, pan_to=0.8):
    """A line of light passing: a narrow band of air that brightens and travels across."""
    t = tsec(dur)
    u = t / dur
    bell = np.sin(np.pi * u) ** 1.5
    fc = f_lo * (f_hi / f_lo) ** u
    y = tvf(noise(dur), fc, 'band', q=3.0) * bell
    y /= np.abs(y).max() + 1e-9
    p = pan_from + (pan_to - pan_from) * u
    a = (p + 1) * np.pi / 4
    return np.vstack([y * np.cos(a), y * np.sin(a)]) * np.sqrt(2)


def lift(dur):
    """The steel column rising: a slow, heavy mechanical lift (low glide + filtered mass)."""
    t = tsec(dur)
    u = t / dur
    e = S.cine(u)
    f = 38 + 22 * e
    body = sine(f, dur) * 0.6 + 0.25 * np.tanh(2 * sine(f * 2, dur))
    mass = filt(S.brown(dur), 'low', 180) * 0.8
    friction = tvf(noise(dur), 900 + 1600 * e, 'band', q=6.0) * 0.12
    y = (body + mass + friction) * np.sin(np.pi * np.clip(u * 1.1, 0, 1)) ** 0.7
    return fade_tail(y / (np.abs(y).max() + 1e-9))


def line_tone(dur, f0=hz('E6')):
    """The line of light as sound: a pure tone with a slow shimmer, no attack transient."""
    t = tsec(dur)
    y = sine(f0 * (1 + 0.0015 * np.sin(2 * np.pi * 5.1 * t)), dur) + 0.35 * sine(f0 * 2.0, dur, 0.7) * np.exp(-t / 0.8)
    return y * env_ar(dur, 0.03, min(1.2, dur * 0.6)) * 0.5


def arrange():
    R = S.R
    B = {k: Bus(k, DUR) for k in ('music', 'drums', 'sfx', 'brand')}
    M, D, X, BR = B['music'], B['drums'], B['sfx'], B['brand']

    # ── S01 · the crowd (0–4) ──
    X.add(0.15, sub(hz('A0'), 4.0, att=2.6, rel=0.25, sat=1.4), 0.9)
    M.add(0.25, pad(['A1', 'E2', 'A2'], 3.85, att=2.8, rel=0.2, cutoff=180, cut_end=520, voices=5, detune=6), 0.55, hall=0.4)
    X.add(0.0, crowd(3.99, 6, 420, seed=7), 0.075, hall=0.15)
    X.add(Q['sweep'], air_sweep(3.2, 500, 6500, -0.7, 0.8), 0.11, hall=0.5)
    X.add(Q['sweep'] + 0.05, metal(hz('E6'), 3.0, 1.6, ratios=BELL, bright=0.35, strike=0.0) * env_ar(3.0, 0.6, 1.2), 0.03, 0.3, hall=0.7)
    X.add(2.9, riser(1.1, 300, 7000, curve=2.6), 0.07, hall=0.3)
    X.add(3.15, reverse_swell(0.85), 0.12)

    # ── S02 · the difference (4–8) ──
    h = Q['s02_hit']
    X.add(h, impact(0.9, 4.0, metal_f=hz('A1')), 0.62, hall=0.35)
    X.add(h, lift(3.2), 0.35, hall=0.2)
    X.add(Q['glint'], metal(hz('E6'), 3.2, 1.4, ratios=BELL, bright=0.5, strike=0.08), 0.085, 0.2, hall=0.7)
    X.add(Q['glint'] + 0.02, line_tone(2.4, hz('E5')), 0.05, 0.1, hall=0.6)
    M.add(h, pad(['A1', 'E2', 'B2', 'C3', 'E3'], 4.0, att=0.9, rel=0.4, cutoff=420, cut_end=1500, voices=5, detune=8), 0.5, hall=0.5)
    for k, t in enumerate(np.arange(h, 8.0 - 1e-6, 2 * BEAT)):          # half-time heartbeat
        D.add(t, kick(0.7), 0.36 if k else 0.0)
    for t in np.arange(5.0, 8.0 - 1e-6, BEAT / 4):                       # precision: 16th ticks, fading in
        D.add(t, tick(), 0.018 * min(1, (t - 5.0) / 1.5) * (1.4 if abs((t / BEAT) % 1) < 1e-6 else 1.0), 0.35 * np.sin(t * 7), room=0.3)
    X.add(Q['macro_cut'] - 0.25, whoosh(0.6, 400, 3200, 0.5, -0.5), 0.08, hall=0.3)
    X.add(Q['macro_cut'], sub(hz('A1'), 0.8, att=0.005, decay=0.35, rel=0.2, sat=1.8, drop=0.5, drop_t=0.05), 0.6)
    X.add(6.4, riser(1.6, 400, 9000, tone=('A3', 'A4'), curve=2.4), 0.06, hall=0.4)
    X.add(Q['light_wipe'] - 0.25, air_sweep(0.6, 2500, 11000, -0.6, 0.6), 0.09, hall=0.3)
    X.add(7.35, reverse_swell(0.65, bright=True), 0.1)

    # ── S03 · the experience (8–16): the pulse ──
    t0 = Q['s03_downbeat']
    X.add(t0, impact(0.55, 2.5, metal_f=hz('A2')), 0.32, hall=0.3)
    cuts = [t0] + list(Q['web_cuts']) + [Q['s04_hit']]                       # one chord per site
    voicings = [(['A2', 'E3', 'G3', 'B3', 'C4'], 'A1'), (['F2', 'C3', 'E3', 'G3', 'A3'], 'F1'),
                (['C3', 'G3', 'B3', 'D4', 'E4'], 'C2'), (['G2', 'D3', 'E3', 'B3', 'D4'], 'G1')]
    chords = [(cuts[i], cuts[i + 1], v[0], v[1]) for i, v in enumerate(voicings)]
    motif = [0, 2, 4, 3, 1, 4, 2, 3]                                       # indexes into each chord (upper voices)
    for a, b, notes, root in chords:
        M.add(a, pad(notes, b - a + 0.15, att=0.08, rel=0.25, cutoff=900, cut_end=1700, voices=4, detune=7), 0.36, hall=0.35)
        for k, t in enumerate(np.arange(a, b - 1e-6, BEAT / 2)):
            nm = notes[1:][motif[k % len(motif)] % 4]
            nm = nm[:-1] + str(int(nm[-1]) + 1)
            M.add(t, pluck(nm, 0.3, bright=0.55 + 0.25 * (k % 4 == 0)), 0.11, 0.45 * (1 if k % 2 else -1), hall=0.3)
            D.add(t, S.bass_note(root, 0.24), 0.16 * (1.0 if k % 2 == 0 else 0.7))
    s4 = Q['s04_hit']
    for t in np.arange(t0, s4 - 1e-6, BEAT):
        D.add(t, kick(0.5), 0.3)
    for t in np.arange(t0, s4 - 1e-6, BEAT / 4):
        on8 = abs(((t - t0) / (BEAT / 2)) % 1) < 1e-6
        D.add(t, tick(), 0.03 if on8 else 0.016, 0.3 * np.sin(t * 5), room=0.25)
    for t in np.arange(t0 + BEAT / 2, s4 - 1e-6, BEAT):
        D.add(t, S.hat(False), 0.05, -0.2, room=0.3)
    for c in Q['web_cuts']:                                                # a soft shutter on every picture cut
        X.add(c - 0.12, whoosh(0.3, 900, 5200, -0.4, 0.4), 0.05, hall=0.2)
        X.add(c, tick(), 0.05, 0.0, hall=0.3)
    X.add(s4 - 1.2, riser(1.2, 300, 8000, tone=('E3', 'E4'), curve=2.5), 0.06, hall=0.4)

    # ── S04 · the experience (15–21) ──
    h4 = Q['s04_hit']
    X.add(h4, impact(0.8, 2.5, metal_f=hz('F2')), 0.45, hall=0.35)
    pause = Q['pause']
    M.add(h4, pad(['F2', 'C3', 'G3', 'A3', 'E4'], pause - h4, att=0.05, rel=0.03, cutoff=1100, cut_end=2600, voices=5, detune=9), 0.42, hall=0.0)
    for k, t in enumerate(np.arange(h4, pause - 1e-6, BEAT / 2)):
        nm = ['F4', 'G4', 'A4', 'C5', 'E5', 'C5', 'A4', 'G4'][k % 8]
        M.add(t, pluck(nm, 0.28, 0.85), 0.09, 0.45 * (1 if k % 2 else -1))
        D.add(t, S.bass_note('F1', 0.22), 0.22)
    for t in np.arange(h4, pause - 1e-6, BEAT):
        D.add(t, kick(0.45), 0.34)
    for t in np.arange(h4, pause - 1e-6, BEAT / 4):
        D.add(t, tick(), 0.028, 0.3 * np.sin(t * 5))
    X.add(Q['scroll_whip'] - 0.14, whoosh(0.3, 900, 7500, -0.2, 0.3), 0.07, hall=0.2)     # the fast scroll
    X.add(pause - 0.9, riser(0.9, 500, 10000, curve=3.0), 0.07)
    for bus in (M, D, X):                                                  # the pause: true silence (enforced after mastering too)
        bus.gate_at = pause
    ex = Q['excellence']
    BR.add(ex, impact(1.3, 4.5, metal_f=hz('A1')), 0.55, hall=0.45)
    BR.add(ex, taiko(46, 2.5, 0.8, snap=0.3), 0.45, hall=0.5)
    BR.add(ex, sub(hz('A1'), 2.9, att=0.006, decay=1.4, rel=0.5, sat=1.8, drop=0.4, drop_t=0.06), 0.8)
    BR.add(ex + 0.02, pad(['F2', 'C3', 'G3', 'A3', 'C4', 'E4'], 3.0, att=0.35, rel=0.9, cutoff=700, cut_end=2400, voices=6, detune=10, air=0.15), 0.6, hall=0.6)
    BR.add(ex + 0.05, shimmer(['A5', 'E6', 'G6'], 2.9, att=0.9, rel=1.0, trem=4.5), 0.03, hall=0.7)
    BR.add(ex, metal(hz('A5'), 3.5, 1.8, ratios=BELL, bright=0.45, strike=0.12), 0.07, -0.15, hall=0.6)
    BR.add(Q['to_black'] - 0.2, whoosh(0.7, 2500, 400, 0.3, -0.3), 0.06, hall=0.4)

    # ── S05 · the reveal (22–30) ──
    m0 = Q['mark_start']
    BR.add(m0 - 0.4, sub(hz('A0'), DUR - m0 + 0.4, att=1.0, rel=0.8, sat=1.3), 0.5)
    BR.add(m0, pad(['A1', 'E2', 'A2'], 2.2, att=1.0, rel=0.3, cutoff=200, cut_end=380, voices=4, detune=6), 0.35, hall=0.5)
    BR.add(Q['mark_light'], air_sweep(2.1, 900, 8000, -0.85, 0.85), 0.085, hall=0.6)
    BR.add(Q['mark_light'] + 0.9, metal(hz('E6'), 2.6, 1.2, ratios=BELL, bright=0.4, strike=0.0) * env_ar(2.6, 0.4, 1.4), 0.025, 0.4, hall=0.7)
    BR.add(Q['mark_ignition'] - 0.7, reverse_swell(0.7), 0.13)
    ig = Q['mark_ignition']
    # the AUREVIA brand sound: boom, struck steel, the line of light
    BR.add(ig, sub(hz('A1'), 4.0, att=0.02, decay=1.5, rel=0.5, sat=1.5, drop=0.3, drop_t=0.08), 0.78)     # subtle: a bloom, not a blow
    BR.add(ig, taiko(55, 3.0, 0.9, snap=0.15), 0.28, hall=0.55)
    BR.add(ig, metal(hz('A3'), 4.5, 2.2, bright=0.5, strike=0.2), 0.11, 0.0, hall=0.6)
    BR.add(ig, metal(hz('E5'), 3.5, 1.5, ratios=BELL, bright=0.45, strike=0.05), 0.05, 0.25, hall=0.7)
    BR.add(ig + 0.02, line_tone(2.2, hz('E6')), 0.045, -0.2, hall=0.6)
    BR.add(ig + 0.05, pad(['A2', 'E3', 'B3', 'C#4', 'E4'], DUR - ig - 0.05, att=0.8, rel=2.0, cutoff=500, cut_end=2200, voices=5, detune=8), 0.42, hall=0.6)
    BR.add(ig + 0.3, shimmer(['E5', 'A5', 'B5'], DUR - ig - 0.3, att=1.5, rel=2.0, trem=4.0), 0.022, hall=0.7)
    d0, d1 = L['dissolve']
    BR.add(d0 - 0.2, reverse_swell(d1 - d0 + 0.2, bright=True), 0.05)
    f0, f1 = L['lockup_form']
    BR.add(f0, whoosh(f1 - f0, 300, 1800, 0.25, -0.35), 0.05, hall=0.4)
    BR.add(f1 - 0.02, metal(hz('A5'), 2.2, 0.9, ratios=BELL, bright=0.45, strike=0.05), 0.04, -0.3, hall=0.7)
    BR.add(TL['type'][-1]['in'] + 0.1, metal(hz('E6'), 2.0, 0.8, ratios=BELL, bright=0.4, strike=0.03), 0.022, 0.2, hall=0.7)
    s0, s1 = L['sheen']
    BR.add(s0, whoosh(s1 - s0, 2600, 9500, -0.75, 0.75), 0.06, hall=0.5)
    BR.fader = [(0, 0), (L['lockup_form'][1], 0), (Q['fade_out'][0], -3), (DUR, -3)]
    BR.fade = tuple(Q['fade_out'])                                         # with the picture's fade to black
    return B


def finish(B):
    """synth.finish: music, drums and sfx are gated at the pause (render tails included);
    the mix is true digital silence from the pause to EXCELLENCE IS NEVER ORDINARY."""
    return S.finish(B, DUR, 'master_30s', silence=(Q['pause'], Q['excellence']))


if __name__ == '__main__':
    S.R = np.random.default_rng(SEED)
    finish(arrange())
