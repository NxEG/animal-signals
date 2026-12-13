#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""قياس أثر التقسيم: تقسيم مجمّع حسب المصدر مقابل تقسيم عشوائي على مستوى المقطع.

نفس البيانات (ESC-50، كلب/قطة، 80 مقطعاً من 65 معرّف مصدر) ونفس الميزات والنموذج
ونفس البذرة. الفرق الوحيد هو التقسيم. الغرض: قياس كم يضخّم التقسيم العشوائي الرقم،
لأن نفس التسجيل يدخل التدريب والاختبار. هذا يخص تصميم نموذج السياق (M4) لا نتيجة عنه.

المصدر: ESC-50، ترخيص CC BY-NC 3.0، وصف الملفات في data/register.csv (R02).
"""
import json, os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_esc50 as base

OUT = "analysis/results/esc50_split_comparison.json"
NPERM = 100
FOLDS = 5


def random_folds(y, k=FOLDS, seed=base.SEED):
    """طيات عشوائية على مستوى المقطع، متوازنة الصنف حتى لا تخرج طية بصنف واحد."""
    rng = np.random.default_rng(seed)
    folds = np.empty(len(y), dtype=int)
    for cls in (0, 1):
        idx = np.where(y == cls)[0]
        rng.shuffle(idx)
        for i, j in enumerate(idx):
            folds[j] = i % k
    return folds


def run(X, y, folds):
    pred = base.cross_validate(X, y, folds)
    return base.metrics(y, pred)


def null_dist(X, y, folds, nperm=NPERM):
    out = []
    for i in range(nperm):
        perm = np.random.default_rng(base.SEED + 100 + i).permutation(y)
        out.append(run(X, perm, folds)["balanced_accuracy"])
    return np.array(out)


def main():
    X, y, groups, failed = base.load()
    grouped = base.fold_split(groups, k=FOLDS, seed=base.SEED)
    rand = random_folds(y, k=FOLDS, seed=base.SEED)
    res = {
        "dataset": "ESC-50 dog/cat, CC BY-NC 3.0",
        "denominator_clips": int(len(y)),
        "unique_source_ids": int(len(set(groups))),
        "model": "same logistic regression and 15 spectral features as run_esc50.py",
        "seed": base.SEED,
        "failed_files": failed,
        "note": "the only difference between the two arms is the fold assignment",
        "arms": {},
    }
    for name, folds in (("grouped_by_source", grouped), ("random_clip_level", rand)):
        m = run(X, y, folds)
        nd = null_dist(X, y, folds)
        res["arms"][name] = {
            "balanced_accuracy": m["balanced_accuracy"],
            "macro_f1": m["macro_f1"],
            "confusion": m["confusion"],
            "null_permutation_mean": round(float(nd.mean()), 4),
            "null_permutation_sd": round(float(nd.std(ddof=1)), 4),
            "null_permutations": NPERM,
        }
    g = res["arms"]["grouped_by_source"]; r = res["arms"]["random_clip_level"]
    res["inflation_from_random_split"] = {
        "balanced_accuracy_diff": round(r["balanced_accuracy"] - g["balanced_accuracy"], 4),
        "macro_f1_diff": round(r["macro_f1"] - g["macro_f1"], 4),
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: res[k] for k in ("denominator_clips", "unique_source_ids")}, ensure_ascii=False))
    for k, v in res["arms"].items():
        print(k, json.dumps({kk: v[kk] for kk in ("balanced_accuracy", "macro_f1", "null_permutation_mean", "null_permutation_sd")}, ensure_ascii=False))
    print("inflation:", json.dumps(res["inflation_from_random_split"], ensure_ascii=False))


if __name__ == "__main__":
    main()
