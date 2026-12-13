#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""رسم أصلي: تغطية وصف السياق لكل عائلة نداء في جدول استخلاص المراجعة،
وحدود نتيجة الفهد (تغطية الحالة الكاملة وأصنافها المسقطة).

المصدر الرقمي: analysis/results/felidae_contexts.json و analysis/results/cheetah_completecase.json
كلاهما محسوب في المستودع من ملفات بترخيص CC BY 4.0. الرسم من إعداد المشروع.
النصوص إنجليزية لأن matplotlib لا يشكّل العربية بلا محرك تشكيل.
"""
import json, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "media", "fig-context-coverage.png")

fel = json.load(open(os.path.join(BASE, "analysis", "results", "felidae_contexts.json"), encoding="utf-8"))
cc = json.load(open(os.path.join(BASE, "analysis", "results", "cheetah_completecase.json"), encoding="utf-8"))

groups = ["purr", "prusten_chuff_puff", "growl", "hiss", "meow_family"]
labels = {
    "purr": "purr",
    "prusten_chuff_puff": "prusten / chuff / puff",
    "growl": "growl",
    "hiss": "hiss",
    "meow_family": "meow / mew family",
}
rows = [fel["groups"][g]["rows"] for g in groups]
species = [fel["groups"][g]["species_strings"] for g in groups]

fig, axes = plt.subplots(1, 2, figsize=(12.4, 4.9), gridspec_kw={"width_ratios": [1.45, 1]})

ax = axes[0]
y = range(len(groups))
ax.barh([i + 0.2 for i in y], rows, height=0.38, color="#0f6b4f", label="extraction rows")
ax.barh([i - 0.2 for i in y], species, height=0.38, color="#c9a227", label="species name strings")
for i, (r, s) in enumerate(zip(rows, species)):
    ax.text(r + 0.6, i + 0.2, str(r), va="center", fontsize=9, color="#0f6b4f")
    ax.text(s + 0.6, i - 0.2, str(s), va="center", fontsize=9, color="#8a6d0b")
ax.set_yticks(list(y))
ax.set_yticklabels([labels[g] for g in groups], fontsize=10)
ax.set_xlabel("count in the review's extraction table (n = 287 rows)", fontsize=9)
ax.set_title("How often each call-type family is described, and in how many species", fontsize=10.5)
ax.legend(fontsize=8.5, loc="lower right", frameon=False)
ax.spines[["top", "right"]].set_visible(False)
ax.set_xlim(0, max(rows + species) + 6)

ax2 = axes[1]
v = cc["variants"]
names = ["core5\n(5 features)", "f0 only\n(4 features)", "core5 + f0\n(9 features)"]
keys = ["core5", "f0only", "core5_plus_f0"]
vals = [v[k]["balanced_accuracy"] for k in keys]
nulls = [v[k]["null_permutation_mean"] for k in keys]
x = range(len(keys))
ax2.bar([i - 0.19 for i in x], vals, width=0.36, color="#0f6b4f", label="balanced accuracy")
ax2.bar([i + 0.19 for i in x], nulls, width=0.36, color="#8a6114", label="shuffled-label null")
for i, (a, b) in enumerate(zip(vals, nulls)):
    ax2.text(i - 0.19, a + 0.015, f"{a:.4f}", ha="center", fontsize=8.5, color="#0f6b4f")
    ax2.text(i + 0.19, b + 0.015, f"{b:.4f}", ha="center", fontsize=8.5, color="#8a6114")
ax2.set_xticks(list(x))
ax2.set_xticklabels(names, fontsize=9)
ax2.set_ylim(0, 1.0)
ax2.set_ylabel("balanced accuracy", fontsize=9)
ax2.set_title("Cheetah call type, complete-case subset\n" + str(cc["n_calls_subset"]) + " of " + str(cc["n_calls_full"]) + " calls ("
              + f"{cc['coverage']*100:.1f}%), 4 of 7 classes left", fontsize=10.5)
ax2.legend(fontsize=8.5, frameon=False, loc="upper left")
ax2.spines[["top", "right"]].set_visible(False)

fig.text(0.01, 0.008,
         "Original figure, computed in this repo from two CC BY 4.0 sources (Felidae review supplement, figshare 32104442; cheetah PLOS ONE 2016, figshare 3915636).\n"
         "Left: descriptive counts over the literature, not measurements on animals. Right: the complete-case subset drops chirr, hiss and purr entirely, so these bars are not comparable to the 7-class result.",
         fontsize=6.8, color="#555", linespacing=1.35)
fig.tight_layout(rect=(0, 0.075, 1, 1))
os.makedirs(os.path.dirname(OUT), exist_ok=True)
fig.savefig(OUT, dpi=170)
print("wrote", OUT, os.path.getsize(OUT), "bytes")
