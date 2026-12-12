p = 'build.py'
s = open(p, encoding='utf-8').read()

# load clip description results
s = s.replace('results = json.load(open(RES, encoding="utf-8")) if os.path.exists(RES) else None',
'''results = json.load(open(RES, encoding="utf-8")) if os.path.exists(RES) else None
CLIPS = os.path.join(BASE, "analysis", "results", "clip_description.json")
clips = json.load(open(CLIPS, encoding="utf-8")) if os.path.exists(CLIPS) else []''', 1)

fn = '''
def clips_block():
    if not clips:
        return ""
    out = ['<table class="tbl"><thead><tr><th>الملف</th><th>المدة</th><th>الطاقة (RMS)</th><th>مركز الطيف</th><th>تردد الذروة</th><th>تردد أساسي تقديري</th></tr></thead><tbody>']
    for c in clips:
        out.append(
            f'<tr><td class="mono">{esc(c["file"])}</td><td>{c["seconds"]} ث</td>'
            f'<td><span dir="ltr" class="ltrnum">{c["rms"]:.4f}</span></td>'
            f'<td>{int(c["spectral_centroid_hz"])} هرتز</td>'
            f'<td>{c["peak_freq_hz"]} هرتز</td>'
            f'<td>{c["est_f0_hz"]} هرتز</td></tr>'
        )
    out.append('</tbody></table>')
    out.append('<div class="note" style="margin-top:14px">هذه الأرقام وصفية فقط: الملفات من مسجّلات ومسافات وأجهزة مختلفة، ولم تُطبَّع، فلا تصلح للمقارنة كدليل. قيمتها أن المسار يحسبها بنفسه من الصوت المرخّص، ويمكن لأي قارئ إعادة تشغيل السكربت والحصول على الأرقام نفسها.</div>')
    return "\\n".join(out)

'''
s = s.replace('def evidence_table():', fn.lstrip('\n') + 'def evidence_table():', 1)

anchor = '''  <h2><span class="n">07</span>نتائج التحليل الآلي</h2>'''
new = '''  <h2><span class="n">07</span>نتائج التحليل الآلي</h2>'''
assert anchor in s

# append clips block after results block inside the same section
s = s.replace('  {results_block()}\n</section>', '  {results_block()}\n  <h2 style="margin-top:26px;font-size:19px">قياس وصفي لكل مقطع في سجل الوسائط</h2>\n  <p class="lead">مدة، طاقة، مركز طيف، تردد ذروة، وتردد أساسي تقديري، محسوبة من الملفات نفسها.</p>\n  {clips_block()}\n</section>', 1)

open(p, 'w', encoding='utf-8').write(s)
print('clips block added')
