#!/usr/bin/env python3
"""Música de la bienvenida de Big Mode «Cometa en espiral» (K2, elegida por el dueño), sintetizada desde cero.

Misma partitura que el prototipo del navegador, en Re mayor y sincronizada con OmniaIntro.qml:
   0,0–7,4  pad cálido (Re mayor con novena), entra despacio
   0,2      una nota de arpa: la estrella se suelta;  0,25–1,65 soplo muy suave del vuelo en espiral
   1,65–3,6 nueve notas de arpa que suben (pentatónica) mientras el cometa dibuja el logo
   3,62     campana doble: el aro se cierra;  3,65 oleada grave con la onda que sale del aro
   3,9      gota: cae el punto
   4,7 / 5,3 campanas suaves con «Omnia» y el saludo
   6,9–8,1  soplo que sube: el logo viaja a la barra
   7,9      acorde de resolución (Sol → Re) y cinco notas cuando aparecen los menús (8,5–8,9)
Todo pasa por una reverberación larga y suave. Sin muestras ni licencias de terceros.

    python3 tools/sound/generate_welcome_comet.py [salida.wav]      # por defecto ui/qml/sounds/omnia/welcome.wav
"""
import sys
import wave
from pathlib import Path

import numpy as np

SR = 44100
LEN = 11.2
N = int(SR * LEN)
rng = np.random.default_rng(23)
dry = np.zeros((2, N))
send = np.zeros((2, N))


def hz(note):
    return 440.0 * 2 ** ((note - 69) / 12)


def lowpass(x, cutoff):
    """Paso bajo suave por FFT (caída de ~12 dB/octava a partir de `cutoff`)."""
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    spec /= 1 + (f / cutoff) ** 2
    return np.fft.irfft(spec, len(x))


def osc(kind, freq, n, detune=0.0):
    ph = np.cumsum(np.full(n, freq * 2 ** (detune / 1200) / SR)) % 1.0
    if kind == "sine":
        return np.sin(2 * np.pi * ph)
    if kind == "triangle":
        return 4 * np.abs(ph - 0.5) - 1
    return 2 * ph - 1                                          # sierra (se filtra después)


def envelope(n, attack, release, dur):
    t = np.arange(n) / SR
    e = np.ones(n)
    e[t < attack] = (t[t < attack] / attack)
    tail = t > dur - release
    e[tail] *= np.exp(-6.5 * (t[tail] - (dur - release)) / release)
    return e


def place(sig, start, gain, wet, pan=0.0):
    i = int(start * SR)
    n = min(len(sig), N - i)
    if n <= 0:
        return
    left, right = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    for ch, k in ((0, left), (1, right)):
        dry[ch, i:i + n] += sig[:n] * gain * k * (1 - wet * 0.5) * 1.41
        send[ch, i:i + n] += sig[:n] * gain * k * wet * 1.41


def voice(start, note, dur, kind="sine", gain=0.12, attack=0.01, release=0.9, cutoff=6000, detune=0.0, wet=0.6, pan=0.0):
    n = int(dur * SR)
    sig = osc(kind, hz(note), n, detune)
    if cutoff < 8000 or kind != "sine":
        sig = lowpass(sig, cutoff)
    place(sig * envelope(n, attack, release, dur), start, gain, wet, pan)


def bell(start, note, gain=0.07, pan=0.0):
    voice(start, note, 2.8, gain=gain, attack=0.004, release=2.7, wet=0.85, pan=pan)
    voice(start, note + 24, 1.1, gain=gain * 0.22, attack=0.003, release=1.0, wet=0.9, pan=-pan)


def harp(start, note, gain=0.04, pan=0.0):
    voice(start, note, 1.5, kind="triangle", gain=gain, attack=0.006, release=1.4, cutoff=3000, wet=0.75, pan=pan)


def pad(start, notes, dur, gain=0.032):
    for i, note in enumerate(notes):
        for d, p in ((-7, -0.4), (7, 0.4)):
            voice(start, note, dur, kind="saw", gain=gain, attack=2.4, release=2.4, cutoff=850 + i * 110, detune=d, wet=0.75, pan=p)


def drop(start):
    n = int(0.6 * SR)
    t = np.arange(n) / SR
    f = 540 + (1300 - 540) * np.exp(-t / 0.06)
    sig = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.11) * np.minimum(1, t / 0.01)
    place(sig, start, 0.07, 0.8)


def swell(start):
    voice(start, 38, 2.4, gain=0.15, attack=0.03, release=2.2, cutoff=200, wet=0.4)
    voice(start, 45, 2.4, gain=0.06, attack=0.05, release=2.2, cutoff=400, wet=0.6)


def breath(start, dur, f0, f1, peak, pan_from=0.0, pan_to=0.0):
    """Soplo: ruido en banda que barre de f0 a f1 (por bloques con ventana, solapados)."""
    n = int(dur * SR)
    noise = rng.standard_normal(n)
    out = np.zeros(n)
    block, hop = 4096, 1024
    win = np.hanning(block)
    freqs = np.fft.rfftfreq(block, 1 / SR)
    for i in range(0, n - block, hop):
        k = i / n
        fc = f0 * (f1 / f0) ** min(1, k / 0.8)
        mask = np.exp(-0.5 * (np.log2(np.maximum(freqs, 1) / fc) / 0.45) ** 2)
        out[i:i + block] += np.fft.irfft(np.fft.rfft(noise[i:i + block] * win) * mask, block) * win
    t = np.arange(n) / dur / SR
    env = np.where(t < 0.6, (t / 0.6) ** 2, np.exp(-6 * (t - 0.6) / 0.4))
    out = out / (np.abs(out).max() or 1) * env
    for step in range(8):                              # el soplo se desplaza entre altavoces
        a, b = step * n // 8, (step + 1) * n // 8
        place(out[a:b], start + a / SR, peak * 8, 0.7, pan_from + (pan_to - pan_from) * step / 7)


PENTA = [74, 76, 78, 81, 83, 86, 88, 90, 93]
pad(0.0, [50, 57, 62, 66, 69, 76], 7.4)
harp(0.2, 86, 0.03, pan=0.5)
breath(0.25, 1.4, 900, 3200, 0.018, pan_from=0.7, pan_to=-0.3)            # el cometa gira y entra
for i in range(9):
    harp(1.65 + i * 0.24, PENTA[i], 0.03, pan=-0.4 + i * 0.1)
E = 0.7
bell(E + 2.92, 81, 0.055)
bell(E + 2.94, 88, 0.028, pan=0.2)
swell(E + 2.95)
drop(E + 3.2)
bell(E + 4.0, 86, 0.045, pan=-0.15)
bell(E + 4.6, 90, 0.03, pan=0.15)
breath(E + 6.2, 1.2, 280, 2400, 0.045, pan_from=0.0, pan_to=-0.6)         # el logo viaja arriba a la izquierda
pad(E + 7.2, [55, 62, 66, 69, 74], 2.8, gain=0.028)
for i, note in enumerate([74, 76, 78, 81, 86]):
    harp(E + 7.8 + i * 0.1, note, 0.022, pan=-0.6 + i * 0.25)

# reverberación: respuesta al impulso de ruido que decae en 3,4 s (distinta por canal, para que se abra el estéreo)
ir_len = int(3.4 * SR)
decay = (1 - np.arange(ir_len) / ir_len) ** 3
wet = np.zeros((2, N))
for ch in range(2):
    ir = rng.standard_normal(ir_len) * decay
    ir /= np.sqrt((ir ** 2).sum())
    size = 1 << int(np.ceil(np.log2(N + ir_len)))
    wet[ch] = np.fft.irfft(np.fft.rfft(send[ch], size) * np.fft.rfft(ir, size), size)[:N]
mix = (dry + wet * 0.45) * 0.55
fade = np.ones(N)
fade[-int(0.6 * SR):] = np.linspace(1, 0, int(0.6 * SR)) ** 2
mix *= fade
mix *= 0.6 / np.abs(mix).max()                         # pico a -4,4 dBFS, como los demás sonidos de Omnia
out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "ui/qml/sounds/omnia/welcome.wav"
with wave.open(str(out), "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((np.clip(mix.T, -1, 1) * 32767).astype("<i2").tobytes())
print(out, f"{LEN:.1f} s")
