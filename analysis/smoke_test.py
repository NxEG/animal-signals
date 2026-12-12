#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""اختبار دخان فقط: يقرأ ملفات الوسائط ويطبع خصائصها.
لا يحسب دقة ولا يصنف ولا يستنتج معنى. المخرج المسموح: مدة، معدل عينات، قنوات، RMS، مركز طيفي.
"""
import wave, sys, os, json
import numpy as np

def read_wav(path):
    with wave.open(path, "rb") as w:
        n, sr, ch, sw = w.getnframes(), w.getframerate(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(n)
    dt = {1: np.int8, 2: np.int16, 4: np.int32}[sw]
    x = np.frombuffer(raw, dtype=dt).astype(np.float64)
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    if sw == 2:
        x /= 32768.0
    elif sw == 4:
        x /= 2147483648.0
    elif sw == 1:
        x /= 128.0
    return x, sr

def feats(path):
    x, sr = read_wav(path)
    rms = float(np.sqrt(np.mean(x**2))) if len(x) else 0.0
    win = 2048
    if len(x) >= win:
        frames = np.lib.stride_tricks.sliding_window_view(x, win)[::win]
        spec = np.abs(np.fft.rfft(frames * np.hanning(win), axis=1))
        freqs = np.fft.rfftfreq(win, 1.0 / sr)
        mag = spec.sum(axis=0)
        centroid = float((freqs * mag).sum() / mag.sum()) if mag.sum() > 0 else 0.0
        peak = float(freqs[int(np.argmax(mag))]) if mag.sum() > 0 else 0.0
    else:
        centroid = peak = 0.0
    return {"file": os.path.basename(path), "seconds": round(len(x) / sr, 3),
            "sample_rate": sr, "rms": round(rms, 5),
            "spectral_centroid_hz": round(centroid, 1), "peak_freq_hz": round(peak, 1)}

if __name__ == "__main__":
    out = [feats(p) for p in sys.argv[1:]]
    print(json.dumps(out, ensure_ascii=False, indent=1))
