#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""رسم أصلي: كم صفاً في السجل يقف على مصدر واحد، وكم يقف على أكثر من مصدر، لكل نوع.

المصدر الرقمي: data/signals.csv مع data/evidence.csv و data/sources.csv.
عدد المصادر لصف = اتحاد معرّفات S في عمود إسناد الصف وفي صفوف الأدلة التي يشير إليها.
وأكثر من مصدر لا يعني تكراراً مستقلاً بالضرورة: قد يكون المصدران لنفس المجموعة أو لجزأين مختلفين من الادعاء.
الرسم من إعداد المشروع. النصوص إنجليزية لأن matplotlib لا يشكّل العربية بلا محرك تشكيل.
"""
import csv, os, re
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "media", "fig-replication.png")


def rows(name):
    with open(os.path.join(BASE, "data", name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


sig = rows("signals.csv")
ev = {r["id"]: r for r in rows("evidence.csv")}
src_ids = {r["id"] for r in rows("sources.csv")}

groups = [("كلب", "dog"), ("قط", "cat"), ("سباع", "big cats")]
grid = {g: {1: 0, 2: 0} for g, _ in groups}
for r in sig:
    ids = set(re.findall(r"S\d{2,3}", r["sources"]))
    for e in re.findall(r"E\d{2,3}", r["sources"]):
        if e in ev:
            ids |= set(re.findall(r"S\d{2,3}", ev[e]["source_ids"]))
    ids &= src_ids
    grid[r["group"]][1 if len(ids) <= 1 else 2] += 1

labels = [en for _, en in groups]
fig, ax = plt.subplots(figsize=(9.5, 4.2), dpi=150)
single = [grid[g][1] for g, _ in groups]
multi = [grid[g][2] for g, _ in groups]
ax.barh(labels, single, color="#9aa4ad", height=0.5, label="one source")
ax.barh(labels, multi, left=single, color="#0f6b4f", height=0.5, label="two or more sources")
for yi, (s, m) in enumerate(zip(single, multi)):
    if s:
        ax.text(s / 2, yi, str(s), ha="center", va="center", color="white", fontsize=11)
    if m:
        ax.text(s + m / 2, yi, str(m), ha="center", va="center", color="white", fontsize=11)
    ax.text(s + m + 0.6, yi, f"n = {s + m}", va="center", fontsize=10, color="#333333")
ax.set_xlabel("rows (count of register rows, not animals or studies)")
ax.set_title("How many sources each row rests on")
ax.legend(ncol=2, fontsize=9, frameon=False, loc="lower center", bbox_to_anchor=(0.5, -0.36))
ax.set_xlim(0, max(s + m for s, m in zip(single, multi)) + 6)
for side in ("top", "right"):
    ax.spines[side].set_visible(False)
fig.text(0.01, 0.01, "Two sources do not mean independent replication: they may be the same group or two parts of one claim.",
         fontsize=7.5, color="#666666")
fig.tight_layout(rect=(0, 0.06, 1, 1))
fig.savefig(OUT)
print("wrote", OUT)
