#!/usr/bin/env python3
"""Vygeneruje vlastní (autorsky čistou) hudbu pro video – syntéza v numpy.

Použití:  python3 make_music.py [délka_s] [výstup.wav]
"""
import sys
import wave
from pathlib import Path

import numpy as np

SR = 44100
DUR = float(sys.argv[1]) if len(sys.argv) > 1 else 23.6
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).parent / "music.wav"

BPM = 112
BEAT = 60 / BPM
BAR = 4 * BEAT
rng = np.random.default_rng(7)

N = int((DUR + 3) * SR)
L = np.zeros(N)
R = np.zeros(N)


def midi(n):
    return 440 * 2 ** ((n - 69) / 12)


def add(sig, start, pan=0.0, gain=1.0):
    i = int(start * SR)
    if i >= N:
        return
    sig = sig[: N - i] * gain
    L[i:i + len(sig)] += sig * np.sqrt(0.5 * (1 - pan))
    R[i:i + len(sig)] += sig * np.sqrt(0.5 * (1 + pan))


def t_arr(d):
    return np.arange(int(d * SR)) / SR


# Progrese: C – G – Am – F (optimistická, "stavební")
CHORDS = [
    (48, [60, 64, 67, 72]),   # C
    (43, [59, 62, 67, 71]),   # G
    (45, [60, 64, 69, 72]),   # Am
    (41, [60, 65, 69, 72]),   # F
]
n_bars = int(np.ceil(DUR / BAR))


def pad(notes, d):
    t = t_arr(d)
    s = np.zeros_like(t)
    for n in notes:
        f = midi(n)
        for det in (-0.12, 0.12):
            ff = f * 2 ** (det / 12)
            s += np.sin(2 * np.pi * ff * t) + 0.3 * np.sin(4 * np.pi * ff * t) + 0.1 * np.sin(6 * np.pi * ff * t)
    env = np.minimum(1, t / 0.35) * np.minimum(1, (d - t) / 0.4)
    return s * env / (len(notes) * 2)


def bass(n, d):
    t = t_arr(d)
    f = midi(n)
    s = np.sin(2 * np.pi * f * t) + 0.35 * np.sign(np.sin(2 * np.pi * f * t)) * 0.4
    return s * np.exp(-t * 5) * np.minimum(1, t / 0.005)


def pluck(n, d=0.6):
    t = t_arr(d)
    f = midi(n)
    s = np.sin(2 * np.pi * f * t) + 0.4 * np.sin(4 * np.pi * f * t) * np.exp(-t * 8)
    return s * np.exp(-t * 6) * np.minimum(1, t / 0.003)


def kick():
    t = t_arr(0.4)
    f = 45 + 90 * np.exp(-t * 30)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t * 9)


def snare():
    t = t_arr(0.25)
    nz = rng.standard_normal(len(t))
    nz = np.diff(nz, prepend=0)
    tone = np.sin(2 * np.pi * 190 * t) * np.exp(-t * 25)
    return (0.6 * nz * np.exp(-t * 18) + 0.5 * tone)


def hat(open_=False):
    t = t_arr(0.18 if open_ else 0.06)
    nz = np.diff(np.diff(rng.standard_normal(len(t)), prepend=0), prepend=0)
    return nz * np.exp(-t * (18 if open_ else 70)) * 0.25


for b in range(n_bars):
    root, notes = CHORDS[b % 4]
    t0 = b * BAR
    last = b == n_bars - 1
    add(pad(notes, BAR + (2.5 if last else 0.3)), t0, gain=0.55)

    # basa – osminy od 2. taktu
    if b >= 1:
        for k in range(8):
            if last and k > 0:
                break
            add(bass(root, BEAT / 2 + (1.5 if last else 0)), t0 + k * BEAT / 2, gain=0.55)

    # arpeggio – od 3. taktu
    if b >= 2 and not last:
        pattern = [0, 1, 2, 3, 2, 1, 2, 3]
        for k, p in enumerate(pattern):
            n = notes[p] + 12
            pan = -0.4 if k % 2 == 0 else 0.4
            add(pluck(n), t0 + k * BEAT / 2, pan=pan, gain=0.22)

    # bicí – od 2. taktu, poslední takt jen úder
    if b >= 1:
        if last:
            add(kick(), t0, gain=0.9)
            continue
        for k in range(4):
            add(kick(), t0 + k * BEAT, gain=0.9 if k % 2 == 0 else 0.6)
            if k in (1, 3):
                add(snare(), t0 + k * BEAT, gain=0.35)
        for k in range(8):
            add(hat(open_=(k % 4 == 3)), t0 + k * BEAT / 2, pan=0.3, gain=1.0)
    else:
        # nástup – zvyšující se hi-hat
        for k in range(8):
            add(hat(), t0 + BAR / 2 + k * BEAT / 4, pan=0.3, gain=0.3 + 0.08 * k)


def reverb(x):
    out = x.copy()
    for d, g in ((0.031, 0.35), (0.047, 0.3), (0.071, 0.25), (0.113, 0.2), (0.167, 0.15)):
        k = int(d * SR)
        y = np.zeros_like(x)
        y[k:] = x[:-k] * g
        out += y
    return out


L, R = reverb(L), reverb(R)
st = np.stack([L, R], axis=1)[: int(DUR * SR)]

# fade in/out a normalizace
n = len(st)
fade = np.ones(n)
fi, fo = int(0.3 * SR), int(2.0 * SR)
fade[:fi] = np.linspace(0, 1, fi)
fade[-fo:] = np.linspace(1, 0, fo) ** 1.5
st *= fade[:, None]
st = np.tanh(st / np.max(np.abs(st)) * 1.3) * 0.89

with wave.open(str(OUT), "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((st * 32767).astype("<i2").tobytes())
print("Hudba:", OUT, f"{DUR:.1f} s")
