p = 'analysis/describe_clips.py'
s = open(p, encoding='utf-8').read()

old = '''    # تردد أساسي تقديري: يُحسب فقط إذا وُجدت دورية واضحة في الإشارة
    xc = x - x.mean()
    ac = np.correlate(xc, xc, mode="full")[len(xc)-1:]
    ac = ac / (ac[0] + eps)
    lo = int(sr / 1000); hi = min(len(ac) - 1, int(sr / 60))
    periodicity = float(np.max(ac[lo:hi])) if hi > lo else 0.0'''
new = '''    # تردد أساسي تقديري: يُحسب فقط إذا وُجدت دورية واضحة في الإشارة.
    # نحسب الدورية على نافذة قصيرة (أقصر من 2 ثانية) وبطريقة FFT حتى لا يثقل الملف الطويل.
    seg = x[:min(len(x), int(2 * sr))]
    xc = seg - seg.mean()
    n = len(xc)
    nfft = 1 << int(np.ceil(np.log2(2 * n)))
    f = np.fft.rfft(xc, nfft)
    ac = np.fft.irfft(f * np.conj(f), nfft)[:n]
    ac = ac / (ac[0] + eps)
    lo = int(sr / 1000); hi = min(len(ac) - 1, int(sr / 60))
    periodicity = float(np.max(ac[lo:hi])) if hi > lo else 0.0'''

assert old in s
s = s.replace(old, new, 1)
open(p, 'w', encoding='utf-8').write(s)
print('patched periodicity to FFT on a 2s window')
