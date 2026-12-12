#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""تصنيف كلب/قطة على ESC-50 بميزات طيفية بسيطة.

المقام: كل مقاطع الصنفين في ESC-50 (40 كلب + 40 قطة).
التقسيم: خمس طيات مجمّعة حسب معرّف المصدر (عمود src_file = رقم تسجيل فري ساوند)،
حتى لا يدخل نفس التسجيل في التدريب والاختبار.
ما يتنبأ به النموذج: كلب أو قطة فقط. لا سياق ولا نية ولا معنى.
"""
import csv, json, os, wave
import numpy as np

ROOT = os.environ.get("ESC50_ROOT", "/tmp/esc50/ESC-50-master")
SEED = 20261212


def read_wav(path):
    with wave.open(path, "rb") as w:
        n, sr, ch, sw = w.getnframes(), w.getframerate(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(n)
    if sw != 2:
        raise ValueError("expected 16-bit PCM: " + path)
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    return x, sr


def features(x, sr):
    eps = 1e-12
    rms = float(np.sqrt(np.mean(x ** 2)) + eps)
    zcr = float(np.mean(np.abs(np.diff(np.sign(x))) > 0))
    win = 1024
    if len(x) < win:
        x = np.pad(x, (0, win - len(x)))
    frames = np.lib.stride_tricks.sliding_window_view(x, win)[::win]
    spec = np.abs(np.fft.rfft(frames * np.hanning(win), axis=1)) + eps
    freqs = np.fft.rfftfreq(win, 1.0 / sr)
    mag = spec.mean(axis=0)
    centroid = float((freqs * mag).sum() / mag.sum())
    cum = np.cumsum(mag) / mag.sum()
    rolloff = float(freqs[np.searchsorted(cum, 0.85)])
    peak = float(freqs[int(np.argmax(mag))])
    flatness = float(np.exp(np.mean(np.log(mag))) / np.mean(mag))
    bands = [float(np.log(b.sum() + eps)) for b in np.array_split(mag, 8)]
    half = len(x) // 2
    e1 = float(np.sum(x[:half] ** 2) + eps)
    e2 = float(np.sum(x[half:] ** 2) + eps)
    return [rms, zcr, centroid, rolloff, peak, flatness] + bands + [float(np.log(e1 / e2))]


def load():
    meta = os.path.join(ROOT, "meta", "esc50.csv")
    rows = [r for r in csv.DictReader(open(meta, encoding="utf-8")) if r["category"] in ("dog", "cat")]
    X, y, groups, failed = [], [], [], []
    for r in rows:
        path = os.path.join(ROOT, "audio", r["filename"])
        if not os.path.exists(path):
            failed.append(r["filename"])
            continue
        x, sr = read_wav(path)
        X.append(features(x, sr))
        y.append(1 if r["category"] == "dog" else 0)
        groups.append(r["src_file"])
    return np.array(X), np.array(y), np.array(groups), failed


def standardize(Xtr, Xte):
    mu, sd = Xtr.mean(0), Xtr.std(0) + 1e-9
    return (Xtr - mu) / sd, (Xte - mu) / sd


def train_logreg(X, y, epochs=800, lr=0.1, l2=1e-3):
    w = np.zeros(X.shape[1])
    b = 0.0
    for _ in range(epochs):
        p = 1 / (1 + np.exp(-(X @ w + b)))
        g = p - y
        w -= lr * (X.T @ g / len(y) + l2 * w)
        b -= lr * g.mean()
    return w, b


def predict(X, w, b):
    return ((1 / (1 + np.exp(-(X @ w + b)))) >= 0.5).astype(int)


def fold_split(groups, k=5, seed=SEED):
    uniq = sorted(set(groups))
    rng = np.random.default_rng(seed)
    rng.shuffle(uniq)
    assign = {g: i % k for i, g in enumerate(uniq)}
    return np.array([assign[g] for g in groups])


def metrics(y, p):
    tp = int(np.sum((p == 1) & (y == 1)))
    tn = int(np.sum((p == 0) & (y == 0)))
    fp = int(np.sum((p == 1) & (y == 0)))
    fn = int(np.sum((p == 0) & (y == 1)))
    rec_pos = tp / max(1, tp + fn)
    rec_neg = tn / max(1, tn + fp)
    prec_pos = tp / max(1, tp + fp)
    prec_neg = tn / max(1, tn + fn)
    f1_pos = 2 * prec_pos * rec_pos / max(1e-9, prec_pos + rec_pos)
    f1_neg = 2 * prec_neg * rec_neg / max(1e-9, prec_neg + rec_neg)
    return {
        "accuracy": round((tp + tn) / len(y), 4),
        "balanced_accuracy": round((rec_pos + rec_neg) / 2, 4),
        "macro_f1": round((f1_pos + f1_neg) / 2, 4),
        "confusion": {"tp_dog": tp, "fn_dog": fn, "tn_cat": tn, "fp_cat": fp},
    }


def cross_validate(X, y, folds):
    preds = np.zeros(len(y), dtype=int)
    for f in sorted(set(folds)):
        tr, te = folds != f, folds == f
        Xtr, Xte = standardize(X[tr], X[te])
        w, b = train_logreg(Xtr, y[tr])
        preds[te] = predict(Xte, w, b)
    return preds


def main():
    X, y, groups, failed = load()
    folds = fold_split(groups)
    preds = cross_validate(X, y, folds)
    res = metrics(y, preds)
    rng = np.random.default_rng(SEED)
    null = [metrics(ysh, cross_validate(X, ysh, folds))["accuracy"]
            for ysh in (rng.permutation(y) for _ in range(50))]
    out = {
        "dataset": "ESC-50 (CC BY-NC 3.0), categories dog and cat",
        "denominator_clips": int(len(y)),
        "dog_clips": int(y.sum()),
        "cat_clips": int((y == 0).sum()),
        "unique_source_ids": int(len(set(groups))),
        "split": "5 folds grouped by Freesound src_file id; no source appears in both train and test",
        "predicted": "binary species class only (dog vs cat)",
        "model": "logistic regression on 15 hand-built spectral features",
        "result": res,
        "null_model_accuracy_mean": round(float(np.mean(null)), 4),
        "null_model_accuracy_sd": round(float(np.std(null)), 4),
        "failed_files": failed,
        "limits": "species-level discrimination only; says nothing about meaning, context or intent inside a species",
        "seed": SEED,
    }
    print(json.dumps(out, ensure_ascii=False, indent=1))
    os.makedirs("analysis/results", exist_ok=True)
    json.dump(out, open("analysis/results/esc50_dog_cat.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
