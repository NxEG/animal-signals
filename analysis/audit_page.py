#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""تدقيق آلي للصفحة المنشورة: كل رقم على الصفحة يجب أن يطابق ملفاً خاماً في المستودع.

يقارن index.html المبني محلياً بـ: data/*.csv و state.json و analysis/results/*.json.
سبب وجوده: أخطاء هذا المشروع تكررت من نوع واحد (0.064 بدل 0.0635، «طاقة» بدل «مستوى
إشارة»، فقرة تقول «لا دقة منشورة» بعد نشر رقم). التدقيق يمنع نشرها.
"""
import csv, glob, json, os, re, sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = []


def read(name):
    with open(os.path.join(BASE, name), encoding="utf-8") as f:
        return f.read()


def rows(name):
    with open(os.path.join(BASE, "data", name), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def check(cond, msg):
    if not cond:
        fails.append(msg)


html = read("index.html")
text = re.sub(r"<[^>]+>", " ", html)
state = json.loads(read("data/state.json"))
ev, src, reg, med = rows("evidence.csv"), rows("sources.csv"), rows("register.csv"), rows("media.csv")

esc = json.loads(read("analysis/results/esc50_dog_cat.json"))
check(f'{esc["null_model_accuracy_mean"]:.4f} ± {esc["null_model_accuracy_sd"]:.4f}' in text,
      "صفري ESC-50 غير مطابق للملف الخام")
check("0.064 " not in text and "0.064<" not in text, "الرقم المقرّب القديم 0.064 ما زال ظاهراً")
check(str(esc["denominator_clips"]) in text and str(esc["unique_source_ids"]) in text,
      "مقام ESC-50 أو عدد معرّفات المصادر غير ظاهر")

ch = json.loads(read("analysis/results/cheetah_calltype.json"))
cc = json.loads(read("analysis/results/cheetah_completecase.json"))
check(str(ch["core5"]["balanced_accuracy"]) in text, "دقة الفهد core5 غير ظاهرة كما في الملف الخام")
check(str(ch["core5"]["macro_f1"]) in text, "macro F1 للفهد غير ظاهر كما في الملف الخام")
check(f'{ch["core5"]["null_permutation_mean"]} ± {ch["core5"]["null_permutation_sd"]}' in text,
      "صفري الفهد core5 غير مطابق للملف الخام")
check(str(cc["variants"]["f0only"]["balanced_accuracy"]) in text, "نتيجة f0 فقط غير ظاهرة كما في الملف الخام")
check(f'{cc["coverage"]*100:.1f}%' in text, "تغطية الحالة الكاملة غير ظاهرة")
check("عدم يقين في النموذج" in text, "تنبيه أن ± تشتت خلط لا عدم يقين غير ظاهر")

done = sum(1 for m in state["milestones"] if m["done"])
ar = str(done).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
check(f"{ar} من ٢٠" in text, f"عدّاد المهام لا يطابق {done}")
for n, label in ((len(ev), "صفوف الأدلة"), (len(src), "المصادر"), (len(reg), "الموارد")):
    check(str(n) in text, f"عدد {label} ({n}) غير ظاهر")

for r in ev:
    check(r["id"] in html, f'صف الأدلة {r["id"]} غير ظاهر على الصفحة')

# سجل التشغيل تاريخ مسموح: يُستثنى من فحصي «طاقة» والعبارات القديمة
no_log = re.sub(r'<div class="logt[^"]*">.*?</div>', " ", html, flags=re.S)
no_log = re.sub(r'<div class="logtitle">.*?</div>', " ", no_log, flags=re.S)
no_log = re.sub(r'<div class="logbody">.*?</div>', " ", no_log, flags=re.S)
text_no_log = re.sub(r"<[^>]+>", " ", no_log)

ENERGY = re.compile(r"(?<!الب)(?<!ب)طاقة")
check(not ENERGY.search(text_no_log), "كلمة «طاقة» ما زالت تصف قياساً خارج سجل التشغيل")
check("لا توجد أي دقة منشورة" not in text_no_log, "عبارة «لا توجد أي دقة منشورة» ما زالت كحالة راهنة")

for r in med:
    if r["file"].strip():
        check(os.path.exists(os.path.join(BASE, r["file"])), f'ملف وسائط غير موجود: {r["file"]}')
    else:
        check(r["source_url"].startswith("http"), f'صف وسائط بلا ملف ولا رابط أصل: {r["id"]}')
    check(bool(r["license"].strip()), f'صف وسائط بلا ترخيص: {r["id"]}')
    check(bool(r["attribution"].strip()), f'صف وسائط بلا نسب: {r["id"]}')

for r in src:
    check(r["url"].startswith("http"), f'مصدر بلا رابط: {r["id"]}')
    check(r["verified"] in ("نعم", "جزئي", "لا"), f'حالة قراءة غير معروفة في {r["id"]}')

# 9) أرقام مراجعة الأدلة تُطابق ملفات النتائج
review = read("docs/01-evidence-review.md")
fel = json.loads(read("analysis/results/felidae_contexts.json"))
check(str(fel["n_extraction_rows"]) in review, "عدد صفوف الاستخلاص غير مطابق في المراجعة")
check(str(fel["n_rows_with_call_type"]) in review, "عدد الصفوف بنوع نداء غير مطابق في المراجعة")
for key in ("hiss", "growl", "purr", "prusten_chuff_puff", "meow_family"):
    g = fel["groups"][key]
    ok = (f'{g["rows"]} صفاً' in review) or (f'{g["rows"]} صفوف' in review)
    check(ok, f'عدد صفوف {key} ({g["rows"]}) غير مطابق في المراجعة')
    check(str(g["species_strings"]) in review, f'عدد صيغ الأنواع في {key} ({g["species_strings"]}) غير ظاهر في المراجعة')
check("70.7" in review and "91.5" in review, "أرقام Wijers غير ظاهرة في المراجعة")

# 10) كل معرّف صف مذكور في المراجعة موجود فعلاً في جدول الأدلة
ids = {r["id"] for r in ev}
MERGED_IDS = {"D26", "D28", "E66", "E72", "S60", "S66"}  # دُمجت في 21 ديسمبر 2026، وتُذكر في السجلات التاريخية فقط
mentioned = set(re.findall(r"E\d{2,3}", review)) - MERGED_IDS
missing = sorted(m for m in mentioned if m not in ids)
check(not missing, "معرّفات صفوف مذكورة في المراجعة وغير موجودة: " + ", ".join(missing))

# 11) لا صف دليل يشير إلى مصدر غير موجود
src_ids = {x["id"] for x in src}
for r in ev:
    for sid in re.findall(r"S\d{2,3}", r["source_ids"]):
        check(sid in src_ids, f'صف الدليل {r["id"]} يشير إلى مصدر غير موجود: {sid}')

# 12) صف «مُثبت» لا بد أن يستند إلى مصدر مقروء كاملاً
full_read = {x["id"] for x in src if x["verified"].strip() == "نعم"}
for r in ev:
    if r["status"].strip() == "مُثبت":
        refs = re.findall(r"S\d{2,3}", r["source_ids"])
        check(any(x in full_read for x in refs), f'صف الدليل {r["id"]} حالته «مُثبت» بلا مصدر مقروء كاملاً')

# 13) كل مورد قُرئ ترخيصه له نص ترخيص غير فارغ
for r in reg:
    if r["checked"].strip() == "نعم":
        check(len(r["license"].strip()) >= 3 and "غير معروف" not in r["license"], f'المورد {r["id"]} بلا نص ترخيص')

# 14) كل ملف محلي مذكور في الصفحتين موجود فعلاً
for page in ("index.html", "signals.html"):
    _html = read(page)
    _refs = set(re.findall(r'src="([^"]+)"', _html)) | set(re.findall(r'href="([^"#][^"]*)"', _html))
    for ref in _refs:
        if ref.startswith(("http", "mailto:", "#")):
            continue
        check(os.path.exists(os.path.join(BASE, ref)), f'ملف محلي مفقود في {page}: {ref}')

# كل معرّف مذكور في الوثائق لا بد أن يقابل صفاً موجوداً في ملفاته الخام
NEGATIVE_TEST_IDS = {"S99", "E49"} | MERGED_IDS  # S99 يُذكر عمداً في وصف الاختبار السلبي، وE49 معرّف غير مستخدم حُذف صفّه في 12 ديسمبر (انظر docs/08-log.md)
_doc_ids = {"E": {x["id"] for x in ev}, "S": {x["id"] for x in src},
            "SIG": set(sig_ids) if "sig_ids" in globals() else set()}
GENERATED_DOCS = {"08-log.md"}  # يُولَّد من state.json، ويحكي ما حدث فعلاً بما فيه الاختبارات السلبية
for _f in sorted(glob.glob(os.path.join(BASE, "docs", "*.md"))):
    if os.path.basename(_f) in GENERATED_DOCS:
        continue
    _t = open(_f, encoding="utf-8").read()
    for _m in set(re.findall(r"\bE\d{2,3}\b", _t)):
        if _m in NEGATIVE_TEST_IDS:
            continue
        check(_m in _doc_ids["E"], f"وثيقة {os.path.basename(_f)} تشير إلى صف دليل غير موجود: {_m}")
    for _m in set(re.findall(r"\bS\d{2,3}\b", _t)):
        if _m in NEGATIVE_TEST_IDS:
            continue
        check(_m in _doc_ids["S"], f"وثيقة {os.path.basename(_f)} تشير إلى مصدر غير موجود: {_m}")

# الأعداد المكتوبة في نثر المراجعة لا بد أن تطابق الملفات الخام
_rev = open(os.path.join(BASE, "docs", "01-evidence-review.md"), encoding="utf-8").read()
_m = re.search(r"(\d+) مصدراً في `data/sources.csv`", _rev)
check(_m is not None, "جملة عدد المصادر في المراجعة غير موجودة")
if _m:
    check(int(_m.group(1)) == len(src),
          f"عدد المصادر في نص المراجعة ({_m.group(1)}) لا يطابق sources.csv ({len(src)})")
_n_full = sum(1 for r in src if r["verified"].strip().startswith("نعم"))
_m2 = re.search(r"قُرئ متن (\d+) منها كاملاً", _rev)
if _m2:
    check(int(_m2.group(1)) == _n_full,
          f"عدد المصادر المقروءة كاملة في المراجعة ({_m2.group(1)}) لا يطابق sources.csv ({_n_full})")

print("checked:", len(ev), "evidence,", len(src), "sources,", len(reg), "register,", len(med), "media")
# ---------- تدقيق صفحة الإشارات والأصوات ومعانيها ----------
sig = rows("signals.csv")
cmp_rows = rows("signal_compare.csv")
sigh = read("signals.html")
sigtext = re.sub(r"<[^>]+>", " ", sigh)

check(f'{len(sig)} إشارة مسجّلة' in sigtext, "عدد الإشارات على صفحة الإشارات لا يطابق signals.csv")
for r in sig:
    check(r["id"] in sigh, f'صف الإشارة {r["id"]} غير ظاهر على صفحة الإشارات')
    for sid in re.findall(r"S\d{2,3}", r["sources"]):
        check(sid in {x["id"] for x in src}, f'الإشارة {r["id"]} تشير إلى مصدر غير موجود: {sid}')
    for eid in re.findall(r"E\d{2,3}", r["sources"]):
        check(eid in {x["id"] for x in ev}, f'الإشارة {r["id"]} تشير إلى صف دليل غير موجود: {eid}')

counts = {}
for r in sig:
    counts[r["status"]] = counts.get(r["status"], 0) + 1
for st, n in counts.items():
    check(f"{st} {n}" in sigtext, f"شريحة الحالة «{st}» لا تعرض {n} كما في signals.csv")

for r in cmp_rows:
    check(r["topic"] in sigh, f'صف المقارنة «{r["topic"]}» غير ظاهر')

for r in sig:
    check(r["status"].strip() in {"مُثبت", "مُثبت بحدود", "مُرجّح", "مُرجّح جزئياً", "قيد التحقق", "وصفي", "غير مُثبت", "مؤجل", "غير مدروس"},
          f'حالة غير معروفة في صف الإشارة {r["id"]}: {r["status"]}')
# كل صف إشارة مُقاس يجب أن يشير إلى صف دليل موجود: لا صف بلا سند رقمي
measured = {"مُثبت", "مُثبت بحدود", "مُرجّح", "مُرجّح جزئياً"}
ev_ids = {x["id"] for x in ev}
for r in sig:
    if r["status"].strip() in measured:
        check(bool(set(re.findall(r"E\d{2,3}", r["sources"])) & ev_ids),
              f'صف الإشارة {r["id"]} حالته «{r["status"]}» ولا يشير إلى أي صف دليل موجود')


# الوسم البشري: إن كان دليل الصف قياساً بشرياً (مستمعون أو مرمّزون أو خبراء أو تصنيف بالأذن على تسجيلات)
# فيجب أن يحمل اسم صف الإشارة الوسم نفسه. أُضيف بعد أن اكتُشفت ثلاث تسميات ناقصة يدوياً في 18 ديسمبر.
_name_markers = ("استقبال بشري", "ترميز خبراء", "حكم مستمعين", "شمّ بشري", "مُرمَّز", "مرمّز", "ترميز بشري", "قياس بشري", "مصنّف", "بشرياً", "بالأذن", "تصنيف آلي")
_claim_markers = ("مستمع", "مرمّز", "مراقب", "خبراء", "FACS", "مقياس ألم", "بالأذن على", "تصنيف آلي", "مصنّف آلي", "ترميز بشري", "قياس بشري")
_ev_by_id = {x["id"]: x for x in ev}
for r in sig:
    hit = [e for e in re.findall(r"E\d{2,3}", r["sources"])
           if e in _ev_by_id and any(m in _ev_by_id[e]["claim"] for m in _claim_markers)]
    if hit and not any(m in r["signal"] for m in _name_markers):
        check(False, f'صف الإشارة {r["id"]} دليله قياس بشري ({",".join(hit)}) واسمه بلا وسم')


# درجة صف الإشارة لا تعلو درجة أفضل دليل يسنده. أُضيف بعد تدقيق 19 ديسمبر الذي وجد صفر تجاوزات،
# ليبقى الفحص حارساً على الترقيات القادمة.
_rank = {"مُثبت": 4, "مُثبت بحدود": 3, "مُرجّح": 2, "مُرجّح جزئياً": 1, "وصفي": 0,
         "غير مُثبت": -1, "مؤجل": -2, "قيد التحقق": -3, "غير مدروس": -4}
for r in sig:
    _sts = [_ev_by_id[e]["status"].strip() for e in re.findall(r"E\d{2,3}", r["sources"]) if e in _ev_by_id]
    if not _sts:
        continue
    _best = max(_sts, key=lambda x: _rank.get(x, -9))
    if _rank.get(r["status"].strip(), -9) > _rank.get(_best, -9):
        check(False, f'صف الإشارة {r["id"]} حالته «{r["status"]}» أعلى من أفضل دليل يسنده «{_best}»')


# جدول «ما يقيسه السجل فعلاً» يجب أن يكون موجوداً ومجموعه الكلي يساوي عدد الصفوف.
check("ما يقيسه السجل فعلاً" in sigtext, "قسم «ما يقيسه السجل فعلاً» غير ظاهر")
_side_total = 0
for _g in ("كلب", "قط", "سباع"):
    _m = re.search(r"<td><b>" + _g + r"</b></td>((?:<td[^>]*>\d+</td>){4})<td[^>]*><b>(\d+)</b></td>", sigh)
    if _m:
        _side_total += int(_m.group(2))
check(_side_total == len(sig), f"مجموع جدول جهات القياس ({_side_total}) لا يساوي عدد صفوف الإشارات ({len(sig)})")


# جملة أعداد الحالات في رأس المراجعة يجب أن تطابق الملف الخام، لا أن تُكتب يدوياً.
# أُضيف بعد أن كُتب رقم «مُرجّح» خطأً بـ11 بدل 10 في 19 ديسمبر ثم صُحّح يدوياً.
_status_count = {}
for _r in sig:
    _status_count[_r["status"].strip()] = _status_count.get(_r["status"].strip(), 0) + 1
_m = re.search(r"الأعداد من الملفات الخام في هذا التاريخ: (\d+) صف إشارة، منها (\d+) وصفي و(\d+) مُرجّح و(\d+) مُرجّح جزئياً", review)
check(_m is not None, "جملة أعداد الحالات في رأس المراجعة غير موجودة")
if _m:
    _exp = (len(sig), _status_count.get("وصفي", 0), _status_count.get("مُرجّح", 0), _status_count.get("مُرجّح جزئياً", 0))
    _got = tuple(int(x) for x in _m.groups())
    check(_got == _exp, f"أعداد الحالات في رأس المراجعة {_got} لا تطابق الملف الخام {_exp}")

# الاستقلال على مستوى المختبر: عدّ المصادر وعدّ المختبرات لكل صف، ثم مقارنة الجملتين في الصفحة بالحساب.
_ev_by3 = {e["id"]: e for e in ev}
_src_lab = {s["id"]: (s.get("lab") or "").strip() for s in src}
_src_ids3 = set(_src_lab)


def _row_sids(_r):
    _i = set(re.findall(r"S\d{2,3}", _r["sources"]))
    for _e in re.findall(r"E\d{2,3}", _r["sources"]):
        if _e in _ev_by3:
            _i |= set(re.findall(r"S\d{2,3}", _ev_by3[_e]["source_ids"]))
    return _i & _src_ids3


def _row_labs(_r):
    return {_src_lab[i] for i in _row_sids(_r)} - {""}


_sigh3 = read("signals.html")
_one = _indep = _same = 0
for _r in sig:
    _n = len(_row_sids(_r))
    if _n <= 1:
        _one += 1
    elif len(_row_labs(_r)) >= 2:
        _indep += 1
    else:
        _same += 1
_total3 = _one + _indep + _same
# كل صف له أكثر من مصدر لا بد أن يكون لكل مصدراته مختبر مسجّل، وإلا فالعدّ على مستوى المختبر غير مكتمل.
for _r in sig:
    _ids = _row_sids(_r)
    if len(_ids) > 1:
        _miss = sorted(i for i in _ids if not _src_lab.get(i, ""))
        check(not _miss, f'صف {_r["id"]} له أكثر من مصدر وبعض مصادره بلا مختبر: {", ".join(_miss)}')

_m = re.search(r"<b>(\d+) من (\d+)</b> صفاً في هذا السجل يقف على مصدر واحد من مختبر واحد، و<b>(\d+)</b> صفاً فقط على مصدرين من مختبرين مستقلين", _sigh3)
check(_m is not None, "جملة حجم الأدلة في أعلى صفحة الإشارات غير موجودة")
if _m:
    _got = tuple(int(x) for x in _m.groups())
    check(_got == (_one, _total3, _indep),
          f"جملة حجم الأدلة في الأعلى {_got} لا تطابق الحساب {(_one, _total3, _indep)}")

_m = re.search(r"<b>(\d+) من (\d+)</b> صفاً يقف على مصدر واحد، و<b>(\d+)</b> صفاً فقط على مصدرين من مختبرين مستقلين، و<b>(\d+)</b> صفاً", _sigh3)
check(_m is not None, "جملة عدّ المصادر والمختبرات غير موجودة في صفحة الإشارات")
if _m:
    _got = tuple(int(x) for x in _m.groups())
    check(_got == (_one, _total3, _indep, _same),
          f"أعداد المصادر/المختبرات في الصفحة {_got} لا تطابق الحساب {(_one, _total3, _indep, _same)}")

_m = re.search(r"وكل صف هنا \((\d+) من (\d+)\) يقف على مصدر واحد من مختبر واحد", _sigh3)
if not _m:
    _m = re.search(r"<b>(\d+) من (\d+) صف هنا تقف على مصدر واحد من مختبر واحد", _sigh3)
check(_m is not None, "جملة عدد المصادر في صندوق أقوى ما نعرفه غير موجودة في صفحة الإشارات")
if _m:
    _picks = ["D15", "D25", "D33", "C14", "C35", "C33", "B16", "B30", "B31"]
    _byid = {r["id"]: r for r in sig}
    _exp = (sum(1 for i in _picks if i in _byid and len(_row_sids(_byid[i])) <= 1), len(_picks))
    _got = tuple(int(x) for x in _m.groups())
    check(_got == _exp, f"جملة صندوق أقوى ما نعرفه {_got} لا تطابق الحساب {_exp}")

_m = re.search(r"و\((\d+) من (\d+)\) من صفوف الصندوق ملاحظتها تحمل بحثاً مؤرخاً عن تكرار من مختبر مستقل", _sigh3)
check(_m is not None, "جملة البحث المؤرخ عن تكرار مستقل في صندوق أقوى ما نعرفه غير موجودة")
if _m:
    _picks2 = ["D15", "D25", "D33", "C14", "C35", "C33", "B16", "B30", "B31"]
    _byid2 = {r["id"]: r for r in sig}
    _exp2 = (sum(1 for i in _picks2 if i in _byid2 and "بحثت في" in (_byid2[i].get("note") or "")), len(_picks2))
    _got2 = tuple(int(x) for x in _m.groups())
    check(_got2 == _exp2, f"عدد صفوف الصندوق ذات البحث المؤرخ {_got2} لا يطابق الحساب {_exp2}")

# قسم «أكثر الإشارات تعرّضًا للاختبار»: العدد المذكور، وكل صف فيه، ووجود الصفوف المستحقة.
_m = re.search(r"التي يقف كل منها على <b>(\d+)</b> صفاً من سجلنا على مصدرين من مختبرين مستقلين", _sigh3)
check(_m is not None, "قسم «أكثر الإشارات تعرّضًا للاختبار» غير موجود في صفحة الإشارات")
if _m:
    _should = sorted(r["id"] for r in sig if len(_row_labs(r)) >= 2)
    _stated = int(_m.group(1))
    check(_stated == len(_should), f"عدد الصفوف في قسم أكثر الإشارات تعرّضًا ({_stated}) لا يطابق الحساب ({len(_should)})")
    _sec = _sigh3.split("أكثر الإشارات تعرّضًا للاختبار", 1)[1].split("</section>", 1)[0]
    _listed = sorted(set(re.findall(r'<td class="mono">([A-D]\d{2})</td>', _sec)))
    check(_listed == _should, f"صفوف قسم أكثر الإشارات تعرّضًا {_listed} لا تطابق المحسوب {_should}")

# المصادر المساندة: موجودة في السجل، ولا تُحتسب استقلالاً (لا تُذكر في عمود إسناد الصف).
for _r in sig:
    _sup = (_r.get("support") or "").strip()
    if not _sup:
        continue
    for _s in re.findall(r"S\d{2,3}", _sup):
        check(_s in _src_ids3, f"مصدر مساند غير موجود في السجل: {_s} (صف {_r['id']})")
        check(_s not in _row_sids(_r), f"مصدر مساند يُحتسب استقلالاً في الصف {_r['id']}: {_s}")
        check(_s in _sigh3, f"مصدر مساند لا يظهر على صفحة الإشارات: {_s} (صف {_r['id']})")

# وجملة عدد الصفوف الموسومة بالقياس البشري في docs/09 كذلك.
_contested = open(os.path.join(BASE, "docs", "09-contested-claims.md"), encoding="utf-8").read()
_hum_sig = sum(1 for _r in sig if any(_k in _r["signal"] for _k in _name_markers))
_hum_ev = sum(1 for _r in ev if any(_k in _r["signal"] for _k in _name_markers))
_line9 = [l for l in _contested.split("\n") if l.startswith("**العدد الآن")]
check(len(_line9) == 1, "جملة «العدد الآن» في docs/09 غير موجودة أو مكرّرة")
if len(_line9) == 1:
    _got2 = tuple(int(x) for x in re.findall(r"\d+", _line9[0].split(")", 1)[-1])[:4])
    _exp2 = (_hum_sig, len(sig), _hum_ev, len(ev))
    check(_got2 == _exp2, f"أعداد الوسم البشري في docs/09 {_got2} لا تطابق الملفات الخام {_exp2}")

if fails:
    print("FAIL", len(fails))
    for f in fails:
        print(" -", f)
    sys.exit(1)
print("PASS: كل الأرقام المفحوصة تطابق ملفاتها الخام")