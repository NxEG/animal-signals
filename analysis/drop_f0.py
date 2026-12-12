p = 'analysis/describe_clips.py'
s = open(p, encoding='utf-8').read()

old_block = s[s.index('    # تردد أساسي تقديري'):s.index('    return {')]
new_block = '''    # قياس الدورية يُحسب كتشخيص فقط ولا يُستخدم لتقدير تردد أساسي:
    # جرّبناه على هذه الملفات وفشل في التمييز (الضابط الضجيجي سجل 0.97 مقابل 0.93 للزئير)،
    # لذلك لا يُنشر تردد أساسي تقديري لهذه المجموعة.
    seg = x[:min(len(x), int(2 * sr))]
    xc = seg - seg.mean()
    n = len(xc)
    nfft = 1 << int(np.ceil(np.log2(2 * n)))
    f = np.fft.rfft(xc, nfft)
    ac = np.fft.irfft(f * np.conj(f), nfft)[:n]
    ac = ac / (ac[0] + eps)
    lo = int(sr / 1000); hi = min(len(ac) - 1, int(sr / 60))
    periodicity = float(np.max(ac[lo:hi])) if hi > lo else 0.0
'''
s = s.replace(old_block, new_block)
s = s.replace('''        "est_f0_hz": (round(f0, 1) if f0 is not None else None),
        "periodicity": round(periodicity, 3),
        "f0_reliable": bool(reliable),''', '''        "periodicity_diagnostic": round(periodicity, 3),''')
s = s.replace('''    f0 = "—" if r["est_f0_hz"] is None else f'{r["est_f0_hz"]:6.1f}Hz'
    print(f'{r["file"]:38s} {r["seconds"]:6.2f}s  level={r["rms"]:.4f}  centroid={r["spectral_centroid_hz"]:6.0f}Hz  peak={r["peak_freq_hz"]:7.1f}Hz  f0~{f0}  periodicity={r["periodicity"]:.2f}')''',
'''    print(f'{r["file"]:38s} {r["seconds"]:6.2f}s  level={r["rms"]:.4f}  centroid={r["spectral_centroid_hz"]:6.0f}Hz  peak={r["peak_freq_hz"]:7.1f}Hz  periodicity_diag={r["periodicity_diagnostic"]:.2f}')''')
open(p, 'w', encoding='utf-8').write(s)
print('f0 removed, diagnostic kept')
