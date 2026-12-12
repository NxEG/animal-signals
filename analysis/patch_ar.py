p = 'build.py'
s = open(p, encoding='utf-8').read()

old_rows = '''    rows = [
        ("المجموعة", results["dataset"]),
        ("المقام (عدد المقاطع)", f'{results["denominator_clips"]} مقطعاً: {results["dog_clips"]} كلب و{results["cat_clips"]} قطة'),
        ("عدد المصادر المستقلة", str(results["unique_source_ids"])),
        ("التقسيم", results["split"]),
        ("ما تنبأ به النموذج", results["predicted"]),
        ("النموذج", results["model"]),'''
new_rows = '''    rows = [
        ("المجموعة", "ESC-50 بترخيص CC BY-NC 3.0، صنفا الكلب والقطة"),
        ("المقام (عدد المقاطع)", f'{results["denominator_clips"]} مقطعاً: {results["dog_clips"]} كلب و{results["cat_clips"]} قطة'),
        ("عدد المصادر المستقلة", str(results["unique_source_ids"])),
        ("التقسيم", "خمس طيات مجمّعة حسب معرّف مصدر المقطع (src_file)؛ لا يظهر مصدر واحد في التدريب والاختبار معاً"),
        ("ما تنبأ به النموذج", "صنف واحد فقط: كلب أو قطة"),
        ("النموذج", "انحدار لوجستي على 15 ميزة طيفية محسوبة يدوياً"),'''
assert old_rows in s
s = s.replace(old_rows, new_rows, 1)

old_note = '''    out.append(f'<div class="note" style="margin-top:14px">{esc(results["limits"])}. المهمة هنا تمييز نوع من نوع، وهي مهمة سمعية سهلة نسبياً؛ نجاحها لا يقول شيئاً عن فهم إشارة داخل النوع الواحد.</div>')'''
new_note = '''    out.append('<div class="note" style="margin-top:14px">الحد: هذا تمييز نوع من نوع فقط، ولا يقول شيئاً عن المعنى أو السياق أو النية داخل النوع الواحد. المهمة نفسها سمعية سهلة نسبياً، والرقم هنا يثبت أن المسار سليم لا أن النموذج «فهم» إشارة.</div>')'''
assert old_note in s
s = s.replace(old_note, new_note, 1)
open(p, 'w', encoding='utf-8').write(s)
print('arabized results block')
