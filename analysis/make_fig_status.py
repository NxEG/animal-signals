#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""رسم أصلي: توزيع صفوف السجل على الحالات، لكل نوع، وللإشارات والأدلة معاً.

المصدر الرقمي: data/signals.csv و data/evidence.csv (العدّ يُعاد حسابه في كل تشغيل).
الرسم من إعداد المشروع. النصوص إنجليزية لأن matplotlib لا يشكّل العربية بلا محرك تشكيل.
"""
import csv, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "media", "fig-status-mix.png")

def rows(name):
    with open(os.path.join(BASE, "data", name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))

sig = rows("signals.csv")
ev = rows("evidence.csv")

sp_map = {"كلب": "dog", "كلاب": "dog", "قط": "cat", "قطط": "cat", "سباع": "big cats"}
status_order = ["مُثبت", "مُثبت بحدود", "مُرجّح", "مُرجّح جزئياً", "وصفي", "غير مُثبت", "مؤجل"]
status_en = {
    "مُثبت": "established",
    "مُثبت بحدود": "established (bounded)",
    "مُرجّح": "provisional",
    "مُرجّح جزئياً": "partly provisional",
    "وصفي": "descriptive",
    "غير مُثبت": "not established",
    "مؤجل": "deferred",
}
colors = {
    "مُثبت": "#0f6b4f",
    "مُثبت بحدود": "#3f9d7a",
    "مُرجّح": "#c9a227",
    "مُرجّح جزئياً": "#e0c264",
    "وصفي": "#9aa4ad",
    "غير مُثبت": "#b4534b",
    "مؤجل": "#6d6d6d",
}

def counts(data, key):
    out = {}
    for r in data:
        sp = sp_map.get(r[key], r[key])
        out.setdefault(sp, {}).setdefault(r["status"], 0)
        out[sp][r["status"]] += 1
    return out

sig_c, ev_c = counts(sig, "group"), counts(ev, "species")
species = ["dog", "cat", "big cats"]

fig, axes = plt.subplots(1, 2, figsize=(12.6, 4.9), gridspec_kw={"width_ratios": [1.25, 1]})

for ax, data, title in ((axes[0], sig_c, "signal rows"), (axes[1], ev_c, "evidence rows")):
    ypos = list(range(len(species)))
    left = [0] * len(species)
    for st in status_order:
        vals = [data.get(sp, {}).get(st, 0) for sp in species]
        if not any(vals):
            continue
        ax.barh(ypos, vals, left=left, height=0.55, color=colors[st], label=status_en[st])
        for i, v in enumerate(vals):
            if v:
                ax.text(left[i] + v / 2, ypos[i], str(v), ha="center", va="center",
                        fontsize=8.5, color="white" if st in ("مُثبت", "مُثبت بحدود", "غير مُثبت", "مؤجل") else "#1b1b1b")
        left = [l + v for l, v in zip(left, vals)]
    totals = [sum(data.get(sp, {}).values()) for sp in species]
    for i, t in enumerate(totals):
        ax.text(left[i] + 0.6, ypos[i], f"n = {t}", va="center", fontsize=9, color="#333")
    ax.set_yticks(ypos)
    ax.set_yticklabels(species, fontsize=10)
    ax.set_xlabel("rows (count of register rows, not animals)", fontsize=9)
    ax.set_title(f"{title}: status by species", fontsize=10.5)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_xlim(0, max(totals) + 6)

handles, labels = axes[0].get_legend_handles_labels()
fig.legend(handles, labels, loc="lower center", ncol=4, fontsize=8.5, frameon=False,
           bbox_to_anchor=(0.5, -0.02))
fig.suptitle("How much of the register is measured, and how much is still description", fontsize=11.5)
fig.tight_layout(rect=(0, 0.06, 1, 0.95))
fig.savefig(OUT, dpi=170, bbox_inches="tight")
print("wrote", OUT)
print("signals:", {k: sum(v.values()) for k, v in sig_c.items()})
print("evidence:", {k: sum(v.values()) for k, v in ev_c.items()})
