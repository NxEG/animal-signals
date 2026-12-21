#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""رسم أصلي: جهات القياس في السجل — أي صف يقيس المستقبِل، وأي صف قياس بشري/آلي،
وأي صف ارتباط إنتاج، وأي صف وصفي بلا قياس، لكل نوع.

المصدر الرقمي: data/signals.csv، والقواعد نفسها المستخدمة في جدول «ما يقيسه السجل فعلاً» في build.py.
الرسم من إعداد المشروع. النصوص إنجليزية لأن matplotlib لا يشكّل العربية بلا محرك تشكيل.
"""
import csv, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "media", "fig-sides.png")

with open(os.path.join(BASE, "data", "signals.csv"), encoding="utf-8", newline="") as f:
    sig = list(csv.DictReader(f))

human = ("استقبال بشري", "ترميز خبراء", "حكم مستمعين", "شمّ بشري", "مُرمَّز", "مرمّز", "ترميز بشري",
         "قياس بشري", "مصنّف", "بشرياً", "بالأذن", "تصنيف آلي")
recv = ("استقبال", "استجابة")
cats = ["receiver", "human or machine coded", "production correlation", "descriptive"]
groups = [("كلب", "dog"), ("قط", "cat"), ("سباع", "big cats")]
colors = ["#0f6b4f", "#3f9d7a", "#c9a227", "#9aa4ad"]

grid = {g: {c: 0 for c in cats} for g, _ in groups}
for r in sig:
    name = r["signal"]
    if "استقبال بشري" in name:
        k = cats[1]
    elif any(m in name for m in recv):
        k = cats[0]
    elif any(m in name for m in human):
        k = cats[1]
    elif r["status"].strip() == "وصفي":
        k = cats[3]
    else:
        k = cats[2]
    grid[r["group"]][k] += 1

labels = [en for _, en in groups]
fig, ax = plt.subplots(figsize=(11, 4.6), dpi=150)
left = [0, 0, 0]
for ci, c in enumerate(cats):
    vals = [grid[g][c] for g, _ in groups]
    ax.barh(labels, vals, left=left, color=colors[ci], label=c, height=0.55)
    for yi, v in enumerate(vals):
        if v:
            ax.text(left[yi] + v / 2, yi, str(v), ha="center", va="center",
                    color="white" if ci < 2 else "#1b1b1b", fontsize=10)
    left = [left[i] + vals[i] for i in range(3)]

totals = [sum(grid[g].values()) for g, _ in groups]
for yi, t in enumerate(totals):
    ax.text(t + 0.6, yi, f"n = {t}", va="center", fontsize=10, color="#333333")

ax.set_xlabel("rows (count of register rows, not animals)")
ax.set_title("Which side of the exchange each row measures")
ax.legend(ncol=4, fontsize=8.5, frameon=False, loc="lower center", bbox_to_anchor=(0.5, -0.42))
ax.set_xlim(0, max(totals) + 5)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
fig.text(0.01, 0.01, "Computed in this repo from data/signals.csv. Classification from the row name and status, not a quality judgement.",
         fontsize=7.5, color="#555555")
fig.tight_layout(rect=(0, 0.04, 1, 1))
fig.savefig(OUT, bbox_inches="tight")
print("wrote", OUT)
for g, en in groups:
    print(en, grid[g], "total", sum(grid[g].values()))
