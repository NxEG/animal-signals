#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""اختبار مسار نموذج السياق على بيانات محاكاة، قبل وصول أي بيانات حقيقية.

الغرض: التأكد أن المسار (تقسيم مجمّع حسب الفرد + نموذج صفري) يكتشف أثر السياق عندما
يكون موجوداً، ولا يخترع أثراً عندما لا يكون موجوداً لكن لكل حيوان بصمة فردية.
هذه بيانات محاكاة بالكامل: لا حيوان، ولا تسجيل، ولا نتيجة عن سلوك حقيقي.

سيناريوهان:
  A) أثر سياق حقيقي + بصمة فردية.
  B) بصمة فردية فقط، بلا أثر سياق (يجب أن تكون النتيجة عند الصدفة).
"""
import json, os
import numpy as np

OUT = "analysis/results/context_harness.json"
SEED = 20261213
N_ANIMALS = 12
N_PER_ANIMAL_CONTEXT = 6      # 6 نداءات لكل حيوان في كل سياق
N_CONTEXTS = 3
N_FEATURES = 8
EFFECT = 1.2                  # حجم أثر السياق بالانحرافات المعيارية
INDIV_SD = 1.5                # تشتت البصمة الفردية
FOLDS = 6
NPERM = 200


def softmax(z):
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def fit_predict(Xtr, ytr, Xte, classes, iters=800, lr=0.5, l2=1e-3):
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
    assign = {g: i % folds for i, g in enumerate(uniq)}
    return np.array([assign[g] for g in groups])


def bal(ytrue, ypred, classes):
    return float(np.mean([float((ypred[ytrue == c] == c).mean()) for c in classes if (ytrue == c).sum()]))


def make(context_effect):
    rng = np.random.default_rng(SEED)
    ind = np.repeat(np.arange(N_ANIMALS), N_PER_ANIMAL_CONTEXT * N_CONTEXTS)
    ctx = np.tile(np.repeat(np.arange(N_CONTEXTS), N_PER_ANIMAL_CONTEXT), N_ANIMALS)
    indiv = rng.normal(0, INDIV_SD, size=(N_ANIMALS, N_FEATURES))
    X = indiv[ind] + rng.normal(0, 1, size=(len(ind), N_FEATURES))
    if context_effect:
        means = rng.normal(0, EFFECT, size=(N_CONTEXTS, N_FEATURES))
        X = X + means[ctx]
    return X, ctx, ind


def evaluate(X, y, groups, classes):
    folds = fold_ids(groups, FOLDS, SEED)
    pred = np.empty(len(y), dtype=object)
    for k in range(FOLDS):
        te = folds == k; tr = ~te
        pred[te] = fit_predict(X[tr], y[tr], X[te], classes)
    m = np.array([p is not None for p in pred])
    ba = bal(y[m], pred[m], classes)
    nulls = []
    for i in range(NPERM):
        perm = np.random.default_rng(SEED + i + 1).permutation(y)
        p2 = np.empty(len(perm), dtype=object)
        for k in range(FOLDS):
            te = folds == k; tr = ~te
            p2[te] = fit_predict(X[tr], perm[tr], X[te], classes)
        nulls.append(bal(perm[m], p2[m], classes))
    nulls = np.array(nulls)
    return round(ba, 4), round(float(nulls.mean()), 4), round(float(nulls.std(ddof=1)), 4)


def main():
    classes = list(range(N_CONTEXTS))
    out = {
        "what": "simulated data only - no animal, no recording, no behavioural result",
        "design": {"n_animals": N_ANIMALS, "n_contexts": N_CONTEXTS,
                   "calls_per_animal_per_context": N_PER_ANIMAL_CONTEXT,
                   "n_features": N_FEATURES, "context_effect_sd": EFFECT,
                   "individual_sd": INDIV_SD, "folds": FOLDS,
                   "grouped_by": "animal", "seed": SEED, "null_permutations": NPERM},
        "scenarios": {},
    }
    for tag, eff in (("A_context_plus_identity", True), ("B_identity_only", False)):
        X, y, g = make(eff)
        ba, nm, nsd = evaluate(X, y, g, classes)
        out["scenarios"][tag] = {"n_calls": int(len(y)), "balanced_accuracy": ba,
                                 "null_permutation_mean": nm, "null_permutation_sd": nsd}
    out["pass"] = {
        "A_above_null": out["scenarios"]["A_context_plus_identity"]["balanced_accuracy"] >
                        out["scenarios"]["A_context_plus_identity"]["null_permutation_mean"] + 3 * out["scenarios"]["A_context_plus_identity"]["null_permutation_sd"],
        "B_at_chance": abs(out["scenarios"]["B_identity_only"]["balanced_accuracy"] -
                           out["scenarios"]["B_identity_only"]["null_permutation_mean"]) <= 3 * out["scenarios"]["B_identity_only"]["null_permutation_sd"],
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(out["scenarios"], ensure_ascii=False))
    print("pass:", json.dumps(out["pass"], ensure_ascii=False))


if __name__ == "__main__":
    main()
