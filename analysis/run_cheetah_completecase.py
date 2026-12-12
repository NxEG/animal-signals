#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""مقارنة مجموعات الميزات على نفس الحالة الكاملة للتردد الأساسي.

الغرض: اختبار قيمة أعمدة f0 اختباراً نظيفاً بلا تعويض. القيد الذي يجب أن يُقرأ مع النتيجة:
الحالة الكاملة (118 نداءً من 194، أي 60.8%) تُسقط ثلاثة أنواع نداء بالكامل
(chirr 11، hiss 43، purr 22)، فيصير المقام 4 أصناف لا 7. لذلك المقارنة صحيحة داخل
هذه المجموعة الفرعية فقط، ولا تُقارن بالرقم الرئيسي على 194 نداءً.

المصدر: S1 Table من Smirnova وزملائها (PLOS ONE 2016، CC BY 4.0)، figshare 3915636.
نفس التقسيم لكل المجموعات: 5 طيات مجمّعة حسب الفرد، نفس البذرة، نفس تعيين الطيات.
"""
import json, os, urllib.request
import numpy as np
import xlrd

OUT = "analysis/results/cheetah_completecase.json"
CACHE = os.environ.get("CHEETAH_DIR", "/tmp/cheetah")
URL = "https://ndownloader.figshare.com/files/6129624"
SEED = 20261213
NPERM = 200
FOLDS = 5
F0 = ["f0beg", "f0end", "f0max", "f0min"]
SETS = {
    "core5": ["duration", "fpeak", "q25", "q50", "q75"],
    "f0only": F0,
    "core5_plus_f0": ["duration", "fpeak", "q25", "q50", "q75"] + F0,
}


def load():
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, "S1_Table.XLS")
    if not os.path.exists(path):
        urllib.request.urlretrieve(URL, path)
    sh = xlrd.open_workbook(path).sheet_by_index(0)
    hdr = [str(c.value).strip() for c in sh.row(0)]
    ix = {h: i for i, h in enumerate(hdr)}
    rows = []
    for r in range(1, sh.nrows):
        row = sh.row(r)
        lab = str(row[ix["call type"]].value).strip().lower()
        ind = str(row[ix["ind"]].value).strip()
        if not lab or not ind:
            continue
        rec = {"label": lab, "ind": ind}
        for f in ["duration", "fpeak", "q25", "q50", "q75"] + F0:
            v = row[ix[f]].value
            rec[f] = float(v) if isinstance(v, (int, float)) and v != "" else None
        rows.append(rec)
    return rows


def softmax(z):
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def fit_predict(Xtr, ytr, Xte, classes, iters=600, lr=0.5, l2=1e-3):
    mu, sd = Xtr.mean(0), Xtr.std(0) + 1e-12
    Xtr = (Xtr - mu) / sd; Xte = (Xte - mu) / sd
    n, d = Xtr.shape; k = len(classes)
    idx = {c: i for i, c in enumerate(classes)}
    Y = np.zeros((n, k))
    for i, lab in enumerate(ytr):
        Y[i, idx[lab]] = 1.0
    W = np.zeros((d, k)); b = np.zeros(k)
    for _ in range(iters):
        P = softmax(Xtr @ W + b)
        W -= lr * (Xtr.T @ (P - Y) / n + l2 * W)
        b -= lr * (P - Y).mean(0)
    P = softmax(Xte @ W + b)
    return [classes[i] for i in P.argmax(1)]


def fold_ids(groups, folds, seed):
    rng = np.random.default_rng(seed)
    uniq = np.array(sorted(set(groups))); rng.shuffle(uniq)
    assign = {ind: i % folds for i, ind in enumerate(uniq)}
    return np.array([assign[g] for g in groups])


def bal(ytrue, ypred, classes):
    recs = [float((ypred[ytrue == c] == c).mean()) for c in classes if (ytrue == c).sum()]
    return float(np.mean(recs))


def macro_f1(ytrue, ypred, classes):
    out = []
    for c in classes:
        tp = int(((ypred == c) & (ytrue == c)).sum()); fp = int(((ypred == c) & (ytrue != c)).sum())
        fn = int(((ypred != c) & (ytrue == c)).sum())
        if tp + fp + fn == 0:
            continue
        p = tp / (tp + fp) if tp + fp else 0.0; r = tp / (tp + fn) if tp + fn else 0.0
        out.append(0.0 if p + r == 0 else 2 * p * r / (p + r))
    return float(np.mean(out))


def cv(X, y, groups, classes, folds_arr):
    pred = np.empty(len(y), dtype=object)
    for k in range(FOLDS):
        te = folds_arr == k; tr = ~te
        if te.sum() == 0 or len(set(y[tr])) < 2:
            continue
        pred[te] = fit_predict(X[tr], y[tr], X[te], classes)
    m = np.array([p is not None for p in pred])
    return pred[m], y[m]


def main():
    rows = load()
    sub = [r for r in rows if all(r[f] is not None for f in F0)]
    classes = sorted({r["label"] for r in sub})
    y = np.array([r["label"] for r in sub]); g = np.array([r["ind"] for r in sub])
    folds_arr = fold_ids(g, FOLDS, SEED)          # نفس التعيين لكل مجموعات الميزات
    res = {
        "subset": "complete cases for f0 (no imputation)",
        "n_calls_full": len(rows), "n_calls_subset": len(sub),
        "coverage": round(len(sub) / len(rows), 4),
        "classes_subset": classes,
        "dropped_by_type": {t: sum(1 for r in rows if r["label"] == t) - sum(1 for r in sub if r["label"] == t)
                            for t in sorted({r["label"] for r in rows})},
        "individuals": len(set(g)), "folds": FOLDS, "grouped_by": "individual",
        "seed": SEED, "null_permutations": NPERM,
        "variants": {},
    }
    for tag, feats in SETS.items():
        X = np.array([[r[f] for f in feats] for r in sub], dtype=float)
        pred, truth = cv(X, y, g, classes, folds_arr)
        ba = bal(truth, pred, classes); f1 = macro_f1(truth, pred, classes)
        nulls = []
        for i in range(NPERM):
            perm = np.random.default_rng(SEED + i + 1).permutation(y)
            p2, t2 = cv(X, perm, g, classes, folds_arr)
            nulls.append(bal(t2, p2, classes))
        nulls = np.array(nulls)
        support = {c: int((y == c).sum()) for c in classes}
        maj = max(classes, key=lambda c: support[c])
        res["variants"][tag] = {
            "features": feats, "n_features": len(feats),
            "balanced_accuracy": round(ba, 4), "macro_f1": round(f1, 4),
            "null_majority_balanced_accuracy": round(bal(y, np.array([maj] * len(y)), classes), 4),
            "null_permutation_mean": round(float(nulls.mean()), 4),
            "null_permutation_sd": round(float(nulls.std(ddof=1)), 4),
            "support": support,
        }
    res["caveats"] = [
        "المجموعة الفرعية تُسقط chirr وhiss وpurr بالكامل، فالمقام 4 أصناف لا 7؛ لا تُقارن هذه الأرقام بالرقم الرئيسي.",
        "اختيار الحالة الكاملة قد يحيّز النتيجة، لأن غياب f0 مرتبط بنوع النداء نفسه.",
        "نفس تعيين الطيات استُخدم لكل مجموعات الميزات، فلا فرق من التقسيم.",
        "نوع النداء ليس سياقاً سلوكياً.",
    ]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: res[k] for k in ("n_calls_full", "n_calls_subset", "coverage", "classes_subset", "dropped_by_type")}, ensure_ascii=False))
    for tag, v in res["variants"].items():
        print(tag, json.dumps({k: v[k] for k in ("n_features", "balanced_accuracy", "macro_f1", "null_majority_balanced_accuracy", "null_permutation_mean", "null_permutation_sd", "support")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
