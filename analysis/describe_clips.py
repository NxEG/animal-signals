#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""قياس وصفي لكل مقاطع media: مدة، طاقة، مركز طيفي، تردد الذروة، وتردد أساسي تقديري.
لا يصنّف ولا يقارن معانٍ. الغرض: جدول واحد يبيّن الفروق الخام بين الملفات المتاحة."""
import wave, os, json, glob
import numpy as np

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEDIA = os.path.join(BASE, "media")
OUT = os.path.join(BASE, "analysis", "results", "clip_description.json")


def read_wav(path):
    with wave.open(path, "rb") as w:
        n, sr, ch, sw = w.getnframes(), w.getframerate(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(n)
    if sw != 2:
        raise ValueError(path)
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    return x, sr


def describe(path):
    x, sr = read_wav(path)
    eps = 1e-12
    rms = float(np.sqrt(np.mean(x ** 2)) + eps)
    win = 2048 if len(x) >= 2048 else 1024
    if len(x) < win:
        x = np.pad(x, (0, win - len(x)))
    frames = np.lib.stride_tricks.sliding_window_view(x, win)[::win // 2]
    spec = np.abs(np.fft.rfft(frames * np.hanning(win), axis=1)) + eps
    freqs = np.fft.rfftfreq(win, 1.0 / sr)
    mag = spec.mean(axis=0)
    centroid = float((freqs * mag).sum() / mag.sum())
    peak = float(freqs[int(np.argmax(mag))])
    # قياس الدورية يُحسب كتشخيص فقط ولا يُستخدم لتقدير تردد أساسي:
    # جرّبناه على هذه الملفات وفشل في التمييز (الضابط الضجيجي سجل 0.97 مقابل 0.93 للزئير)،
    # لذلك لا يُنشر تردد أساسي تقديري لهذه المجموعة.
    seg = x[:min(len(x), int(2 * sr))]
    xc = seg - seg.mean()
    n = len(xc)
    nfft = 1 << int(np.ceil(np.log2(2 * n)))
    f = np.fft.rfft(xc, nfft)
    ac = np.fft.irfft(f * np.conj(f), nfft)[:n]
    ac = ac / (ac[0] + eps)
    lo = int(sr / 1000); hi = min(len(ac) - 1, int(sr / 60))
    periodicity = float(np.max(ac[lo:hi])) if hi > lo else 0.0
    return {
        "file": os.path.basename(path),
        "seconds": round(len(x) / sr, 2),
        "sample_rate": sr,
        "rms": round(rms, 4),
        "spectral_centroid_hz": round(centroid, 0),
        "peak_freq_hz": round(peak, 1),
        "periodicity_diagnostic": round(periodicity, 3),
    }


rows = [describe(p) for p in sorted(glob.glob(os.path.join(MEDIA, "*.wav")))]
os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump(rows, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for r in rows:
    print(f'{r["file"]:38s} {r["seconds"]:6.2f}s  level={r["rms"]:.4f}  centroid={r["spectral_centroid_hz"]:6.0f}Hz  peak={r["peak_freq_hz"]:7.1f}Hz  periodicity_diag={r["periodicity_diagnostic"]:.2f}')
