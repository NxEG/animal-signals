p = 'build.py'
s = open(p, encoding='utf-8').read()

fn = '''
def docs_block():
    docs = [
        ("docs/01-evidence-review.md", "مراجعة الأدلة — النسخة الأولى"),
        ("docs/02-register.md", "سجل الموارد وحقوقها"),
        ("docs/03-protocol.md", "بروتوكول الإشارات المتبادلة 0.1"),
        ("docs/04-ml-plan.md", "خطة التحليل الآلي"),
        ("docs/05-ethics-limits.md", "الأخلاق والقانون والحدود"),
        ("docs/07-ml-log.md", "سجل التحليل الآلي ونتائجه"),
        ("docs/09-contested-claims.md", "الادعاءات المتنازع عليها"),
        ("media/CREDITS.md", "نسب كل ملف وسائط"),
    ]
    out = ['<ul class="doclist">']
    for path, label in docs:
        out.append(f'<li><a href="https://github.com/NxEG/animal-signals/blob/main/{esc(path)}" target="_blank" rel="noopener">{esc(label)}</a>'
                   f'<span class="mono"> {esc(path)}</span></li>')
    out.append('</ul>')
    return "\\n".join(out)

'''
s = s.replace('def evidence_table():', fn.lstrip('\n') + 'def evidence_table():', 1)

old = '''<section>
  <h2><span class="n">11</span>الحدود</h2>'''
new = '''<section>
  <h2><span class="n">11</span>الملفات الكاملة</h2>
  <p class="lead">كل ما على الصفحة ملخص. النصوص الكاملة والسجلات في المستودع بهذه الروابط.</p>
  {docs_block()}
</section>

<section>
  <h2><span class="n">12</span>الحدود</h2>'''
assert old in s
s = s.replace(old, new, 1)

css = '''.doclist{{list-style:none;margin:0;padding:0;display:grid;gap:8px}}
.doclist li{{background:#f6f1e3;border:1px solid var(--line);border-radius:10px;padding:10px 14px;font-size:14.5px}}
.doclist .mono{{font-size:11.5px;color:#46574f;margin-inline-start:8px}}
'''
s = s.replace('footer{{margin-top:26px', css + 'footer{{margin-top:26px', 1)
open(p, 'w', encoding='utf-8').write(s)
print('docs section added')
