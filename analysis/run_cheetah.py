#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""تصنيف نوع النداء في الفهد، بتقسيم حسب الفرد ونموذج صفري.

المصدر: البيانات الإضافية لورقة Smirnova وزملائها (PLOS ONE 2016)، ملف S1 Table،
figshare 3915636، ترخيص CC BY 4.0. الملف يُنزَّل من figshare بمعرّفه ولا يُرفع للمستودع.

ما يتنبأ به النموذج: نوع النداء (7 أنواع) من 10 قياسات صوتية أخذتها الورقة نفسها.
ليس سياقاً سلوكياً، وليس معنى. الميزات ليست من معالجة صوتية قمت بها أنا.

التقسيم: 5 طيات مجمّعة حسب الفرد (13 فرداً)، فكل فرد في طية واحدة فقط.
النموذج الصفري: (أ) صنف الأغلبية، (ب) خلط التسميات 200 مرة بنفس التقسيم.
"""
import csv, json, os, urllib.request
import numpy as np
import xlrd

OUT = "analysis/results/cheetah_calltype.json"
CACHE = os.environ.get("CHEETAH_DIR", "/tmp/cheetah")
URL = "https://ndownloader.figshare.com/files/6129624"   # S1 Table.XLS
SEED = 20261213
FEATS = ["duration", "fpeak", "q25", "q50", "q75", "f0beg", "f0end", "f0max", "f0min", "pulse_rate"]
# مجموعتان: core5 فيها القياسات شبه الكاملة، full10 فيها كل ما في الجدول مع تعويض كثير
FEATSETS = {"core5": ["duration", "fpeak", "q25", "q50", "q75"], "full10": FEATS}
NPERM = 200
FOLDS = 5


def load(feats):
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, "S1_Table.XLS")
    if not os.path.exists(path):
        urllib.request.urlretrieve(URL, path)
    sh = xlrd.open_workbook(path).sheet_by_index(0)
    hdr = [str(c.value).strip() for c in sh.row(0)]
    ix = {h: i for i, h in enumerate(hdr)}
    X, y, g, skipped = [], [], [], 0
    for r in range(1, sh.nrows):
        row = sh.row(r)
        label = str(row[ix["call type"]].value).strip().lower()
        ind = str(row[ix["ind"]].value).strip()
        vals = []
        for f in feats:
            v = row[ix[f]].value
            vals.append(float(v) if isinstance(v, (int, float)) and v != "" else np.nan)
        if not label or not ind or all(np.isnan(vals)):
            skipped += 1
            continue
        X.append(vals); y.append(label); g.append(ind)
    X = np.array(X, dtype=float); y = np.array(y); g = np.array(g)
    # تعويض القيم الناقصة بوسيط العمود، ويُسجَّل عددها
    n_missing = int(np.isnan(X).sum())
    med = np.nanmedian(X, axis=0)
    inds = np.where(np.isnan(X))
    X[inds] = np.take(med, inds[1])
    return X, y, g, n_missing, skipped, hdr


def softmax(z):
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def fit_predict(Xtr, ytr, Xte, classes, iters=600, lr=0.5, l2=1e-3):
    mu, sd = Xtr.mean(0), Xtr.std(0) + 1e-12
    Xtr = (Xtr - mu) / sd; Xte = (Xte - mu) / sd
    n, d = Xtr.shape; k = len(classes)
    Y = np.zeros((n, k))
    idx = {c: i for i, c in enumerate(classes)}
    for i, lab in enumerate(ytr):
        Y[i, idx[lab]] = 1.0
    W = np.zeros((d, k)); b = np.zeros(k)
    for _ in range(iters):
        P = softmax(Xtr @ W + b)
        gradW = Xtr.T @ (P - Y) / n + l2 * W
        gradb = (P - Y).mean(0)
        W -= lr * gradW; b -= lr * gradb
    P = softmax(Xte @ W + b)
    return [classes[i] for i in P.argmax(1)]


def fold_ids(groups, folds, rng):
    uniq = np.array(sorted(set(groups)))
    rng.shuffle(uniq)
    assign = {ind: i % folds for i, ind in enumerate(uniq)}
    return np.array([assign[x] for x in groups])


def balanced_acc(ytrue, ypred, classes):
    recs = []
    for c in classes:
        m = ytrue == c
        if m.sum():
            recs.append(float((ypred[m] == c).mean()))
    return float(np.mean(recs))


def macro_f1(ytrue, ypred, classes):
    f1s = []
    for c in classes:
        tp = int(((ypred == c) & (ytrue == c)).sum())
        fp = int(((ypred == c) & (ytrue != c)).sum())
        fn = int(((ypred != c) & (ytrue == c)).sum())
        if tp + fp + fn == 0:
            continue
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1s.append(0.0 if prec + rec == 0 else 2 * prec * rec / (prec + rec))
    return float(np.mean(f1s))


def cross_val(X, y, groups, classes, rng, folds=FOLDS):
    f = fold_ids(groups, folds, rng)
    pred = np.empty(len(y), dtype=object)
    for k in range(folds):
        te = f == k; tr = ~te
        if te.sum() == 0 or len(set(y[tr])) < 2:
            continue
        pred[te] = fit_predict(X[tr], y[tr], X[te], classes)
    mask = np.array([p is not None for p in pred])
    return pred[mask], y[mask]


def run(feats, tag):
    X, y, g, n_missing, skipped, hdr = load(feats)
    classes = sorted(set(y))
    rng = np.random.default_rng(SEED)
    pred, truth = cross_val(X, y, g, classes, np.random.default_rng(SEED))
    ba = balanced_acc(truth, pred, classes)
    f1 = macro_f1(truth, pred, classes)
    conf = {c: {c2: int(((truth == c) & (pred == c2)).sum()) for c2 in classes} for c in classes}
    support = {c: int((y == c).sum()) for c in classes}
    maj = max(classes, key=lambda c: support[c])
    ba_major = balanced_acc(y, np.array([maj] * len(y)), classes)
    nulls = []
    for i in range(NPERM):
        perm = np.random.default_rng(SEED + i + 1).permutation(y)
        p2, t2 = cross_val(X, perm, g, classes, np.random.default_rng(SEED + 1000 + i))
        nulls.append(balanced_acc(t2, p2, classes))
    nulls = np.array(nulls)
    res = {
        "variant": tag,
        "source": "Smirnova et al. 2016 PLOS ONE, S1 Table (figshare 3915636, CC BY 4.0)",
        "target": "call type (7 classes) - NOT behavioural context",
        "n_calls": int(len(y)), "n_individuals": int(len(set(g))), "n_features": len(feats),
        "features": feats, "classes": classes, "support": support,
        "missing_cells_imputed": n_missing, "rows_skipped": skipped,
        "folds": FOLDS, "grouped_by": "individual", "seed": SEED,
        "balanced_accuracy": round(ba, 4), "macro_f1": round(f1, 4),
        "null_majority_balanced_accuracy": round(ba_major, 4),
        "null_permutation_mean": round(float(nulls.mean()), 4),
        "null_permutation_sd": round(float(nulls.std(ddof=1)), 4),
        "null_permutations": NPERM,
        "confusion": conf,
        "caveats": [
            "الميزات قياسات أخذتها الورقة نفسها، لا معالجة صوتية مستقلة.",
            "نوع النداء ليس سياقاً سلوكياً؛ هذا لا يغلق مهمة نموذج السياق.",
            "الطيات مجمّعة حسب الفرد، فلا يظهر الفرد في التدريب والاختبار معاً.",
            "7 أصناف و194 نداءً؛ chirp فيه 6 نداءات فقط.",
        ],
    }
    return res


def main():
    out = {tag: run(feats, tag) for tag, feats in FEATSETS.items()}
    out["_note"] = "كل نتيجة لمجموعة ميزات مختلفة؛ core5 هي المعتمدة لأن تعويض القيم الناقص فيها 3%، وfull10 فيها pulse_rate ناقص في 128 من 194 نداءً."
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for tag in FEATSETS:
        r = out[tag]
        print(tag, json.dumps({k: r[k] for k in ("n_features", "balanced_accuracy", "macro_f1",
                                                 "null_majority_balanced_accuracy", "null_permutation_mean",
                                                 "null_permutation_sd", "missing_cells_imputed")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
