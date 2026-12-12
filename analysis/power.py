#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""حساب حجم العينة المطلوب لاختبار ذي حدين على نسبة نجاح، بمحاكاة دقيقة (binomial exact)."""
import numpy as np
from math import comb

def power(n, p_true, p0=0.5, alpha=0.05):
    # منطقة الرفض: نتيجة أعلى من الحد الحرج للنسبة p0
    # نبحث أصغر k بحيث P(X>=k | p0) <= alpha
    tail = 0.0
    k = n
    for i in range(n, -1, -1):
        tail += comb(n, i) * p0**i * (1-p0)**(n-i)
        if tail > alpha:
            k = i + 1
            break
    # القدرة: احتمال أن تصل النتيجة إلى k أو أكثر تحت p_true
    pw = 0.0
    for i in range(k, n+1):
        pw += comb(n, i) * p_true**i * (1-p_true)**(n-i)
    return pw, k

for p_true in (0.70, 0.75, 0.80):
    for n in range(6, 41, 2):
        pw, k = power(n, p_true)
        if pw >= 0.80:
            print(f"p_true={p_true}: n={n} trials, critical k={k}, power={pw:.3f}")
            break

# مقارنة مجموعتين: رمش بطيء مقابل وجه محايد، نسبتان 0.75 و0.40
def power_two(n_per, p1=0.75, p2=0.40, alpha=0.05, sims=20000, seed=7):
    rng = np.random.default_rng(seed)
    hits = 0
    for _ in range(sims):
        a = rng.binomial(n_per, p1); b = rng.binomial(n_per, p2)
        pa, pb = a/n_per, b/n_per
        p = (a+b)/(2*n_per)
        se = np.sqrt(p*(1-p)*(2/n_per))
        if se > 0 and (pa-pb)/se > 1.645:
            hits += 1
    return hits/sims

for n in (8, 10, 12, 15, 20):
    print(f"two-proportion n per group={n}: power={power_two(n):.3f}")
