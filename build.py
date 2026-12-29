#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يبني index.html من data/*.csv و data/state.json. لا يعتمد على أي مكتبة خارجية."""
import csv, json, html, os, re, subprocess, sys

BASE = os.path.dirname(os.path.abspath(__file__))

# A count followed by ": " and a second number is not a time - it is a broken sentence
# ("استُبعد 20: 11 لمشكلة تقنية"). The reader reads it as a clock and it reverses in RTL, so it
# is caught in the data before it can reach the page.
_COLON_NUM = re.compile(r"[0-9]{1,3}: [0-9]")
_bad = []
for _f in ("evidence.csv", "signals.csv", "register.csv", "sources.csv", "media.csv", "signal_compare.csv"):
    _p = os.path.join(BASE, "data", _f)
    if not os.path.exists(_p):
        continue
    for _ln, _line in enumerate(open(_p, encoding="utf-8"), 1):
        for _m in _COLON_NUM.finditer(_line):
            _bad.append("%s:%d  ...%s..." % (_f, _ln, _line[max(0, _m.start() - 30):_m.end() + 26].strip()))
if _bad:
    print("BUILD BLOCKED: نص فيه «رقم: رقم» - النقطتين مكانها غلط، اقفل بقوس أو فاصلة:")
    for _b in _bad[:6]:
        print("   " + _b)
    sys.exit(1)

# الرسمان المحسوبان من الملفات يُعاد توليدهما مع كل بناء، حتى لا يبقى الرسم قديماً
# بينما الأرقام في الصفحة محدَّثة. وإن غاب matplotlib يُبنى بالملف الموجود بدل أن يتوقف البناء.
for _script in ("make_fig_status.py", "make_fig_contexts.py", "make_fig_sides.py", "make_fig_replication.py"):
    _p = os.path.join(BASE, "analysis", _script)
    if os.path.exists(_p):
        try:
            subprocess.run([sys.executable, _p], cwd=BASE, check=False,
                           capture_output=True, timeout=110)
        except Exception:
            pass

def rows(name):
    with open(os.path.join(BASE, "data", name), encoding="utf-8") as f:
        return list(csv.DictReader(f))

state = json.load(open(os.path.join(BASE, "data", "state.json"), encoding="utf-8"))
evidence = rows("evidence.csv")
register = rows("register.csv")
media = rows("media.csv")
RES = os.path.join(BASE, "analysis", "results", "esc50_dog_cat.json")
results = json.load(open(RES, encoding="utf-8")) if os.path.exists(RES) else None
CLIPS = os.path.join(BASE, "analysis", "results", "clip_description.json")
clips = json.load(open(CLIPS, encoding="utf-8")) if os.path.exists(CLIPS) else []
CHEETAH = os.path.join(BASE, "analysis", "results", "cheetah_calltype.json")
cheetah = json.load(open(CHEETAH, encoding="utf-8")) if os.path.exists(CHEETAH) else None
CHEETAH_CC = os.path.join(BASE, "analysis", "results", "cheetah_completecase.json")
cheetah_cc = json.load(open(CHEETAH_CC, encoding="utf-8")) if os.path.exists(CHEETAH_CC) else None
sources = rows("sources.csv")
signals = rows("signals.csv")
compare = rows("signal_compare.csv")

STATUS = {
    "مُثبت": "#0f6b4f",
    "مُثبت بحدود": "#1f7a58",
    "مُرجّح": "#8a6114",
    "مُرجّح جزئياً": "#a37212",
    "قيد التحقق": "#5d6b64",
    "غير مُثبت": "#9c352a",
    "وصفي": "#7a6a3a",
    "مؤجل": "#6b5b8a",
    "غير مدروس": "#8c8c8c",
}

def color(status):
    return STATUS.get(status.strip(), "#5d6b64")

ms = state["milestones"]
ms_total = len(ms)
ms_done = sum(1 for m in ms if m["done"])
desk_pct = 100.0 * ms_done / ms_total

n_full = sum(1 for s in sources if s["verified"].strip() == "نعم")
n_part = sum(1 for s in sources if s["verified"].strip() == "جزئي")
n_title = sum(1 for s in sources if s["verified"].strip() == "لا")
n_lic = sum(1 for r in register if r["checked"].strip().startswith("نعم"))

def esc(s):
    return html.escape(str(s), quote=True)

# A numeric range or an ISO date in an RTL paragraph renders end-start: the separator is
# bidi-neutral, so it splits the digits into two runs and the RTL base direction orders them
# right-to-left. Measured on pixels at 390px on 29 Dec 2026 ("0.43-0.97" showed as 0.97-0.43,
# "2026-12-22" as 22-12-2026). Fixed in the render layer, not in the data: every match is
# wrapped in .num-run, which is isolated AND forced LTR (dir=ltr alone does not fix
# Arabic-Indic digits, bidi class AN - measured identical geometry with and without it).
RANGE_RE = r'(\d[\d.,]*(?:\s*[\u2013\u2014\u2212-]\s*\d[\d.,]*)+)'


def bidi(s):
    # compiled at call time: this module imports re further down
    return re.sub(RANGE_RE, r'<span class="num-run">\1</span>', str(s))


# one pass over the finished document: every numeric range that sits in a text node gets
# wrapped, wherever it came from - table cells, the signal tree, a heading, a caption.
# Script/style bodies and already-wrapped runs are protected, so the pass is idempotent and
# never writes markup into a <script> string or inside a tag.
_PROT = re.compile(r'(<span class="num-run">.*?</span>|<(?:script|style)\b[^>]*>.*?</(?:script|style)>)',
                   re.S | re.I)


def bidi_html(s):
    out = []
    for i, part in enumerate(_PROT.split(str(s))):
        if i % 2 == 1:
            out.append(part)
            continue
        chunks = re.split(r'(<[^>]*>)', part)
        out.append(''.join(c if c.startswith('<') else bidi(c) for c in chunks))
    return ''.join(out)

AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")

def ar(n):
    return str(n).translate(AR_DIGITS)

# ---------- mind map (HTML tree) ----------
def mindmap():
    groups = {}
    for e in evidence:
        groups.setdefault(e["species"], []).append(e)
    order = ["كلاب", "قطط", "سباع"]
    out = ['<div class="mm">', '<div class="mm-core"><span>إشارات</span><span>الحيوان</span></div>',
           '<div class="mm-branches">']
    for sp in order:
        items = groups.get(sp, [])
        out.append('<div class="mm-branch">')
        out.append(f'<div class="mm-species">{esc(sp)}</div>')
        out.append('<ul class="mm-leaves">')
        for e in items:
            out.append(
                f'<li><i style="background:{color(e["status"])}"></i>'
                f'<span class="mm-name">{esc(e["signal"])}</span>'
                f'<em style="color:{color(e["status"])}">{esc(e["status"])}</em></li>'
            )
        out.append('</ul></div>')
    out.append('</div></div>')
    return "\n".join(out)

# ---------- milestone checklist ----------
def milestones():
    groups = {}
    for m in ms:
        groups.setdefault(m["group"], []).append(m)
    out = ['<div class="msgrid">']
    for g, items in groups.items():
        done = sum(1 for m in items if m["done"])
        out.append('<div class="msgroup">')
        out.append(f'<div class="msghead">{esc(g)} <span class="mscount">{done}/{len(items)}</span></div>')
        out.append('<ul>')
        for m in items:
            mark = "✓" if m["done"] else "○"
            cls = "done" if m["done"] else "todo"
            out.append(f'<li class="{cls}"><span class="msmark">{mark}</span>{esc(m["name"])}</li>')
        out.append('</ul></div>')
    out.append('</div>')
    return "\n".join(out)

# ---------- status distribution ----------
def statusbars():
    counts = {}
    for e in evidence:
        counts[e["status"]] = counts.get(e["status"], 0) + 1
    mx = max(counts.values()) if counts else 1
    out = ['<div class="bars">']
    for st, c in sorted(counts.items(), key=lambda kv: -kv[1]):
        w = 100 * c / mx
        out.append(
            f'<div class="barrow"><div class="barlabel"><b>{esc(st)}</b></div>'
            f'<div class="bartrack"><div class="barfill" style="width:{w:.1f}%;background:{color(st)}"></div>'
            f'<span class="barpct">{c}</span></div></div>'
        )
    out.append('</div>')
    return "\n".join(out)

# ---------- history chart ----------
def history():
    hist = state["history"]
    W, H, pad = 1080, 250, 48
    n = len(hist)
    pts = []
    for i, h in enumerate(hist):
        x = pad + (W - 2 * pad) * (i / max(1, n - 1)) if n > 1 else W / 2
        y = H - pad - (H - 2 * pad) * (h["desk_done"] / ms_total)
        pts.append((x, y, h))
    out = [f'<svg viewBox="0 0 {W} {H}" class="chart">']
    for gy in range(0, ms_total + 1, 5):
        y = H - pad - (H - 2 * pad) * (gy / ms_total)
        out.append(f'<line x1="{pad}" y1="{y:.0f}" x2="{W-pad}" y2="{y:.0f}" class="grid"/>')
        out.append(f'<text x="{pad-10}" y="{y+4:.0f}" text-anchor="end" class="axis">{gy}</text>')
    if n > 1:
        d = " ".join(f"{'M' if i == 0 else 'L'}{x:.0f},{y:.0f}" for i, (x, y, _) in enumerate(pts))
        out.append(f'<path d="{d}" class="line"/>')
    for x, y, h in pts:
        out.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="6" class="dot"/>')
        out.append(f'<text x="{x:.0f}" y="{y-14:.0f}" text-anchor="middle" class="axis">{h["desk_done"]}</text>')
        out.append(f'<text x="{x:.0f}" y="{H-16}" text-anchor="middle" class="axis">{esc(h["t"][:10])}</text>')
    out.append('</svg>')
    return "\n".join(out)

def media_cards():
    out = ['<div class="mgrid">']
    for m in media:
        out.append('<div class="mcard">')
        out.append(f'<div class="mtop"><span class="mkind">{esc(m["kind"])}</span><span class="msp">{esc(m["species"])} · {esc(m["signal"])}</span></div>')
        f_low = m["file"].lower()
        if m["file"] in {"media/evidence-ladder.svg", "media/fig-context-coverage.png", "media/fig-status-mix.png"}:
            out.append('<div class="mlink">الرسم معروض بالحجم الكامل في قسم الرسوم أسفل هذا السجل، ومعه شرحه.</div>')
        elif f_low.endswith((".svg", ".png", ".jpg", ".jpeg", ".webp", ".gif")):
            out.append(f'<img class="mmedia" src="{esc(m["file"])}" alt="{esc(m["signal"])}">')
        elif m["embed"].strip() == "نعم" and f_low.endswith((".wav", ".mp3", ".ogg", ".m4a", ".flac")):
            out.append(f'<audio class="mmedia" controls preload="metadata" src="{esc(m["file"])}"></audio>')
        else:
            out.append('<div class="mlink">لا توجد نسخة محلية. الرابط أدناه يفتح المصدر الأصلي.</div>')
        out.append(f'<div class="mrow"><b>السياق:</b> {esc(m["context"])}</div>')
        if m["when"].strip():
            out.append(f'<div class="mrow"><b>التوقيت:</b> {esc(m["when"])}</div>')
        out.append(f'<div class="mrow"><b>التفسير:</b> {esc(m["interpretation"])}</div>')
        out.append(f'<div class="mrow"><b>الثقة:</b> {esc(m["confidence"])}</div>')
        out.append(f'<div class="mrow small"><b>الترخيص:</b> {esc(m["license"])} · <b>النسب:</b> {esc(m["attribution"])}</div>')
        out.append(f'<div class="mrow small"><a href="{esc(m["source_url"])}" target="_blank" rel="noopener">المصدر الأصلي</a></div>')
        out.append('</div>')
    out.append('</div>')
    return "\n".join(out)

def results_block():
    if not results:
        return '<p class="lead">لا نتائج بعد.</p>'
    r = results["result"]
    rows = [
        ("المجموعة", "ESC-50 بترخيص CC BY-NC 3.0، صنفا الكلب والقطة"),
        ("المقام (عدد المقاطع)", f'{results["denominator_clips"]} مقطعاً: {results["dog_clips"]} كلب و{results["cat_clips"]} قطة'),
        ("معرّفات مصادر مختلفة", str(results["unique_source_ids"]) + " معرّف مصدر (src_file)؛ وليست بالضرورة 65 حيواناً مستقلاً ولا 65 ظرف تسجيل مختلفاً"),
        ("التقسيم", "خمس طيات مجمّعة حسب معرّف مصدر المقطع (src_file)؛ لا يظهر مصدر واحد في التدريب والاختبار معاً"),
        ("ما تنبأ به النموذج", "صنف واحد فقط: كلب أو قطة"),
        ("النموذج", "انحدار لوجستي على 15 ميزة طيفية محسوبة يدوياً"),
        ("الدقة", f'{r["accuracy"]:.2f}'),
        ("الدقة المتوازنة", f'{r["balanced_accuracy"]:.2f}'),
        ("F1 ماكرو", f'{r["macro_f1"]:.2f}'),
        ("نوع التحقق", "تحقق متقاطع داخلي على صنفين من ESC-50؛ ليس تحققاً خارجياً ولا على تسجيلات جديدة"),
        ("نموذج صفري (علامات مخلوطة، 50 إعادة)", f'<span dir="ltr" class="ltrnum">{results["null_model_accuracy_mean"]:.4f} ± {results["null_model_accuracy_sd"]:.4f}</span>'),
        ("مصفوفة الالتباس", f'كلب صحيح {r["confusion"]["tp_dog"]} · كلب كقطة {r["confusion"]["fn_dog"]} · قطة صحيحة {r["confusion"]["tn_cat"]} · قطة ككلب {r["confusion"]["fp_cat"]}'),
        ("البذرة", str(results["seed"])),
    ]
    out = ['<table class="tbl"><tbody>']
    for k, v in rows:
        cell = v if str(v).startswith("<span") else bidi(esc(v))
        out.append(f'<tr><th style="width:230px">{esc(k)}</th><td class="claim">{cell}</td></tr>')
    out.append('</tbody></table>')
    acc = r["balanced_accuracy"] * 100
    null = results["null_model_accuracy_mean"] * 100
    out.append('<div class="bars" style="margin-top:18px">')
    out.append(f'<div class="barrow"><div class="barlabel"><b>النموذج</b><span class="muted">دقة متوازنة (تحقق داخلي)</span></div>'
               f'<div class="bartrack"><div class="barfill" style="width:{acc:.1f}%"></div><span class="barpct">{acc:.0f}%</span></div></div>')
    out.append(f'<div class="barrow"><div class="barlabel"><b>نموذج صفري</b><span class="muted">علامات مخلوطة</span></div>'
               f'<div class="bartrack"><div class="barfill" style="width:{null:.1f}%;background:#8a6114"></div><span class="barpct">{null:.0f}%</span></div></div>')
    out.append('</div>')
    out.append('<div class="note" style="margin-top:14px">الحد: هذا تمييز نوع من نوع فقط، ولا يقول شيئاً عن المعنى أو السياق أو النية داخل النوع الواحد. المهمة نفسها سمعية سهلة نسبياً، والرقم هنا يثبت أن المسار سليم لا أن النموذج «فهم» إشارة.</div>')
    return "\n".join(out)

def cheetah_block():
    if not cheetah:
        return ""
    a = cheetah["core5"]; b = cheetah["full10"]
    rows_ = [
        ("المجموعة", "قياسات منشورة لنداءات فهد في الأسر (PLOS ONE 2016، S1 Table، CC BY 4.0)"),
        ("المقام (عدد النداءات)", f'{a["n_calls"]} نداءً مقاساً، من {a["n_individuals"]} فرداً، و{len(a["classes"])} أنواع نداء'),
        ("ما تنبأ به النموذج", "نوع النداء فقط؛ وليس سياقاً سلوكياً ولا معنى"),
        ("من أين جاءت الميزات", "قياسات أخذتها الورقة نفسها (مدة، ترددات، أرباع، معدل نبض)؛ لا معالجة صوتية مستقلة من المشروع"),
        ("التقسيم", "خمس طيات مجمّعة حسب الفرد؛ لا يظهر فرد في التدريب والاختبار معاً"),
        ("الميزات الخمس شبه الكاملة", f'دقة متوازنة <span dir="ltr" class="ltrnum">{a["balanced_accuracy"]}</span> · F1 ماكرو <span dir="ltr" class="ltrnum">{a["macro_f1"]}</span> · خلايا معوَّضة {a["missing_cells_imputed"]}'),
        ("الصفري بخلط التسميات (200 خلطة)", f'<span dir="ltr" class="ltrnum">{a["null_permutation_mean"]} ± {a["null_permutation_sd"]}</span>'),
        ("الميزات العشر (كل الجدول)", f'دقة متوازنة <span dir="ltr" class="ltrnum">{b["balanced_accuracy"]}</span> مع تعويض {b["missing_cells_imputed"]} خلية، فسُجّلت كأثر تعويض لا كإنجاز'),
        ("البذرة", str(a["seed"])),
    ]
    out = ['<table class="tbl" style="margin-top:18px"><tbody>']
    for k, v in rows_:
        cell = v if "<span" in str(v) else esc(v)
        out.append(f'<tr><th style="width:230px">{esc(k)}</th><td class="claim">{cell}</td></tr>')
    out.append('</tbody></table>')
    out.append('<div class="note" style="margin-top:14px">الرقم بعد ± هو تشتت توزيع العلامات المخلوطة عبر 200 خلطة، وليس عدم يقين في النموذج ولا مجال ثقة حول الدقة. ونوع النداء ليس سياقاً سلوكياً، فلا يُقرأ هذا الصف كأنه نموذج سياق.</div>')
    if cheetah_cc:
        v = cheetah_cc["variants"]
        out.append(f'<div class="note" style="margin-top:10px">فحص التردد الأساسي بلا تعويض: الحالة الكاملة {cheetah_cc["n_calls_subset"]} نداءً من {cheetah_cc["n_calls_full"]} '
                   f'(تغطية {cheetah_cc["coverage"]*100:.1f}%)، وتُسقط chirr وhiss وpurr بالكامل فيصير المقام أربعة أصناف لا سبعة. '
                   f'داخل هذه المجموعة: f0 وحده <span dir="ltr" class="ltrnum">{v["f0only"]["balanced_accuracy"]}</span> مقابل صفري '
                   f'<span dir="ltr" class="ltrnum">{v["f0only"]["null_permutation_mean"]} ± {v["f0only"]["null_permutation_sd"]}</span>، '
                   f'والميزات الخمس الأخرى <span dir="ltr" class="ltrnum">{v["core5"]["balanced_accuracy"]}</span> أي عند الصدفة. '
                   f'الحدّ: اختيار الحالة الكاملة مرتبط بنوع النداء نفسه، فلا تُقارن هذه الأرقام بالمقام السباعي.</div>')
    return "\n".join(out)

def figures_block():
    figs = [
        ("media/fig-growls-spectrogram.png",
         "طيف زمني محسوب من ملفات PLOS ONE المرفقة: زمجرة كلب صغير، زمجرة كلب كبير في السياق نفسه، وضابط ضجيج براوني. الرسم من إعداد المشروع من الصوت المرخّص، وليس صورة من الورقة."),
        ("media/evidence-ladder.svg",
         "رسم أصلي مفاهيمي: ست درجات من إشارة مرصودة في اتجاه واحد إلى تواصل ثنائي الاتجاه متحقق. الحالة في السجل (20 ديسمبر 2026): الدرجة 1 مسنودة عند الأنواع الثلاثة؛ والدرجة 2 عند الكلب والقط فقط وعلى حدّها الأدنى؛ والدرجة 3 عند الكلب والقط ولا شيء عند السباع؛ والدرجات 4 و5 و6 صفر في كل الأنواع. ليس رسماً بيانياً لبيانات، والتفصيل في docs/03."),
        ("media/fig-status-mix.png",
         "رسم أصلي محسوب في المستودع: توزيع صفوف السجل على الحالات لكل نوع، للإشارات والأدلة. العدّ من ملفات المستودع ويُعاد في كل بناء، ويعدّ صفوفاً لا حيوانات؛ والمقصود أن يُرى كم من السجل مُقاس وكم ما زال وصفياً."),
        ("media/fig-sides.png",
         "رسم أصلي محسوب في المستودع من `data/signals.csv`: جهات القياس لكل نوع — قياس مستقبِل، وقياس بشري أو آلي، وارتباط إنتاج، ووصفي بلا قياس. التصنيف من اسم الصف وحالته لا حكم على جودته، والعدّ صفوف لا حيوانات؛ والغرض أن يُرى أي جهة يغطيها السجل فعلاً."),
        ("media/fig-context-coverage.png",
         "رسم أصلي محسوب في المستودع: يسار عدد صفوف الاستخلاص وصيغ الأنواع لكل عائلة نداء من ملحق المراجعة (CC BY 4.0)، ويمين نتيجة نوع النداء في الفهد على الحالة الكاملة (CC BY 4.0). اليسار عدّ أدبيات لا قياس، واليمين مقامه 4 أصناف لا 7."),
        ("media/protocol-flow.svg",
         "رسم أصلي لمسار الجولة: إشارة واحدة من الإنسان، رد الحيوان مسجّل، ترميز أعمى، ثم قرار مكتوب مسبقاً. التكرار الثاني شرط للنجاح، والرسم يوضح الترتيب لا نتيجة."),
    ]
    out = ['<div class="figgrid">']
    for src, cap in figs:
        out.append(f'<figure class="figwrap"><img src="{esc(src)}" alt="{esc(cap[:80])}"><figcaption class="figcap">{esc(cap)}</figcaption></figure>')
    out.append('</div>')
    return "\n".join(out)

def docs_block():
    docs = [
        ("docs/01-evidence-review.md", "مراجعة الأدلة — النسخة الأولى"),
        ("docs/02-register.md", "سجل الموارد وحقوقها"),
        ("docs/03-protocol.md", "بروتوكول الإشارات المتبادلة 0.1"),
        ("docs/04-ml-plan.md", "خطة التحليل الآلي"),
        ("docs/05-ethics-limits.md", "الأخلاق والقانون والحدود"),
        ("docs/07-ml-log.md", "سجل التحليل الآلي ونتائجه"),
        ("docs/08-log.md", "سجل التغييرات الكامل (يُولَّد آلياً)"),
        ("docs/09-contested-claims.md", "الادعاءات المتنازع عليها"),
        ("docs/10-coding-sheet.md", "ورقة الترميز السلوكي"),
        ("docs/11-preregistration.md", "مسودة تسجيل مسبق (غير مسجّلة)"),
        ("docs/12-ethics-package.md", "ملف الأخلاق للمراجعة المؤسسية"),
        ("docs/13-audit.md", "التدقيق الآلي: كل رقم يطابق ملفه الخام"),
        ("media/CREDITS.md", "نسب كل ملف وسائط"),
    ]
    out = ['<ul class="doclist">']
    for path, label in docs:
        out.append(f'<li><a href="https://github.com/NxEG/animal-signals/blob/main/{esc(path)}" target="_blank" rel="noopener">{esc(label)}</a>'
                   f'<span class="mono"> {esc(path)}</span></li>')
    out.append('</ul>')
    return "\n".join(out)

def clips_block():
    if not clips:
        return ""
    out = ['<table class="tbl"><thead><tr><th>الملف</th><th>المدة</th><th>مستوى الإشارة (RMS)</th><th>مركز الطيف</th><th>تردد الذروة</th><th>دورية (تشخيص)</th></tr></thead><tbody>']
    for c in clips:
        out.append(
            f'<tr><td class="mono">{esc(c["file"])}</td><td>{c["seconds"]} ث</td>'
            f'<td><span dir="ltr" class="ltrnum">{c["rms"]:.4f}</span></td>'
            f'<td>{int(c["spectral_centroid_hz"])} هرتز</td>'
            f'<td>{c["peak_freq_hz"]} هرتز</td>'
            f'<td><span dir="ltr" class="ltrnum">{c.get("periodicity_diagnostic", 0):.2f}</span></td></tr>'
        )
    out.append('</tbody></table>')
    out.append('<div class="note" style="margin-top:14px">هذه الأرقام وصفية فقط: الملفات من مسجّلات ومسافات وأجهزة مختلفة، ولم تُطبَّع، فلا تصلح للمقارنة كدليل، ولا يجوز استنتاج حجم الحيوان ولا مسافة التسجيل ولا معنى الإشارة منها. عمود «الدورية» تشخيص حسابي: حاولنا به تقدير تردد أساسي، لكنه أعطى الضابط الضجيجي 0.97 مقابل 0.93 لزئير الأسد، أي أنه لا يفرّق بين نغمة وضجيج منخفض التردد، فحُذف التردد الأساسي من الجدول بدل نشره وهو غير موثوق. قيمتها أن المسار يحسبها بنفسه من الصوت المرخّص، ويمكن لأي قارئ إعادة تشغيل السكربت والحصول على الأرقام نفسها.</div>')
    return "\n".join(out)

def evidence_table():
    out = ['<div class="tablewrap"><table class="tbl"><thead><tr><th>#</th><th>النوع</th><th>القناة</th><th>الإشارة</th><th>الادعاء</th><th>الحالة</th><th>المصدر</th></tr></thead><tbody>']
    for e in evidence:
        out.append(
            f'<tr><td class="mono">{esc(e["id"])}</td><td>{esc(e["species"])}</td><td>{esc(e["modality"])}</td>'
            f'<td><b>{esc(e["signal"])}</b></td><td class="claim">{bidi(esc(e["claim"]))}</td>'
            f'<td><span class="chip" style="background:{color(e["status"])}">{esc(e["status"])}</span></td>'
            f'<td class="mono">{esc(e["source_ids"]).replace(" ", " · ")}</td></tr>'
        )
    out.append('</tbody></table></div>')
    return "\n".join(out)

def register_table():
    out = ['<div class="tablewrap"><table class="tbl"><thead><tr><th>#</th><th>المورد</th><th>النوع</th><th>نطاق الترخيص</th><th>الترخيص المقروء</th><th>الاستخدام المخطط</th><th>قرأت الترخيص</th></tr></thead><tbody>']
    for r in register:
        mark = "✓" if r["checked"].strip() == "نعم" else "—"
        out.append(
            f'<tr><td class="mono">{esc(r["id"])}</td><td><b>{esc(r["name"])}</b></td><td>{esc(r["kind"])}</td>'
            f'<td class="mono">{bidi(esc(r["scope"]))}</td><td class="claim">{bidi(esc(r["license"]))}</td>'
            f'<td class="claim">{bidi(esc(r["use"]))}</td><td class="mono">{mark}</td></tr>'
        )
    out.append('</tbody></table></div>')
    return "\n".join(out)

def sources_table():
    out = ['<div class="tablewrap"><table class="tbl"><thead><tr><th>#</th><th>المصدر</th><th>الدورية والسنة</th><th>النوع</th><th>ما قرأته</th><th>الرابط</th></tr></thead><tbody>']
    for s in sources:
        label = {"نعم": "النص كاملاً", "جزئي": "جزءاً منه", "لا": "العنوان فقط"}.get(s["verified"].strip(), s["verified"])
        out.append(
            f'<tr><td class="mono">{esc(s["id"])}</td><td><b>{esc(s["short"])}</b><div class="sub">{esc(s["title"])}</div></td>'
            f'<td>{esc(s["venue"])} · {esc(s["year"])}</td><td>{esc(s["type"])}</td>'
            f'<td>{esc(label)}</td>'
            f'<td><a href="{esc(s["url"])}" target="_blank" rel="noopener">فتح</a></td></tr>'
        )
    out.append('</tbody></table></div>')
    return "\n".join(out)

RECENT_LOG = 25

def write_log_archive():
    """يكتب السجل الكامل إلى docs/08-log.md حتى تبقى الصفحة قابلة للقراءة."""
    items = sorted(state["log"], key=lambda x: x["t"], reverse=True)
    out = ["# سجل التغييرات الكامل", "",
           "هذا الملف يُولَّد آلياً من `data/state.json` عند كل بناء، ولا يُحرَّر يدوياً. "
           f"عدد المدخلات الآن {len(items)}، والصفحة الرئيسية تعرض أحدث {RECENT_LOG} منها فقط.", ""]
    for it in items:
        out.append(f"## {it['t'][:16].replace('T', ' ')} — {it['title']}")
        out.append("")
        out.append(it["body"])
        out.append("")
    with open(os.path.join(BASE, "docs", "08-log.md"), "w", encoding="utf-8") as f:
        f.write(bidi_html("\n".join(out)))

def log_timeline():
    items = sorted(state["log"], key=lambda x: x["t"], reverse=True)
    out = ['<ol class="log">']
    for item in items[:RECENT_LOG]:
        out.append(f'<li><div class="logt mono">{esc(item["t"][:16].replace("T"," "))}</div>'
                   f'<div class="logtitle">{esc(item["title"])}</div>'
                   f'<div class="logbody">{esc(item["body"])}</div></li>')
    out.append('</ol>')
    if len(items) > RECENT_LOG:
        out.append(f'<div class="note">هذه أحدث {ar(RECENT_LOG)} مدخلة من {ar(len(items))}. '
                   f'<a href="https://github.com/NxEG/animal-signals/blob/main/docs/08-log.md" target="_blank" rel="noopener">السجل الكامل هنا</a>.</div>')
    return "\n".join(out)

KPI = [
    ("مهام البحث المكتبي", f"{ar(ms_done)} من {ar(ms_total)}", "عدّاد مهام محددة، كل واحدة قابلة للتحقق"),
    ("جولات تحقق مع حيوان", f"٠ من {ar(state['live']['total'])}", "لم تُنفذ أي جولة، والصفر مقصود"),
    ("مصادر في السجل", str(len(sources)), f"{n_full} مقروء كاملاً · {n_part} جزئي · {n_title} عنوان فقط"),
    ("صفوف أدلة", str(len(evidence)), "كل صف بمصدر وحالة"),
    ("موارد مرشحة", str(len(register)), f"منها {n_lic} قرأت نص ترخيصها"),
    ("أنواع مغطاة", "3", "كلاب، قطط، سباع"),
    ("تقارير مسلّمة", str(state.get("reports_delivered", 0)), "خارج عدّاد مهام البحث"),
]
kpi_html = "\n".join(
    f'<div class="kpi"><div class="kval">{esc(v)}</div><div class="klab">{esc(k)}</div>'
    f'<div class="ksub">{esc(sub)}</div></div>' for k, v, sub in KPI
)


# ---------- صفحة الإشارات والأصوات ومعانيها ----------
SIG_CSS = """
.num-run{direction:ltr;unicode-bidi:isolate-override}
:root{--ink:#1d2a24;--muted:#5b6b62;--line:#e3dcc9;--bg:#fbf8f0;--gold:#b8862b}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:"Segoe UI",Tahoma,Arial,sans-serif;line-height:1.75}
.wrap{max-width:1080px;margin:0 auto;padding:22px 18px 60px}
header.hero{background:linear-gradient(135deg,#0f6b4f 0%,#0b4c39 55%,#123b30 100%);background-color:#0f6b4f;color:#fbf7ef;border-radius:22px;padding:30px 26px}
header.hero h1{margin:0 0 6px;font-size:27px}
header.hero p{margin:0;font-size:16.5px;max-width:880px;color:#ffffff}
header.hero .meta{margin-top:14px;display:flex;flex-wrap:wrap;gap:14px;font-size:13.5px;color:#f0d9a8}
header.hero a{color:#f0d9a8;font-weight:700;text-decoration:none}
section{margin-top:26px}
h2{font-size:20px;margin:0 0 6px}
h3{font-size:17px;margin:20px 0 6px;color:#0b4c39}
.lead{margin:0 0 12px;color:var(--muted);font-size:14.5px}
.note{background:#f4eeda;border-inline-start:4px solid var(--gold);padding:13px 15px;border-radius:10px;font-size:14.5px}
.tablewrap{overflow-x:auto;margin:0 -4px}
img{max-width:100%;height:auto}
table.tbl{width:100%;border-collapse:collapse;font-size:13.6px;min-width:820px}
table.tbl th{text-align:right;font-size:12.5px;color:#3b4d45;border-bottom:2px solid var(--line);padding:9px 6px;white-space:nowrap}
table.tbl td{border-bottom:1px solid #ebe4d4;padding:10px 6px;vertical-align:top}
table.tbl tr:hover td{background:#faf5e8}
.chip{display:inline-block;color:#fff;border-radius:999px;padding:2px 10px;font-size:12px;white-space:nowrap}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12px;color:#46574f}
.legend{display:flex;flex-wrap:wrap;gap:12px;margin-top:10px;font-size:13px;color:var(--muted)}
.legend i{display:inline-block;width:11px;height:11px;border-radius:3px;margin-inline-end:5px}
footer{margin-top:34px;color:var(--muted);font-size:13px;text-align:center}
a{color:#0b5c43;font-weight:600}
ul{padding-inline-start:20px}
li{margin:6px 0}
"""

def signal_rows(group):
    out = ['<div class="tablewrap"><table class="tbl"><thead><tr><th>#</th><th>الإشارة</th><th>القناة</th><th>الشكل والوصف</th><th>السياق</th><th>المعنى الموثق</th><th>المصدر</th><th>قوة الدليل</th></tr></thead><tbody>']
    for r in signals:
        if r["group"] != group:
            continue
        out.append(
            f'<tr><td class="mono">{esc(r["id"])}</td><td><b>{esc(r["signal"])}</b></td><td>{esc(r["modality"])}</td>'
            f'<td>{esc(r["form"])}</td><td>{esc(r["context"])}</td><td>{esc(r["meaning"])}</td>'
            f'<td class="mono">{esc(r["sources"])}' + (f'<div class="sub" style="margin-top:4px">مصادر مساندة: {esc(r.get("support",""))}</div>' if (r.get("support") or "").strip() else "") + '</td>'
            f'<td><span class="chip" style="background:{color(r["status"])}">{esc(r["status"])}</span></td></tr>'
        )
    out.append('</tbody></table></div>')
    return "\n".join(out)

def compare_rows():
    out = ['<div class="tablewrap"><table class="tbl"><thead><tr><th>نوع الإشارة</th><th>الكلب</th><th>القط</th><th>السنوريات الكبيرة</th><th>المتشابه</th><th>المختلف</th><th>قوة الدليل</th></tr></thead><tbody>']
    for r in compare:
        out.append(
            f'<tr><td><b>{esc(r["topic"])}</b></td><td>{esc(r["dog"])}</td><td>{esc(r["cat"])}</td>'
            f'<td>{esc(r["bigcats"])}</td><td>{esc(r["same"])}</td><td>{esc(r["diff"])}</td>'
            f'<td><span class="chip" style="background:{color(r["status"])}">{esc(r["status"])}</span></td></tr>'
        )
    out.append('</tbody></table></div>')
    return "\n".join(out)

def signals_counts():
    c = {}
    for r in signals:
        c[r["status"]] = c.get(r["status"], 0) + 1
    return c


def measurement_sides():
    """خريطة ما يقيسه السجل فعلاً: جهة المستقبِل، جهة الإنتاج، قياس بشري، وصف.
    التصنيف من اسم الصف وحالته ومحوره، لا حكماً على جودته."""
    human = ("استقبال بشري", "ترميز خبراء", "حكم مستمعين", "شمّ بشري", "مُرمَّز", "مرمّز", "ترميز بشري", "قياس بشري", "مصنّف", "بشرياً", "بالأذن", "تصنيف آلي")
    recv = ("استقبال", "استجابة")
    cats = ["قياس مستقبِل", "قياس بشري/آلي", "ارتباط إنتاج", "وصفي بلا قياس"]
    grid = {g: {c: 0 for c in cats} for g in ("كلب", "قط", "سباع")}
    for r in signals:
        name = r["signal"]
        if "استقبال بشري" in name:
            k = "قياس بشري/آلي"
        elif any(m in name for m in recv):
            k = "قياس مستقبِل"
        elif any(m in name for m in human):
            k = "قياس بشري/آلي"
        elif r["status"].strip() == "وصفي":
            k = "وصفي بلا قياس"
        else:
            k = "ارتباط إنتاج"
        grid[r["group"]][k] += 1
    rows = []
    for g in ("كلب", "قط", "سباع"):
        cells = "".join(f'<td style="text-align:center;{"font-weight:700;color:#0b4c39" if grid[g][c] else "color:#b9b1a0"}">{grid[g][c]}</td>' for c in cats)
        rows.append(f'<tr><td><b>{esc(g)}</b></td>{cells}<td style="text-align:center"><b>{sum(grid[g].values())}</b></td></tr>')
    heads = "".join(f"<th>{esc(c)}</th>" for c in cats)
    return ('<div class="tablewrap"><table class="tbl"><thead><tr><th>النوع</th>' + heads + '<th>المجموع</th></tr></thead><tbody>'
            + "".join(rows) + '</tbody></table></div>')


def row_source_ids(r):
    """مصادر صف واحد: اتحاد معرّفات S في عمود إسناده وفي صفوف الأدلة التي يشير إليها."""
    import re as _re
    ev_by = {e["id"]: e for e in evidence}
    src_ids = {s["id"] for s in sources}
    ids = set(_re.findall(r"S\d{2,3}", r["sources"]))
    for e in _re.findall(r"E\d{2,3}", r["sources"]):
        if e in ev_by:
            ids |= set(_re.findall(r"S\d{2,3}", ev_by[e]["source_ids"]))
    return ids & src_ids


def row_labs(r):
    """المختبرات المسجّلة لمصادر الصف. الفارغ = غير متحقق، ولا يُحتسب استقلالاً."""
    src_lab = {s["id"]: (s.get("lab") or "").strip() for s in sources}
    return {src_lab.get(i, "") for i in row_source_ids(r)} - {""}


def replication_counts():
    """ثلاث حالات لكل صف: مصدر واحد؛ أكثر من مصدر بمختبرات مختلفة؛ أكثر من مصدر من مختبر واحد أو باستقلال غير متحقق."""
    grid = {g: {"one": 0, "indep": 0, "same": 0} for g in ("كلب", "قط", "سباع")}
    for r in signals:
        n = len(row_source_ids(r))
        if n <= 1:
            grid[r["group"]]["one"] += 1
        elif len(row_labs(r)) >= 2:
            grid[r["group"]]["indep"] += 1
        else:
            grid[r["group"]]["same"] += 1
    return grid


def most_tested():
    """ترتيب آلي للصفوف التي تقف على أكثر من مختبر مستقل، بالعدد ثم بعدد المصادر."""
    import re as _re
    src_lab = {s["id"]: (s.get("lab") or "").strip() for s in sources}
    byid = {s["id"]: s for s in sources}
    items = []
    for r in signals:
        labs = row_labs(r)
        if len(labs) < 2:
            continue
        items.append((len(labs), len(row_source_ids(r)), r, labs))
    items.sort(key=lambda x: (-x[0], -x[1], x[2]["id"]))
    out = ['<section><h2>أكثر الإشارات تعرّضًا للاختبار</h2>',
           f'<p class="lead">ترتيب آلي لا تحريري: الصفوف التي يقف كل منها على <b>{len(items)}</b> صفاً من سجلنا على مصدرين من مختبرين مستقلين على الأقل، '
           'بالعدد ثم بعدد المصادر. الصفوف هنا ليست «أقوى» بالضرورة؛ هي فقط الأكثر تعرّضًا لاختبار من جهة مستقلة. '
           'والترتيب يُحسب من عمود المختبر لكل مصدر، وما لم يُتحقق من مختبره لا يدخل الترتيب.</p>',
           '<div class="tablewrap"><table class="tbl"><thead><tr><th>#</th><th>الإشارة</th><th>النوع</th>'
           '<th>المختبرات المستقلة</th><th>المصادر</th><th>قوة الدليل</th></tr></thead><tbody>']
    for n, k, r, labs in items:
        names = " · ".join(f'{esc(byid[i]["short"])} <span class="mono" style="font-size:11px">— {esc(src_lab[i])}</span>'
                           for i in sorted(row_source_ids(r)) if src_lab.get(i))
        out.append(f'<tr><td class="mono">{esc(r["id"])}</td><td><b>{esc(r["signal"])}</b></td><td>{esc(r["group"])}</td>'
                   f'<td>{names}</td><td style="text-align:center">{k}</td>'
                   f'<td><span class="chip" style="background:{color(r["status"])}">{esc(r["status"])}</span></td></tr>')
    out.append('</tbody></table></div></section>')
    return "".join(out)


def replication_block():
    grid = replication_counts()
    one = sum(grid[g]["one"] for g in grid)
    indep = sum(grid[g]["indep"] for g in grid)
    same = sum(grid[g]["same"] for g in grid)
    total = one + indep + same
    rows_ = []
    for g in ("كلب", "قط", "سباع"):
        a, b, c = grid[g]["one"], grid[g]["indep"], grid[g]["same"]
        rows_.append(f'<tr><td><b>{esc(g)}</b></td><td style="text-align:center">{a}</td>'
                     f'<td style="text-align:center;{"font-weight:700;color:#0b4c39" if b else "color:#b9b1a0"}">{b}</td>'
                     f'<td style="text-align:center;{"color:#7a6a3a" if c else "color:#b9b1a0"}">{c}</td>'
                     f'<td style="text-align:center"><b>{a + b + c}</b></td></tr>')
    table = ('<div class="tablewrap"><table class="tbl"><thead><tr><th>النوع</th><th>مصدر واحد</th>'
             '<th>مصدران بمختبرين مستقلين</th><th>أكثر من مصدر من مختبر واحد</th><th>المجموع</th></tr></thead><tbody>'
             + "".join(rows_) + '</tbody></table></div>')
    lead = (f'<p class="lead">العدّ على مستوى المختبر لا الورقة: <b>{one} من {total}</b> صفاً يقف على مصدر واحد، '
            f'و<b>{indep}</b> صفاً فقط على مصدرين من مختبرين مستقلين، و<b>{same}</b> صفاً على أكثر من ورقة من '
            'المختبر نفسه. والاستقلال يُقرأ من المؤلف أو الانتماء المسجّل في عمود المختبر لكل مصدر، وما لم يُتحقق '
            'منه يبقى فارغاً ولا يُحتسب استقلالاً. والغرض أن يُرى حجم ما لم يُعَد قياسه بعد.</p>')
    fig = ('<figure class="figwrap"><img src="media/fig-replication.png" alt="How many independent groups each row rests on">'
           '<figcaption class="figcap">رسم أصلي محسوب في المستودع من `data/signals.csv` و`data/evidence.csv` '
           'و`data/sources.csv`: كم صفاً يقف على مصدر واحد، وكم على مختبرين مستقلين، وكم على أكثر من ورقة من مختبر '
           'واحد، لكل نوع. العدّ صفوف لا حيوانات ولا دراسات.</figcaption></figure>')
    return '<section><h2>كم صفاً يقف على أكثر من مختبر</h2>' + lead + table + fig + '</section>'


def species_summary():
    order = ["مُثبت", "مُثبت بحدود", "مُرجّح", "مُرجّح جزئياً", "قيد التحقق", "وصفي", "غير مُثبت", "مؤجل", "غير مدروس"]
    groups = ["كلب", "قط", "سباع"]
    grid = {g: {} for g in groups}
    for r in signals:
        grid[r["group"]][r["status"]] = grid[r["group"]].get(r["status"], 0) + 1
    heads = "".join(f"<th>{esc(k)}</th>" for k in order)
    rows = []
    for g in groups:
        cells = []
        for k in order:
            n = grid[g].get(k, 0)
            cells.append(f'<td style="text-align:center;{"font-weight:700;color:#0b4c39" if n else "color:#b9b1a0"}">{n}</td>')
        total = sum(grid[g].values())
        rows.append(f'<tr><td><b>{esc(g)}</b></td>{"".join(cells)}<td style="text-align:center"><b>{total}</b></td></tr>')
    return ('<div class="tablewrap"><table class="tbl"><thead><tr><th>النوع</th>'
            + heads + '<th>المجموع</th></tr></thead><tbody>' + "".join(rows) + '</tbody></table></div>')


def top_three():
    import re as _re
    picks = {"كلب": ["D15", "D25", "D33"], "قط": ["C14", "C35", "C33"], "سباع": ["B16", "B30", "B31"]}
    byid = {r["id"]: r for r in signals}
    def first_clause(txt, cap=190):
        parts = _re.split(r"(?<=[؛.])", txt)
        out = ""
        for part in parts:
            if len(out) + len(part) > cap and out:
                break
            out += part
        out = out.strip()
        if out.count("(") > out.count(")"):
            cut = out.rfind("(")
            if cut > 40:
                out = out[:cut].rstrip(" ،؛")
        return out + ("…" if len(out) < len(txt.strip()) else "")
    _all = [i for ids in picks.values() for i in ids]
    _single = sum(1 for i in _all if i in byid and len(row_source_ids(byid[i])) <= 1)
    _searched = sum(1 for i in _all if i in byid and 'بحثت في' in (byid[i].get('note') or ''))
    _searched = sum(1 for i in _all if i in byid and 'بحثت في' in (byid[i].get('note') or ''))
    if _single == len(_all):
        _lead = (f'<b>وكل صف هنا ({_single} من {len(_all)}) يقف على مصدر واحد من مختبر واحد حتى الآن؛ '
                 'الرقم جنب كل سطر يقول على كم مصدر وكم مختبر يقف الصف.</b> «أقوى» هنا نسبةً إلى جدولنا لا إلى المجال. ')
    else:
        _lead = (f'<b>{_single} من {len(_all)} صف هنا تقف على مصدر واحد من مختبر واحد، والباقي صار له مختبر مستقل؛ '
                 'الرقم جنب كل سطر يقول على كم مصدر وكم مختبر يقف الصف.</b> «أقوى» هنا نسبةً إلى جدولنا لا إلى المجال. ')
    note = (f'<p class="lead" style="margin-top:-4px">' + _lead +
            f'و({_searched} من {len(_all)}) من صفوف الصندوق ملاحظتها تحمل بحثاً مؤرخاً عن تكرار من مختبر مستقل لم يجده. '
            'أغلب صفوف الصندوق دراسة واحدة، وده أقوى ما عندنا حاليًا مش أقوى ما في الأدبيات.</p>')
    out = [note, '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px">']
    for grp, ids in picks.items():
        items = []
        for i in ids:
            r = byid.get(i)
            if not r:
                continue
            tag = "قياس مستقبِل" if any(k in r["signal"] for k in ("استقبال", "استجابة", "مستقبِل", "مستقبل")) else "ارتباط إنتاج"
            nsrc = len(row_source_ids(r))
            nlab = len(row_labs(r))
            if nsrc <= 1:
                srctxt = "مصدر واحد (مختبر واحد)"
            elif nlab >= 2:
                srctxt = f"{nsrc} مصادر من {nlab} مختبرين مستقلين"
            else:
                srctxt = f"{nsrc} مصادر من مختبر واحد"
            items.append(f'<li style="margin-bottom:10px"><b>{esc(r["signal"])}</b>'
                         f'<div class="sub"><span class="mono" style="font-size:11px;color:#7a6a3a">{tag}</span>'
                         f' · <span style="font-size:11px;color:#7a6a3a">{esc(srctxt)}</span></div>'
                         f'<div class="sub">{esc(first_clause(r["meaning"]))}</div>'
                         f'<div class="sub">{esc(r["id"])} · {esc(r["sources"])}</div></li>')
        out.append(f'<div style="border:1px solid #e2d9c6;border-radius:14px;padding:12px 14px;background:#fdfbf5">'
                   f'<h3 style="margin:0 0 8px">{esc(grp)}</h3><ul style="margin:0;padding-inline-start:18px">{"".join(items)}</ul></div>')
    out.append('</div>')
    return "".join(out)

def signals_page():
    c = signals_counts()
    order = ["مُثبت", "مُثبت بحدود", "مُرجّح", "مُرجّح جزئياً", "قيد التحقق", "وصفي", "غير مُثبت", "مؤجل", "غير مدروس"]
    chips = "".join(f'<span class="chip" style="background:{color(k)};margin-inline-end:6px">{esc(k)} {c.get(k,0)}</span>' for k in order)
    total = len(signals)
    legend = "".join(f'<span><i style="background:{color(k)}"></i>{esc(k)}</span>' for k in order)
    head = '<!DOCTYPE html>\n<html lang="ar" dir="rtl">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>الإشارات والأصوات ومعانيها — ' + esc(state["project"]) + '</title>\n\n<meta name="description" content="كل إشارة مسجّلة في هذا المشروع: شكلها، والسياق الذي تظهر فيه، والمعنى الموثق لها، ومصدره، وقوة دليلها.">\n<link rel="canonical" href="https://nxeg.github.io/animal-signals/signals.html">\n<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1">\n<meta property="og:type" content="website">\n<meta property="og:site_name" content="أدوات ومواقع أحمد عاشور">\n<meta property="og:locale" content="ar_AR">\n<meta property="og:url" content="https://nxeg.github.io/animal-signals/signals.html">
<meta property="og:image" content="https://nxeg.github.io/animal-signals/assets/img/og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="مختبر إشارات الحيوان — متتبع بحثي">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="https://nxeg.github.io/animal-signals/assets/img/og.png">
\n<meta property="og:title" content="الإشارات والأصوات ومعانيها — ' + esc(state["project"]) + '">\n<meta property="og:description" content="كل إشارة مسجّلة في هذا المشروع: شكلها، والسياق الذي تظهر فيه، والمعنى الموثق لها، ومصدره، وقوة دليلها.">\n<meta name="twitter:card" content="summary_large_image">\n<meta name="twitter:title" content="الإشارات والأصوات ومعانيها — ' + esc(state["project"]) + '">\n<meta name="twitter:description" content="كل إشارة مسجّلة في هذا المشروع: شكلها، والسياق الذي تظهر فيه، والمعنى الموثق لها، ومصدره، وقوة دليلها.">\n<script type="application/ld+json">' + LD_SIGNALS_JSON + '</script>\n<style>' + SIG_CSS + '</style>\n</head>\n<body>\n<div class="wrap">'
    hero = ('<header class="hero"><h1>الإشارات والأصوات ومعانيها</h1>'
            '<p>كل إشارة مسجّلة في هذا المشروع: شكلها، والسياق الذي تظهر فيه، والمعنى الموثق لها، ومصدره، وقوة دليلها. الصفحة تُبنى آلياً من <span class="mono">data/signals.csv</span> و<span class="mono">data/signal_compare.csv</span>، فكل صف هنا يقابل صفاً في جدول الأدلة.</p>'
            f'<div class="meta"><span>{total} إشارة مسجّلة</span>'
            f'<span>آخر تحديث: {bidi(esc(state["updated"][:16].replace("T"," ")))}</span>'
            '<span><a href="index.html">← الصفحة الرئيسية</a></span>'
            '<span><a href="https://github.com/NxEG/animal-signals">المستودع على GitHub</a></span></div></header>')
    _g = replication_counts()
    _one = sum(_g[g]["one"] for g in _g)
    _ind = sum(_g[g]["indep"] for g in _g)
    _tot = sum(sum(_g[g].values()) for g in _g)
    topnote = ('<section><div class="note"><b>حجم الأدلة أولاً:</b> '
               f'<b>{_one} من {_tot}</b> صفاً في هذا السجل يقف على مصدر واحد من مختبر واحد، و<b>{_ind}</b> صفاً فقط '
               'على مصدرين من مختبرين مستقلين. أي أن معظم ما هنا قيس مرة واحدة، والاستقلال يُعدّ على مستوى المختبر '
               'لا الورقة (التفصيل في قسم «كم صفاً يقف على أكثر من مختبر»).</div></section>')
    rule = ('<section><div class="note"><b>القاعدة الحاكمة:</b> أي صف دليله قياس لاستقبال بشري (حكم مستمعين) أو لترميز خبراء مكتوب ذلك في اسم الإشارة نفسه، ولا يُحسب دليلاً على معنى الإشارة عند الحيوان. '
            'ودرجة كل صف تُقرأ من سلّم الادعاء ذي الست درجات في البروتوكول: أعلى ما يصل إليه السجل اليوم الدرجة الثالثة (ارتباط بسلوك لاحق)، ولا صف يصل إلى محتوى دلالي. '
            'ولا ادعاء في هذه الصفحة بأن حيواناً «يفهم جملة كاملة». أعلى ما تسنده الأدلة المقروءة هنا: تمييز كلمة واحدة أو اسم، واستجابات مرتبطة بكلمة واحدة، وتركيبات زرّين غير عشوائية لا تُثبت تركيب معنى. وكل إشارة بلا دراسة مساندة مكتوب عليها «غير مدروس» أو «مؤجل» مع السبب.</div>'
            f'<div style="margin-top:14px">{chips}</div><div class="legend">{legend}</div></section>')
    guide = ('<section><h2>كيف تُقرأ الحالة</h2><ul class="lead">'
             '<li><b>مُثبت:</b> قياس منشور قرأت متنه، وحدوده مكتوبة في الصف.</li>'
             '<li><b>مُثبت بحدود:</b> قياس سليم داخل حدوده المذكورة، وليس ادعاء معنى.</li>'
             '<li><b>مُرجّح / مُرجّح جزئياً:</b> دليل غير حاسم، أو قراءة جزئية لسؤال أوسع.</li>'
             '<li><b>وصفي:</b> وصف أدبيات بلا قياس، ويبقى وصفياً حتى يأتي قياس ولو تكرر في عدة مصادر.</li>'
             '<li><b>غير مُثبت / مؤجل / قيد التحقق:</b> ما لا يسنده دليل منشور، أو ما ينتظر مصدراً أو وصولاً.</li>'
             '</ul><p class="lead">وشدة الحالة لا تحدد درجة الادعاء: درجة كل صف (<span class="num-run">1–6</span>) تُقرأ من سلّم الادعاء في البروتوكول، وصف قد يكون «مُثبت بحدود» وهو في الدرجة الأولى.</p></section>')
    tops = ('<section><h2>أقوى ما نعرفه عند كل نوع</h2><p class="lead">ثلاثة صفوف لكل نوع، وكل سطر موسوم بنوع القياس: «قياس مستقبِل» حين قيس ما يفعله الحيوان حين يستقبل إشارة، و«ارتباط إنتاج» حين قيس ارتباط شكل الإشارة بسياق إنتاجها بلا مستقبِل مُختبر. وأُعطيت الأولوية للصفوف التي تقيس جهة المستقبِل وللأحدث. الاختيار تحريري لا ترتيب آلي، والمعنى مقطوع في كل سطر ويُقرأ كاملاً في الجدول، ومع كل سطر عدد المصادر التي يقف عليها الصف حتى لا يُقرأ «أقوى ما نعرفه» كأنه معاد القياس.</p>'
            + top_three() + '</section>')
    tested = most_tested()
    sides = ('<section><h2>ما يقيسه السجل فعلاً</h2><p class="lead">كل صف يُصنَّف مرة واحدة بحسب ما قيس فيه: «قياس مستقبِل» حين قيس ما يفعله الحيوان حين يستقبل إشارة، و«قياس بشري/آلي» حين كان المقياس مستمعين أو مرمّزين أو مصنّفاً، و«ارتباط إنتاج» حين قيس ارتباط شكل الإشارة بسياق إنتاجها، و«وصفي بلا قياس». التصنيف من اسم الصف وحالته، لا حكم على جودته، والغرض أن يُرى أي جهة يغطيها السجل فعلاً.</p>' + measurement_sides() + '</section>')
    repl = replication_block()
    summ = ('<section><h2>توزيع قوة الدليل حسب النوع</h2><p class="lead">أين يقف الدليل عند كل نوع. الأرقام محسوبة من الملف نفسه، والخلايا الفارغة تعني صفراً.</p>' + species_summary() + '</section>')
    t1 = ('<section><h2>1. الإشارات: الشكل والسياق والمعنى</h2>'
          '<p class="lead">المعنى الموثق مكتوب بحدوده: ما قيس، وعلى من، وبأي عينة. الصفوف التي لا مصدر لها تقول ذلك صراحة.</p>'
          '<h3>الكلب</h3>' + signal_rows("كلب") + '<h3>القط</h3>' + signal_rows("قط") +
          '<h3>السنوريات الكبيرة</h3>' + signal_rows("سباع") + '</section>')
    t2 = ('<section><h2>2. جدول المقارنة بين الكلب والقط والسنوريات الكبيرة</h2>'
          '<p class="lead">نفس نوع الإشارة في الأنواع الثلاثة: أين يتشابه الوصف وأين يختلف، وحالة الدليل في كل صف. الفراغات مكتوبة صراحة لا تُملأ بالحدس.</p>'
          + compare_rows() + '</section>')
    t3 = ('<section><h2>3. تكوين تسلسلات لها معنى: ما تقوله الأدلة فعلاً</h2>'
          '<p class="lead">ثلاثة مسارات قُرئت بالكامل، وكل واحد بمقامه وحدوده.</p>'
          '<h3>أ) تركيبات أزرار الكلمات (S03 وS04)</h3><ul>'
          '<li>194,901 حدث ضغط من 152 كلباً لها 200 تفاعل أو أكثر، منها 56,676 (⁦29.08%⁩) تركيبات متعددة الأزرار، مقابل 65,682 حدث ضغط من المالكين.</li>'
          '<li>لا تكرار أعمى لضغطات المالك: ⁦β = 0.014⁩. وشبكات التركيبات غير عشوائية: مؤشر العشوائية الأكثر شيوعاً ⁦−0.84⁩ مقابل نحو صفر للشبكات العشوائية.</li>'
          '<li>تركيبات بعينها تتكرر على مستوى السكان مع اختلاف تخطيط الأزرار بين الكلاب، مثل «الطعام + المكافأة» و«الاسم + يريد».</li>'
          '<li>وفي تجربة مستقلة مسجّلة مسبقاً على 30 كلباً حضورياً و29 كلباً عبر علم المواطن: سلوك اللعب والخروج أعلى بنحو سبعة أضعاف في حالتهما، ولا أثر حاسم لكلمة الطعام، ولا فرق بين ضغط المالك وشخص غريب لا يعرف الزر.</li>'
          '<li>الحدود: التحليل تجاهل ترتيب الأزرار، والإبلاغ من المالكين قد يكون انتقائياً، والتباين بين الأفراد كبير وبعض الشبكات قريب من العشوائية. والمؤلفون أنفسهم يقولون إن مسألة المرجع خارج نطاق الورقة.</li>'
          '<li>الخلاصة: دليل على أن الضغطات ليست عشوائية ولا مجرد تقليد، وليس دليلاً على تركيب معنى من ترتيب الرموز.</li></ul>'
          '<h3>ب) بنية نوبة زئير الأسد (S09)</h3><ul>'
          '<li>1416 نداءً من 27 ملفاً لـ9 محطات في متنزّه نيريري: 197 أنيناً، و211 زئيراً كاملاً، و195 زئيراً وسيطاً، و813 خرخرة.</li>'
          '<li>النوبة تُوصف بترتيب متكرر: أنين في البداية، ثم زئير كامل، ثم زئير وسيط، ثم خرخرة. ودقة التصنيف ⁦84.7%⁩ بنموذج تسلسلي و⁦95.4%⁩ بتجميع بسيط بعد استبعاد الأنين يدوياً.</li>'
          '<li>الحدود: لا تصنيفات سياق سلوكي في هذه العينة، ولم تصدر أنثى زئيراً، والتمييز بين أنواع نداء لا بين أفراد. والترتيب نفسه لم يُختبر كحامل معنى: لا تجربة تعرض ترتيباً مقلوباً وتسأل هل يتغير الرد.</li></ul>'
          '<h3>ج) أنواع نداء الفهد حسب السياق (S19)</h3><ul>'
          '<li>8120 نداءً لـ13 فهداً بالغاً في أربع حدائق، في 7 أنواع و8 سياقات.</li>'
          '<li>أربعة أنواع مرتبطة بسياق بأكثر من ⁦65%⁩ من الحالات: chirr في المغازلة، وgrowl وhowl وhiss في السياق الهجومي. والمواء ظهر في السياقات الثمانية.</li>'
          '<li>الحدود: الارتباط إحصائي وصفي في الأسر، ولا يُختبر إن كان الحيوان يقرأ السياق من النداء، ولا إن كان تسلسل النداءات نفسه يحمل معنى.</li></ul>'
          '<h3>د) إشارات متعددة في الوقت نفسه (صوت + جسم)</h3><ul>'
          '<li>أقرب دليل مقروء عند الكلب هو مطابقة الزمجرة بصورة الحجم: 20 من 24 كلباً نظروا أولاً للصورة المطابقة (p = 0.0015)، والضوابط الثلاث بلا انحياز. وهذا اختبار عبر حاستين، لا تسلسل إشارات يصدره الحيوان.</li>'
          '<li>وعند الأسد: 39 تجربة على 20 أسداً في دلتا أوكافانغو، شُغّل فيها زئير معروف مع صورة فرد مطابق أو غير مطابق. عند التنافر زاد وقت الحركة ووقت النظر نحو مصدر الصوت وزاد بدء الفرك الاجتماعي، أي أن الأسد يربط الهوية الصوتية بالهوية البصرية (S31، الصف B16).</li>'
          f'<li>ما لم يُختبر بعد: هل يصدر الحيوان إشارتين معاً (صوت مع وضع جسم أو ذيل أو أذن) بوصفهما وحدة معنى واحدة، وهل يتغير رد المتلقي إذا حُذفت إحداهما. الحالة: <span class="chip" style="background:{color("غير مدروس")}">غير مدروس</span>.</li></ul></section>')

    t4 = ('<section><h2>4. ما يحتاجه إثبات «جملة ذات معنى»: خطة لا نتيجة</h2>'
          '<div class="note">هذا تصميم مقترح لما يجب أن يحدث قبل أن يُكتب أي ادعاء بجملة. لا شيء منه نُفّذ، ولا يُقرأ كنتيجة.</div><ul>'
          '<li><b>مكونات معروفة أولاً:</b> يبدأ الاختبار برمزين أو كلمتين يتقنهما الحيوان منفردين، بقياس فردي يسبق أي تركيب.</li>'
          '<li><b>ترتيب:</b> يُعرض A ثم B، ويُعرض B ثم A في جولات متوازنة عشوائياً.</li>'
          '<li><b>استجابة مختلفة:</b> نتيجة مختلفة متوقعة لكل ترتيب، مكتوبة قبل التجربة، لا بعد رؤية السلوك.</li>'
          '<li><b>تحكم ضد إشارات المالك:</b> ضاغط أعمى لا يعرف الزر، والمالك معصوب العينين وبسماعات، وغياب أي رموز مرئية على الأزرار، وموازنة موضع الأزرار.</li>'
          '<li><b>تحليل على مستوى الفرد:</b> معيار نجاح لكل حيوان على حدة، ونموذج صفري بترتيبات مخلوطة، لا متوسط جمعي يخفي التباين.</li>'
          '<li><b>تكرار:</b> جولتان مستقلتان على الأقل، مع فاصل زمني معلن.</li>'
          '<li><b>شفافية:</b> فيديو كامل لكل جولة، ترميز أعمى، وتسجيل مسبق لمعيار النجاح وحجم العينة.</li>'
          '<li><b>شروط فشل معلنة:</b> إن لم يفرّق الحيوان بين الترتيبين، فالنتيجة سلبية عن التركيب، وليست فشلاً للحيوان ولا دليلاً على أنه «لم يفهم السؤال».</li></ul></section>')
    foot = ('<footer>يُبنى هذا الملف آلياً من <span class="mono">data/signals.csv</span> و<span class="mono">data/signal_compare.csv</span> بواسطة <span class="mono">build.py</span>.</footer></div></body></html>')
    return head + hero + topnote + rule + tops + tested + summ + sides + repl + guide + t1 + t2 + t3 + t4 + foot

LD_JSON = json.dumps({
    "@context": "https://schema.org",
    "@type": "WebApplication",
    "name": state["project"],
    "description": state["subtitle"],
    "url": "https://nxeg.github.io/animal-signals/",
    "inLanguage": "ar",
}, ensure_ascii=False).replace("</", "<\\/")
LD_SIGNALS_JSON = json.dumps({
    "@context": "https://schema.org",
    "@type": "WebApplication",
    "name": "الإشارات والأصوات ومعانيها",
    "description": "كل إشارة مسجّلة في هذا المشروع: شكلها، والسياق الذي تظهر فيه، والمعنى الموثق لها، ومصدره، وقوة دليلها.",
    "url": "https://nxeg.github.io/animal-signals/signals.html",
    "inLanguage": "ar",
}, ensure_ascii=False).replace("</", "<\\/")

PAGE = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(state["project"])} — متتبع بحثي</title>
<meta name="description" content="{esc(state["subtitle"])}">
<link rel="canonical" href="https://nxeg.github.io/animal-signals/">
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1">
<meta property="og:type" content="website">
<meta property="og:site_name" content="أدوات ومواقع أحمد عاشور">
<meta property="og:locale" content="ar_AR">
<meta property="og:url" content="https://nxeg.github.io/animal-signals/">
<meta property="og:image" content="https://nxeg.github.io/animal-signals/assets/img/og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="مختبر إشارات الحيوان — متتبع بحثي">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="https://nxeg.github.io/animal-signals/assets/img/og.png">

<meta property="og:title" content="{esc(state["project"])} — متتبع بحثي">
<meta property="og:description" content="{esc(state["subtitle"])}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(state["project"])} — متتبع بحثي">
<meta name="twitter:description" content="{esc(state["subtitle"])}">
<script type="application/ld+json">{LD_JSON}</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Tajawal:wght@400;500;700;800&family=IBM+Plex+Mono:wght@400;600&display=swap" rel="stylesheet">
<style>
.num-run{{direction:ltr;unicode-bidi:isolate-override}}
:root{{--bg:#fbf7ef;--ink:#12241d;--green:#0f6b4f;--gold:#8a6114;--muted:#46574f;--line:#ded5c1;--card:#fffdf8}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);font-family:'Tajawal',system-ui,'Segoe UI',Tahoma,sans-serif;line-height:1.8;font-size:16px}}
.wrap{{max-width:1200px;margin:0 auto;padding:28px 18px 80px;overflow-x:clip}}
.tablewrap{{max-width:100%;min-width:0}}
header.hero{{background:linear-gradient(135deg,#0f6b4f 0%,#0b4c39 55%,#123b30 100%);background-color:#0f6b4f;color:#fbf7ef;border-radius:22px;padding:32px 28px;position:relative;overflow:hidden}}
header.hero:after{{content:"";position:absolute;inset:auto -60px -90px auto;width:300px;height:300px;border-radius:50%;background:rgba(184,134,43,.18)}}
h1{{margin:0 0 8px;font-size:33px;letter-spacing:-.5px}}
header.hero .hero-sub{{margin:0;color:#ffffff;font-size:17.5px;font-weight:500;max-width:860px;text-shadow:0 1px 2px rgba(0,0,0,.25)}}
.meta{{margin-top:16px;display:flex;gap:18px;flex-wrap:wrap;font-size:13.5px;color:#dbe8e0}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin:20px 0 6px}}
.kpi{{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 14px;text-align:center}}
.kval{{font-size:25px;font-weight:800;color:var(--green);font-family:'IBM Plex Mono',monospace}}
.klab{{font-size:13.5px;color:var(--ink);font-weight:700}}
.ksub{{font-size:12px;color:var(--muted);margin-top:2px}}
section{{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:24px;margin-top:22px}}
h2{{margin:0 0 6px;font-size:22px}}
h2 .n{{color:var(--gold);font-family:'IBM Plex Mono',monospace;font-size:15px;margin-inline-end:8px}}
.lead{{color:#3b4d45;margin:0 0 18px;font-size:15px}}
.mm{{display:grid;grid-template-columns:auto 1fr;gap:26px;align-items:center}}
.mm-core{{width:150px;height:150px;border-radius:50%;background:linear-gradient(140deg,#0f6b4f,#0b4c39);background-color:#0f6b4f;color:#fbf7ef;display:flex;flex-direction:column;align-items:center;justify-content:center;font-weight:800;font-size:19px;line-height:1.35;box-shadow:0 10px 24px rgba(15,107,79,.18)}}
.mm-branches{{display:grid;gap:14px}}
.mm-branch{{position:relative;background:#f6f1e3;border:1px solid #ded5c1;border-radius:14px;padding:12px 16px}}
.mm-species{{font-weight:800;font-size:16.5px;color:#0b4c39;margin-bottom:6px}}
.mm-leaves{{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:5px 18px}}
.mm-leaves li{{display:flex;align-items:center;gap:8px;font-size:14px}}
.mm-leaves i{{width:10px;height:10px;border-radius:50%;flex:none}}
.mm-name{{flex:1;color:var(--ink)}}
.mm-leaves em{{font-style:normal;font-size:12px;font-weight:700}}
.legend{{display:flex;gap:16px;flex-wrap:wrap;margin-top:14px;font-size:13.5px;color:#3b4d45}}
.legend i{{display:inline-block;width:10px;height:10px;border-radius:50%;margin-inline-end:6px}}
.msgrid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px}}
.msgroup{{background:#f6f1e3;border:1px solid var(--line);border-radius:14px;padding:14px 16px}}
.msghead{{font-weight:800;color:#0b4c39;margin-bottom:8px;font-size:15.5px}}
.mscount{{font-family:'IBM Plex Mono',monospace;font-size:12.5px;color:var(--gold);margin-inline-start:6px}}
.msgroup ul{{list-style:none;margin:0;padding:0;display:grid;gap:6px}}
.msgroup li{{display:flex;gap:8px;font-size:14px;align-items:flex-start;color:var(--ink)}}
.msgroup li.done{{color:#2c3d35}}
.msgroup li.todo{{color:#4a5a52}}
.msmark{{font-family:'IBM Plex Mono',monospace;font-weight:700;color:var(--green)}}
.msgroup li.todo .msmark{{color:#8a6114}}
.bars{{display:grid;gap:14px}}
.barlabel{{display:flex;justify-content:space-between;gap:12px;font-size:14.5px;flex-wrap:wrap;color:var(--ink)}}
.bartrack{{position:relative;background:#ece5d4;border-radius:10px;height:24px;overflow:hidden}}
.barfill{{height:100%;background:linear-gradient(90deg,#0f6b4f,#2f8f6b);border-radius:10px}}
.barpct{{position:absolute;inset-inline-start:9px;top:0;font-size:12.5px;line-height:24px;font-family:'IBM Plex Mono',monospace;color:#12241d;font-weight:700}}
.chart{{width:100%;height:auto}}
.grid{{stroke:#e4dcc9;stroke-width:1}}
.axis{{font-size:12.5px;fill:#4a5a52;font-family:'IBM Plex Mono',monospace}}
.line{{stroke:#0f6b4f;stroke-width:2.6;fill:none}}
.dot{{fill:#8a6114;stroke:#fffdf8;stroke-width:2}}
.tablewrap{{overflow-x:auto;-webkit-overflow-scrolling:touch;margin:0 -4px}}
img{{max-width:100%;height:auto}}
.tablewrap table.tbl{{min-width:760px}}
table.tbl{{width:100%;border-collapse:collapse;font-size:14px}}
table.tbl th{{text-align:right;font-size:12.5px;color:#3b4d45;border-bottom:2px solid var(--line);padding:9px 6px;white-space:nowrap;font-weight:700}}
table.tbl td{{border-bottom:1px solid #ebe4d4;padding:11px 6px;vertical-align:top}}
table.tbl tr:hover td{{background:#faf5e8}}
.claim{{font-size:13.5px;color:#28392f;max-width:520px}}
.sub{{font-size:12px;color:var(--muted);font-weight:400;margin-top:2px}}
.mono{{font-family:'IBM Plex Mono',monospace;font-size:12.5px;color:#3b4d45;white-space:nowrap}}
.chip{{display:inline-block;color:#fff;border-radius:999px;padding:3px 11px;font-size:12px;font-weight:700;white-space:nowrap}}
.log{{list-style:none;margin:0;padding:0;border-inline-start:3px solid var(--line);padding-inline-start:18px}}
.log li{{margin-bottom:18px;position:relative}}
.log li:before{{content:"";position:absolute;inset-inline-start:-25px;top:9px;width:11px;height:11px;border-radius:50%;background:var(--gold)}}
.logt{{font-size:12px;color:var(--muted)}}
.logtitle{{font-weight:700}}
.logbody{{font-size:14px;color:#28392f}}
.grid2{{display:grid;grid-template-columns:1fr 1fr;gap:26px}}
@media(max-width:860px){{.grid2{{grid-template-columns:1fr}}.mm{{grid-template-columns:1fr}}.mm-core{{width:120px;height:120px;font-size:16px}}h1{{font-size:26px}}}}
.mgrid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(330px,1fr));gap:16px}}
.mcard{{background:#f6f1e3;border:1px solid var(--line);border-radius:14px;padding:14px 16px}}
.mtop{{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:8px}}
.mkind{{background:#0b4c39;color:#fbf7ef;border-radius:999px;padding:2px 11px;font-size:12px;font-weight:700}}
.msp{{font-weight:700;color:var(--ink)}}
.mmedia{{width:100%;margin:6px 0 10px;border-radius:10px;background:#efe7d4}}
.mlink{{font-size:13px;color:#3b4d45;background:#efe7d4;border-radius:10px;padding:10px;margin:6px 0 10px}}
.mrow{{font-size:13.5px;color:#28392f;margin-bottom:4px}}
.mrow.small{{font-size:12px;color:#46574f}}
.ltrnum{{direction:ltr;unicode-bidi:isolate;font-family:'IBM Plex Mono',monospace;white-space:nowrap}}
.figgrid{{display:grid;gap:18px;margin-top:22px}}
.figwrap{{margin:0;background:#f6f1e3;border:1px solid var(--line);border-radius:14px;padding:12px}}
.figwrap img{{width:100%;height:auto;border-radius:10px;display:block;background:#fff}}
.figcap{{font-size:13px;color:#3b4d45;margin-top:8px}}
.doclist{{list-style:none;margin:0;padding:0;display:grid;gap:8px}}
.doclist li{{background:#f6f1e3;border:1px solid var(--line);border-radius:10px;padding:10px 14px;font-size:14.5px}}
.doclist .mono{{font-size:11.5px;color:#46574f;margin-inline-start:8px}}
footer{{margin-top:26px;color:var(--muted);font-size:13px;text-align:center}}
a{{color:#0b5c43;font-weight:600}}
.note{{background:#f4eeda;border-inline-start:4px solid var(--gold);padding:13px 15px;border-radius:10px;font-size:14px;color:#28392f}}
</style>
</head>
<body>
<div class="wrap">
<header class="hero">
  <h1>{esc(state["project"])}</h1>
  <p class="hero-sub">{esc(state["subtitle"])}</p>
  <div class="meta">
    <span>آخر تحديث: {bidi(esc(state["updated"][:16].replace("T"," ")))}</span>
    <span>الدورة: {state["cycle"]}</span>
    <span>تجارب حية: صفر</span>
    <span><a href="signals.html" style="color:#f0d9a8">الإشارات والأصوات ومعانيها ←</a></span>
    <span><a href="https://github.com/NxEG/animal-signals" style="color:#f0d9a8">المستودع على GitHub</a></span>
  </div>
</header>

<div class="kpis">{kpi_html}</div>

<section>
  <h2><span class="n">01</span>الخريطة الذهنية</h2>
  <p class="lead">كل سطر إشارة واحدة، ولونه يقول حالة دليلها. الخريطة تُبنى من جدول الأدلة نفسه، لا تُرسم يدوياً.</p>
  {mindmap()}
  <div class="legend">
    <span><i style="background:#0f6b4f"></i>مُثبت</span>
    <span><i style="background:#1f7a58"></i>مُثبت بحدود</span>
    <span><i style="background:#8a6114"></i>مُرجّح</span>
    <span><i style="background:#a37212"></i>مُرجّح جزئياً</span>
    <span><i style="background:#5d6b64"></i>قيد التحقق</span>
    <span><i style="background:#9c352a"></i>غير مُثبت</span>
  </div>
</section>

<section>
  <h2><span class="n">02</span>عداد المهام</h2>
  <p class="lead">المقياس هنا عدّاد لا نسبة: {ms_total} مهمة مكتبية محددة، كل واحدة إما منجزة أو لا. التحقق مع حيوان حقيقي مسجّل منفصلاً على {state["live"]["total"]} جولات، وما زال صفراً.</p>
  {milestones()}
</section>

<section>
  <div class="grid2">
    <div>
      <h2><span class="n">03</span>منحنى المهام المنجزة</h2>
      <p class="lead">عدد المهام المكتبية المنجزة بعد كل دورة عمل، من أصل {ms_total}. لا نقطة تُرسم إلا بعد عمل فعلي.</p>
      {history()}
    </div>
    <div>
      <h2><span class="n">04</span>توزيع حالة الأدلة</h2>
      <p class="lead">عدد الصفوف في كل حالة. صفوف «قيد التحقق» ليست فشلاً، بل عمل قادم محدد.</p>
      {statusbars()}
    </div>
  </div>
</section>

<section>
  <h2><span class="n">05</span>جدول الأدلة</h2>
  <p class="lead">الادعاء وحالته ومصدره. عمود «ما قرأته» في جدول المصادر يقول بالضبط: النص كاملاً، أو جزءاً منه، أو العنوان فقط.</p>
  {evidence_table()}
</section>

<section>
  <h2><span class="n">06</span>سجل الوسائط</h2>
  <p class="lead">كل مثال مصنّف بنوعه: دليل رصد، أو مثال توضيحي، أو مادة اختبار، أو رسم أصلي. لا يُنسخ في المستودع إلا ما يسمح ترخيصه بالنسخ مع النسب، وما لا يسمح يُشار إليه برابط أصله. السباع بلا أي إشارة استدعاء أو استفزاز: تسجيل منشور فقط. زمجرتان في سياق واحد وضابط ضجيج أمثلة توضيحية، وليست معياراً للتمييز بين معانٍ. مرجع الوسائط ليس إشارة استجابة متحققة: الملف يوثّق ما نراه ونسمعه، ولا يثبت أن الحيوان أرسل معنى ولا أننا قرأناه قراءة صحيحة.</p>
  {media_cards()}
  {figures_block()}
</section>

<section>
  <h2><span class="n">07</span>نتائج التحليل الآلي</h2>
  <p class="lead">نتيجتان حتى الآن، كل واحدة بمقامها وتقسيمها وحدودها. الأولى تمييز كلب من قطة على ESC-50 بتحقق متقاطع داخلي. الثانية تصنيف نوع النداء في الفهد على قياسات منشورة، بتقسيم مجمّع حسب الفرد. الملفان الصوتيان في سجل الوسائط اختبار دخان فقط ولا يدخلان أي قياس.</p>
  {results_block()}
  <h2 style="margin-top:26px;font-size:19px">تصنيف نوع النداء في الفهد (قياسات منشورة)</h2>
  {cheetah_block()}
  <h2 style="margin-top:26px;font-size:19px">قياس وصفي لكل مقطع في سجل الوسائط</h2>
  <p class="lead">مدة، مستوى إشارة (RMS)، مركز طيف، تردد ذروة، ودورية تشخيصية، محسوبة من الملفات نفسها.</p>
  {clips_block()}
</section>


<section>
  <h2><span class="n">08</span>الموارد المرشحة</h2>
  <p class="lead">{len(register)} مورداً مرشحاً، منها {n_lic} قرأت نص ترخيصها. عمود «نطاق الترخيص» يفصل بين ترخيص الكود وترخيص الصوت: ترخيص مفتوح على مكتبة برمجية لا يجعل التسجيلات الصوتية حرة.</p>
  {register_table()}
</section>

<section>
  <h2><span class="n">09</span>المصادر</h2>
  <p class="lead">{len(sources)} مصدراً: {n_full} قرأت نصها كاملاً، {n_part} جزءاً منها، {n_title} وقفت عند عنوانها فقط. يصف هذا العدّ ما قُرئ من كل عنصر مسجّل، بما فيه السياسات والملاحق، ولا يعني عدد الأوراق المحكّمة المقروءة بالكامل.</p>
  {sources_table()}
</section>

<section>
  <h2><span class="n">10</span>سجل التشغيل</h2>
  <p class="lead">الذاكرة التراكمية للمشروع: ماذا تغيّر في كل دورة.</p>
  {log_timeline()}
</section>

<section>
  <h2><span class="n">11</span>الملفات الكاملة</h2>
  <p class="lead">كل ما على الصفحة ملخص. النصوص الكاملة والسجلات في المستودع بهذه الروابط.</p>
  {docs_block()}
</section>

<section>
  <h2><span class="n">12</span>الحدود</h2>
  <div class="note">
    لا يوجد دليل منشور على لغة حيوانية بقواعد لأي من الأنواع الثلاثة. ما يثبت عادة إشارة واحدة في سياق واحد.
    لا تفاعل مباشر مع أي سبع، ولا تجربة حية في هذه المرحلة. الاستجابة ليست فهماً، والتفسير البشري لسلوك الحيوان
    هو أكبر مصدر خطأ في هذا المجال، ولذلك كل بروتوكول هنا يفرض ترميزاً أعمى ومعيار نجاح مكتوباً قبل التجربة.
  </div>
</section>

<footer>
  يُبنى هذا الملف آلياً من <span class="mono">data/</span> بواسطة <span class="mono">build.py</span> — كل رقم في الصفحة مشتق من ملف، لا مكتوب يدوياً.
</footer>
</div>
</body>
</html>
"""

write_log_archive()
with open(os.path.join(BASE, "index.html"), "w", encoding="utf-8") as f:
    f.write(bidi_html(PAGE))
with open(os.path.join(BASE, "signals.html"), "w", encoding="utf-8") as f:
    f.write(bidi_html(signals_page()))
# تدقيق إلزامي: لا يُعدّ البناء ناجحاً إذا خالف رقمٌ على الصفحة ملفّه الخام
_audit = subprocess.run([sys.executable, os.path.join(BASE, "analysis", "audit_page.py")],
                        capture_output=True, text=True)
print(_audit.stdout.strip() or _audit.stderr.strip())
if _audit.returncode != 0:
    print("BUILD BLOCKED: تدقيق الصفحة فشل، فلا يُنشر هذا البناء")
    sys.exit(1)

# ملفات ثابتة لا يبنيها هذا السكربت — وجودها شرط لبناء ناجح، فلا يحذفها أو يطمسها أي تعديل
# لاحق في خط البناء. أيقونة الموقع أُضيفت 26 Dec 2026 وكانت غائبة (404).
STATIC_FILES = ("icon.svg",)
_missing = [n for n in STATIC_FILES if not os.path.exists(os.path.join(BASE, n))]
if _missing:
    print("BUILD BLOCKED: ملفات ثابتة ناقصة: " + ", ".join(_missing))
    sys.exit(1)



print(f"built | milestones {ms_done}/{ms_total} ({desk_pct:.0f}%) | live 0/{state['live']['total']} | evidence={len(evidence)} | register={len(register)} ({n_lic} licences read) | sources={len(sources)} ({n_full} full / {n_part} partial / {n_title} title-only)")
