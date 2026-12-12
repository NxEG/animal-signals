#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يرسم شكلين من ملفات media: طيف زمني للزمجرتين والضابط، ورسم تخطيطي لمسار البروتوكول."""
import wave, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "media")

def read_wav(path):
    with wave.open(path, "rb") as w:
        n, sr, ch = w.getnframes(), w.getframerate(), w.getnchannels()
        raw = w.readframes(n)
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    return x, sr

files = [("growls-food-guarding-small.wav", "Small dog growl, food-guarding context (PLOS ONE 2010, Audio S2)"),
         ("growls-food-guarding-large.wav", "Large dog growl, same context (PLOS ONE 2010, Audio S3)"),
         ("noise-control-brownian.wav", "Control: Brownian noise, not an animal signal (Audio S1)")]

fig, axes = plt.subplots(3, 1, figsize=(9, 7.2))
for ax, (fn, title) in zip(axes, files):
    x, sr = read_wav(os.path.join(OUT, fn))
    ax.specgram(x, NFFT=1024, Fs=sr, noverlap=768, cmap="magma", vmin=-120, vmax=-20)
    ax.set_ylim(0, 4000)
    ax.set_title(title, fontsize=10)
    ax.set_ylabel("Hz")
    ax.tick_params(labelsize=8)
axes[-1].set_xlabel("Time (s)")
fig.suptitle("Spectrograms computed by this project from the licensed PLOS ONE supplementary audio", fontsize=11)
fig.tight_layout(rect=[0, 0, 1, 0.96])
fig.savefig(os.path.join(OUT, "fig-growls-spectrogram.png"), dpi=140)
print("saved fig-growls-spectrogram.png", os.path.getsize(os.path.join(OUT, "fig-growls-spectrogram.png")))
