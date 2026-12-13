#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""مسار نموذج السياق كما كُتب مسبقاً في docs/04-ml-plan.md، مع قاعدة توقف إلزامية.

الاستخدام: python3 analysis/run_context_model.py analysis/manifests/NAME.csv
الملف المطلوب أعمدة: file, context, individual, license.
إن لم تتحقق شروط التشغيل، لا يُنتج السكربت أي رقم: يكتب رفضاً بأسبابه ويخرج برمز 2.
"""
import csv, json, os, sys
import numpy as np

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "analysis"))
import run_esc50 as feat

MIN_INDIVIDUALS = 6
MIN_PER_CONTEXT_PER_INDIVIDUAL = 10
MIN_CONTEXTS = 2
FOLDS = 5
NPERM = 200
SEED = 20261213


def read_manifest(path):
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        need = {"file", "context", "individual", "license"}
        missing = need - set(reader.fieldnames or [])
        if missing:
            return None, [f"أعمدة ناقصة في الملف: {', '.join(sorted(missing))}"]
        rows = list(reader)
    if not rows:
        return None, ["قائمة التسجيلات فارغة"]
    for row in rows:
        for key in need:
            row[key] = (row.get(key) or "").strip()
    unknown = {"", "unknown", "none", "n/a", "na", "?"}
    bad_identity = sum(r["individual"].casefold() in unknown or
                       r["individual"].casefold().startswith("unknown_") for r in rows)
    bad_context = sum(r["context"].casefold() in unknown | {"noise_control"}
                      for r in rows)
    bad_license = sum(not r["license"] for r in rows)
    paths = [os.path.realpath(os.path.join(BASE, r["file"])) for r in rows if r["file"]]
    errors = []
    if bad_identity:
        errors.append(f"{bad_identity} صف بلا معرّف فرد موثق")
    if bad_context:
        errors.append(f"{bad_context} صف بلا سياق سلوكي موثق أو فيه ضابط ضجيج")
    if bad_license:
        errors.append(f"{bad_license} صف بلا بيان لترخيص الصوت")
    if len(paths) != len(rows) or len(set(paths)) != len(paths):
        errors.append("مسار تسجيل فارغ أو مكرر")
    return (None, errors) if errors else (rows, [])


def stopping_rule(rows):
    reasons = []
    inds = {r["individual"].strip() for r in rows}
    ctxs = {r["context"].strip() for r in rows}
    if len(ctxs) < MIN_CONTEXTS:
        reasons.append(f"عدد السياقات {len(ctxs)} أقل من {MIN_CONTEXTS}")
    if len(inds) < MIN_INDIVIDUALS:
        reasons.append(f"عدد الأفراد {len(inds)} أقل من {MIN_INDIVIDUALS}")
    counts = {}
    for r in rows:
        counts.setdefault(r["individual"].strip(), {}).setdefault(r["context"].strip(), 0)
        counts[r["individual"].strip()][r["context"].strip()] += 1
    thin = []
    for ind, per in counts.items():
        for ctx in ctxs:
            if per.get(ctx, 0) < MIN_PER_CONTEXT_PER_INDIVIDUAL:
                thin.append([ind, ctx, per.get(ctx, 0)])
    if thin:
        reasons.append(f"{len(thin)} زوج (فرد، سياق) فيه أقل من {MIN_PER_CONTEXT_PER_INDIVIDUAL} نداءً")
    return reasons, {"n_rows": len(rows), "n_individuals": len(inds), "n_contexts": len(ctxs),
                     "per_individual_context_counts": counts}


def folds_by_individual(groups, k=FOLDS, seed=SEED):
    uniq = sorted(set(groups))
    rng = np.random.default_rng(seed)
    rng.shuffle(uniq)
    assign = {g: i % k for i, g in enumerate(uniq)}
    return np.array([assign[g] for g in groups])


def _cv(X, y, folds, classes):
    pred = np.empty(len(y), dtype=object)
    for k in range(FOLDS):
        te = folds == k; tr = ~te
        if te.sum() == 0 or len(set(y[tr])) < 2:
            continue
        Xtr, Xte = feat.standardize(X[tr], X[te])
        sc = np.zeros((int(te.sum()), len(classes)))
        for ci, c in enumerate(classes):
            w, b = feat.train_logreg(Xtr, (y[tr] == c).astype(int))
            sc[:, ci] = 1 / (1 + np.exp(-(Xte @ w + b)))
        pred[te] = [classes[i] for i in sc.argmax(1)]
    m = np.array([p is not None for p in pred])
    return pred[m], y[m]


def balanced(y, p, classes):
    rec = [float((p[y == c] == c).mean()) for c in classes if (y == c).sum()]
    return float(np.mean(rec)) if rec else 0.0


def run_model(rows, out_path):
    X, y, g = [], [], []
    for r in rows:
        x, sr = feat.read_wav(os.path.join(BASE, r["file"]))
        X.append(feat.features(x, sr)); y.append(r["context"].strip()); g.append(r["individual"].strip())
    X = np.array(X); y = np.array(y); g = np.array(g)
    classes = sorted(set(y)); folds = folds_by_individual(g)
    p, t = _cv(X, y, folds, classes)
    ba = balanced(t, p, classes)
    nulls = []
    for i in range(NPERM):
        perm = np.random.default_rng(SEED + 100 + i).permutation(y)
        p2, t2 = _cv(X, perm, folds, classes)
        nulls.append(balanced(t2, p2, classes))
    nulls = np.array(nulls)
    # An exploratory cross-validation threshold is not a separate holdout.
    threshold_met = bool(ba >= nulls.mean() + 3 * nulls.std(ddof=1))
    res = {"n_calls": int(len(y)), "n_individuals": int(len(set(g))), "classes": classes,
           "folds": FOLDS, "grouped_by": "individual", "seed": SEED, "null_permutations": NPERM,
           "balanced_accuracy": round(ba, 4), "null_mean": round(float(nulls.mean()), 4),
           "null_sd": round(float(nulls.std(ddof=1)), 4), "exploratory_threshold_met": threshold_met,
           "decision": "not_confirmed_no_separate_holdout",
           "note": "تشغيل استكشافي؛ لا تحقق على مجموعة أفراد محجوزة مستقلة"}
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    json.dump(res, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False))
    return 0


def main():
    if len(sys.argv) < 2:
        print("الاستخدام: run_context_model.py <manifest.csv>")
        return 1
    path = sys.argv[1]
    rows, errs = read_manifest(path)
    out = os.path.join(BASE, "analysis", "results", "context_model_refusal.json")
    if errs:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        json.dump({"manifest": path, "refused": True, "reasons": errs},
                  open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("رفض التشغيل:", "; ".join(errs))
        return 2
    reasons, coverage = stopping_rule(rows)
    if reasons:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        json.dump({"manifest": path, "refused": True, "reasons": reasons, "coverage": coverage,
                   "rule": {"min_individuals": MIN_INDIVIDUALS,
                            "min_per_context_per_individual": MIN_PER_CONTEXT_PER_INDIVIDUAL,
                            "min_contexts": MIN_CONTEXTS}},
                  open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("رفض التشغيل:")
        for r in reasons:
            print(" -", r)
        return 2
    return run_model(rows, os.path.join(BASE, "analysis", "results", "context_model.json"))


if __name__ == "__main__":
    sys.exit(main())
