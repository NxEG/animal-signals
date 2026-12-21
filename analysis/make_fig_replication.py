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
_src = rows("sources.csv")
src_ids = {r["id"] for r in _src}
src_lab = {r["id"]: (r.get("lab") or "").strip() for r in _src}

groups = [("كلب", "dog"), ("قط", "cat"), ("سباع", "big cats")]
grid = {g: {"one": 0, "indep": 0, "same": 0} for g, _ in groups}
for r in sig:
    ids = set(re.findall(r"S\d{2,3}", r["sources"]))
    for e in re.findall(r"E\d{2,3}", r["sources"]):
        if e in ev:
            ids |= set(re.findall(r"S\d{2,3}", ev[e]["source_ids"]))
    ids &= src_ids
    labs = {src_lab[i] for i in ids} - {""}
    if len(ids) <= 1:
        grid[r["group"]]["one"] += 1
    elif len(labs) >= 2:
        grid[r["group"]]["indep"] += 1
    else:
        grid[r["group"]]["same"] += 1

labels = [en for _, en in groups]
fig, ax = plt.subplots(figsize=(9.5, 4.2), dpi=150)
one = [grid[g]["one"] for g, _ in groups]
indep = [grid[g]["indep"] for g, _ in groups]
same = [grid[g]["same"] for g, _ in groups]
ax.barh(labels, one, color="#9aa4ad", height=0.5, label="one source")
ax.barh(labels, indep, left=one, color="#0f6b4f", height=0.5, label="two labs or more")
ax.barh(labels, same, left=[o + i for o, i in zip(one, indep)], color="#c9a227", height=0.5, label="more than one paper, one lab")
for yi, (o, i, s) in enumerate(zip(one, indep, same)):
    if o:
        ax.text(o / 2, yi, str(o), ha="center", va="center", color="white", fontsize=11)
    if i:
        ax.text(o + i / 2, yi, str(i), ha="center", va="center", color="white", fontsize=11)
    if s:
        ax.text(o + i + s / 2, yi, str(s), ha="center", va="center", color="#1b1b1b", fontsize=11)
    ax.text(o + i + s + 0.6, yi, f"n = {o + i + s}", va="center", fontsize=10, color="#333333")
ax.set_xlabel("rows (count of register rows, not animals or studies)")
ax.set_title("How many independent groups each row rests on")
ax.legend(ncol=3, fontsize=8.5, frameon=False, loc="lower center", bbox_to_anchor=(0.5, -0.36))
ax.set_xlim(0, max(o + i + s for o, i, s in zip(one, indep, same)) + 6)
for side in ("top", "right"):
    ax.spines[side].set_visible(False)
fig.text(0.01, 0.01, "Independence is counted per lab (author or affiliation), not per paper; a blank lab is not counted as independent.",
         fontsize=7.5, color="#666666")
fig.tight_layout(rect=(0, 0.06, 1, 1))
fig.savefig(OUT)
print("wrote", OUT)
