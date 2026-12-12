p = 'build.py'
s = open(p, encoding='utf-8').read()

fn = '''
def figures_block():
    figs = [
        ("media/fig-growls-spectrogram.png",
         "طيف زمني محسوب من ملفات PLOS ONE المرفقة: زمجرة كلب صغير، زمجرة كلب كبير في السياق نفسه، وضابط ضجيج براوني. الرسم من إعداد المشروع من الصوت المرخّص، وليس صورة من الورقة."),
        ("media/protocol-flow.svg",
         "رسم أصلي لمسار الجولة: إشارة واحدة من الإنسان، رد الحيوان مسجّل، ترميز أعمى، ثم قرار مكتوب مسبقاً. التكرار الثاني شرط للنجاح، والرسم يوضح الترتيب لا نتيجة."),
    ]
    out = ['<div class="figgrid">']
    for src, cap in figs:
        out.append(f'<figure class="figwrap"><img src="{esc(src)}" alt="{esc(cap[:80])}"><figcaption class="figcap">{esc(cap)}</figcaption></figure>')
    out.append('</div>')
    return "\\n".join(out)

'''
s = s.replace('def evidence_table():', fn.lstrip('\n') + 'def evidence_table():', 1)

s = s.replace('  {media_cards()}\n</section>', '  {media_cards()}\n  {figures_block()}\n</section>', 1)

old_lead = 'مرجع الوسائط ليس إشارة استجابة متحققة'
new_lead = 'زمجرتان في سياق واحد وضابط ضجيج أمثلة توضيحية، وليست معياراً للتمييز بين معانٍ. مرجع الوسائط ليس إشارة استجابة متحققة'
assert old_lead in s
s = s.replace(old_lead, new_lead, 1)

css = '''.figgrid{{display:grid;gap:18px;margin-top:22px}}
.figwrap{{margin:0;background:#f6f1e3;border:1px solid var(--line);border-radius:14px;padding:12px}}
.figwrap img{{width:100%;height:auto;border-radius:10px;display:block;background:#fff}}
.figcap{{font-size:13px;color:#3b4d45;margin-top:8px}}
'''
s = s.replace('footer{{margin-top:26px', css + 'footer{{margin-top:26px', 1)
open(p, 'w', encoding='utf-8').write(s)
print('figures added')
