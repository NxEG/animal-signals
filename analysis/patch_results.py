import json, os
p = 'build.py'
s = open(p, encoding='utf-8').read()

# 1) load results json
s = s.replace('media = rows("media.csv")',
              'media = rows("media.csv")\nRES = os.path.join(BASE, "analysis", "results", "esc50_dog_cat.json")\nresults = json.load(open(RES, encoding="utf-8")) if os.path.exists(RES) else None', 1)

# 2) results block function
fn = '''
def results_block():
    if not results:
        return '<p class="lead">لا نتائج بعد.</p>'
    r = results["result"]
    rows = [
        ("المجموعة", results["dataset"]),
        ("المقام (عدد المقاطع)", f'{results["denominator_clips"]} مقطعاً: {results["dog_clips"]} كلب و{results["cat_clips"]} قطة'),
        ("عدد المصادر المستقلة", str(results["unique_source_ids"])),
        ("التقسيم", results["split"]),
        ("ما تنبأ به النموذج", results["predicted"]),
        ("النموذج", results["model"]),
        ("الدقة", f'{r["accuracy"]:.2f}'),
        ("الدقة المتوازنة", f'{r["balanced_accuracy"]:.2f}'),
        ("F1 ماكرو", f'{r["macro_f1"]:.2f}'),
        ("نموذج صفري (علامات مخلوطة)", f'{results["null_model_accuracy_mean"]:.3f} ± {results["null_model_accuracy_sd"]:.3f}'),
        ("مصفوفة الالتباس", f'كلب صحيح {r["confusion"]["tp_dog"]} · كلب كقطة {r["confusion"]["fn_dog"]} · قطة صحيحة {r["confusion"]["tn_cat"]} · قطة ككلب {r["confusion"]["fp_cat"]}'),
        ("البذرة", str(results["seed"])),
    ]
    out = ['<table class="tbl"><tbody>']
    for k, v in rows:
        out.append(f'<tr><th style="width:230px">{esc(k)}</th><td class="claim">{esc(v)}</td></tr>')
    out.append('</tbody></table>')
    acc = r["balanced_accuracy"] * 100
    null = results["null_model_accuracy_mean"] * 100
    out.append('<div class="bars" style="margin-top:18px">')
    out.append(f'<div class="barrow"><div class="barlabel"><b>النموذج</b><span class="muted">دقة متوازنة</span></div>'
               f'<div class="bartrack"><div class="barfill" style="width:{acc:.1f}%"></div><span class="barpct">{acc:.0f}%</span></div></div>')
    out.append(f'<div class="barrow"><div class="barlabel"><b>نموذج صفري</b><span class="muted">علامات مخلوطة</span></div>'
               f'<div class="bartrack"><div class="barfill" style="width:{null:.1f}%;background:#8a6114"></div><span class="barpct">{null:.0f}%</span></div></div>')
    out.append('</div>')
    out.append(f'<div class="note" style="margin-top:14px">{esc(results["limits"])}. المهمة هنا تمييز نوع من نوع، وهي مهمة سمعية سهلة نسبياً؛ نجاحها لا يقول شيئاً عن فهم إشارة داخل النوع الواحد.</div>')
    return "\\n".join(out)

'''
s = s.replace('def evidence_table():', fn.lstrip('\n') + 'def evidence_table():', 1)

# 3) insert section after media section
media_end = '  {media_cards()}\n</section>'
new_section = '''  {media_cards()}
</section>

<section>
  <h2><span class="n">07</span>نتائج التحليل الآلي</h2>
  <p class="lead">أول رقم حقيقي في المشروع، بمقام وتقسيم مذكورين معه. الملفان الصوتيان في سجل الوسائط اختبار دخان فقط ولا يدخلان أي قياس.</p>
  {results_block()}
</section>'''
assert media_end in s
s = s.replace(media_end, new_section, 1)

# 4) renumber later sections
for old, new in [('10</span>الحدود', '11</span>الحدود'), ('09</span>سجل التشغيل', '10</span>سجل التشغيل'),
                 ('08</span>المصادر', '09</span>المصادر'), ('07</span>الموارد المرشحة', '08</span>الموارد المرشحة')]:
    s = s.replace(old, new, 1)

open(p, 'w', encoding='utf-8').write(s)
print('patched build.py')
