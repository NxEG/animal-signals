#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""عدّ أنواع النداء وسياقاتها في جدول استخلاص المراجعة المنهجية للسنوريات.

المصدر: الملحق 4 في ملف figshare 32104442 (CC BY 4.0). السكربت لا يصنّف السياق آلياً:
يجمع صفوف كل عائلة نداء ويعيد طباعة نص السياق كما هو، فالأرقام المنشورة تُقرأ من
الصفوف نفسها ويمكن لأي قارئ تدقيقها. العدّ وصفي عن الأدبيات لا قياس على حيوان،
وعدد الصفوف يتبع عدد الدراسات لكل نوع لا قوة الدليل.

التجميع بكلمة نوع النداء: prusten/chuff/puff، hiss، growl، purr، وعائلة meow/mew/miaow.
"""
import json, os, urllib.request
import openpyxl

OUT = "analysis/results/felidae_contexts.json"
CACHE = os.environ.get("FELIDAE_DIR", "/tmp/ctxdata")
URL = "https://ndownloader.figshare.com/files/64031012"
FILE = "tbio_a_2648721_sm1919.xlsx"
GROUPS = {
    "prusten_chuff_puff": ("prusten", "chuff", "puff"),
    "hiss": ("hiss",),
    "growl": ("growl",),
    "purr": ("purr",),
    "meow_family": ("meow", "mew", "miaow"),
}


def load():
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, FILE)
    if not os.path.exists(path):
        urllib.request.urlretrieve(URL, path)
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb["Supplement 4- data extraction"]
    rows = list(ws.iter_rows(values_only=True))
    ix = {h: i for i, h in enumerate(rows[0]) if h}
    out = []
    for r in rows[1:]:
        if not any(c not in (None, "") for c in r):
            continue
        def g(name):
            i = ix.get(name)
            return str(r[i] or "").strip() if i is not None else ""
        out.append({"call": g("call type "), "ctx": g("context/function"), "species": g("(sub)species")})
    return out


def main():
    rows = load()
    res = {"source": "figshare 32104442 supplement 4 (CC BY 4.0)",
           "n_extraction_rows": len(rows),
           "n_rows_with_call_type": sum(1 for r in rows if r["call"]),
           "note": "counts are descriptive over the literature extraction; context text is printed verbatim for audit",
           "groups": {}}
    for name, keys in GROUPS.items():
        sel = [r for r in rows if r["call"] and any(k in r["call"].lower() for k in keys)]
        res["groups"][name] = {
            "rows": len(sel),
            "species_strings": len({r["species"] for r in sel}),
            "species": sorted({r["species"] for r in sel}),
            "contexts": [{"species": r["species"], "call": r["call"], "context": r["ctx"]} for r in sel],
        }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("rows:", res["n_extraction_rows"], "with call type:", res["n_rows_with_call_type"])
    for name, v in res["groups"].items():
        print(f'{name:20s} rows={v["rows"]:3d} species_strings={v["species_strings"]:2d}')


if __name__ == "__main__":
    main()
