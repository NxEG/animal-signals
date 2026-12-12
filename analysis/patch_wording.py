p = 'build.py'
s = open(p, encoding='utf-8').read()

old = '''        ("عدد المصادر المستقلة", str(results["unique_source_ids"])),'''
new = '''        ("معرّفات مصادر مختلفة", str(results["unique_source_ids"]) + " معرّف مصدر (src_file)؛ وليست بالضرورة 65 حيواناً مستقلاً ولا 65 ظرف تسجيل مختلفاً"),'''
assert old in s
s = s.replace(old, new, 1)

old2 = '''        ("نموذج صفري (علامات مخلوطة)", f'{results["null_model_accuracy_mean"]:.3f} ± {results["null_model_accuracy_sd"]:.3f}'),'''
new2 = '''        ("نوع التحقق", "تحقق متقاطع داخلي على صنفين من ESC-50؛ ليس تحققاً خارجياً ولا على تسجيلات جديدة"),
        ("نموذج صفري (علامات مخلوطة، 50 إعادة)", f'<span dir="ltr" class="ltrnum">{results["null_model_accuracy_mean"]:.4f} ± {results["null_model_accuracy_sd"]:.4f}</span>'),'''
assert old2 in s
s = s.replace(old2, new2, 1)

# allow html in the value cell
old3 = '''        out.append(f'<tr><th style="width:230px">{esc(k)}</th><td class="claim">{esc(v)}</td></tr>')'''
new3 = '''        cell = v if str(v).startswith("<span") else esc(v)
        out.append(f'<tr><th style="width:230px">{esc(k)}</th><td class="claim">{cell}</td></tr>')'''
assert old3 in s
s = s.replace(old3, new3, 1)

old4 = '''<span class="muted">دقة متوازنة</span>'''
new4 = '''<span class="muted">دقة متوازنة (تحقق داخلي)</span>'''
s = s.replace(old4, new4, 1)

css = '.ltrnum{{direction:ltr;unicode-bidi:isolate;font-family:\'IBM Plex Mono\',monospace;white-space:nowrap}}'
s = s.replace('footer{{margin-top:26px', css + '\nfooter{{margin-top:26px', 1)
open(p, 'w', encoding='utf-8').write(s)
print('patched results wording')
