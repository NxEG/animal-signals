#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يبني index.html من data/*.csv و data/state.json. لا يعتمد على أي مكتبة خارجية."""
import csv, json, html, os, datetime

BASE = os.path.dirname(os.path.abspath(__file__))

def rows(name):
    with open(os.path.join(BASE, "data", name), encoding="utf-8") as f:
        return list(csv.DictReader(f))

state = json.load(open(os.path.join(BASE, "data", "state.json"), encoding="utf-8"))
evidence = rows("evidence.csv")
register = rows("register.csv")
sources = rows("sources.csv")

STATUS = {
    "مُثبت": "#0f6b4f",
    "مُثبت بحدود": "#2f8f6b",
    "مُرجّح": "#b8862b",
    "مُرجّح جزئياً": "#c99a3f",
    "قيد التحقق": "#8a8f8b",
    "غير مُثبت": "#a8443a",
}
def color(status):
    return STATUS.get(status.strip(), "#8a8f8b")

overall = sum(p["weight"] * p["pct"] for p in state["phases"]) / 100.0
n_verified = sum(1 for s in sources if s["verified"].strip() == "نعم")
n_species = len({e["species"] for e in evidence})

def esc(s):
    return html.escape(str(s), quote=True)

# ---------- mind map ----------
import math
def mindmap():
    W, H = 1160, 640
    cx, cy = 580, 320
    out = [f'<svg viewBox="0 0 {W} {H}" class="mind" role="img" aria-label="خريطة ذهنية لإشارات الأنواع الثلاثة">']
    groups = {}
    for e in evidence:
        groups.setdefault(e["species"], []).append(e)
    angles = {"كلاب": -90, "قطط": 38, "سباع": 142}
    for sp, items in groups.items():
        a0 = angles.get(sp, 0)
        sx = cx + 175 * math.cos(math.radians(a0))
        sy = cy + 175 * math.sin(math.radians(a0))
        out.append(f'<path d="M{cx},{cy} Q{(cx+sx)/2+10},{(cy+sy)/2-10} {sx:.0f},{sy:.0f}" class="link main"/>')
        out.append(f'<circle cx="{sx:.0f}" cy="{sy:.0f}" r="46" class="spnode"/>')
        out.append(f'<text x="{sx:.0f}" y="{sy+6:.0f}" class="sptext">{esc(sp)}</text>')
        n = len(items)
        for i, e in enumerate(items[:6]):
            ang = a0 - 52 + (104 * i / max(1, n - 1)) if n > 1 else a0
            lx = sx + 190 * math.cos(math.radians(ang))
            ly = sy + 150 * math.sin(math.radians(ang))
            out.append(f'<path d="M{sx:.0f},{sy:.0f} L{lx:.0f},{ly:.0f}" class="link" stroke="{color(e["status"])}"/>')
            out.append(f'<circle cx="{lx:.0f}" cy="{ly:.0f}" r="7" fill="{color(e["status"])}"/>')
            label = e["signal"]
            anchor = "end" if lx > cx else "start"
            dx = -14 if lx > cx else 14
            out.append(f'<text x="{lx+dx:.0f}" y="{ly+5:.0f}" text-anchor="{anchor}" class="leaf">{esc(label)}</text>')
    out.append(f'<circle cx="{cx}" cy="{cy}" r="66" class="core"/>')
    out.append(f'<text x="{cx}" y="{cy-4}" text-anchor="middle" class="coretext">إشارات</text>')
    out.append(f'<text x="{cx}" y="{cy+22}" text-anchor="middle" class="coretext">الحيوان</text>')
    out.append('</svg>')
    return "\n".join(out)

# ---------- phase bars ----------
def phasebars():
    out = ['<div class="bars">']
    for p in state["phases"]:
        w = max(1.5, p["pct"])
        out.append(
            f'<div class="barrow"><div class="barlabel"><b>{esc(p["name"])}</b>'
            f'<span class="muted">{esc(p["note"])}</span></div>'
            f'<div class="bartrack"><div class="barfill" style="width:{w:.1f}%"></div>'
            f'<span class="barpct">{p["pct"]}%</span></div></div>'
        )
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
    W, H, pad = 1080, 240, 46
    n = len(hist)
    pts = []
    for i, h in enumerate(hist):
        x = pad + (W - 2 * pad) * (i / max(1, n - 1)) if n > 1 else W / 2
        y = H - pad - (H - 2 * pad) * (h["overall"] / 100.0)
        pts.append((x, y, h))
    out = [f'<svg viewBox="0 0 {W} {H}" class="chart">']
    for gy in range(0, 101, 25):
        y = H - pad - (H - 2 * pad) * (gy / 100.0)
        out.append(f'<line x1="{pad}" y1="{y:.0f}" x2="{W-pad}" y2="{y:.0f}" class="grid"/>')
        out.append(f'<text x="{pad-10}" y="{y+4:.0f}" text-anchor="end" class="axis">{gy}%</text>')
    if n > 1:
        d = " ".join(f"{'M' if i == 0 else 'L'}{x:.0f},{y:.0f}" for i, (x, y, _) in enumerate(pts))
        out.append(f'<path d="{d}" class="line"/>')
    for x, y, h in pts:
        out.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="6" class="dot"/>')
        out.append(f'<text x="{x:.0f}" y="{y-14:.0f}" text-anchor="middle" class="axis">{h["overall"]}%</text>')
        out.append(f'<text x="{x:.0f}" y="{H-14}" text-anchor="middle" class="axis">{esc(h["t"][:10])}</text>')
    out.append('</svg>')
    return "\n".join(out)

def evidence_table():
    out = ['<table class="tbl"><thead><tr><th>#</th><th>النوع</th><th>القناة</th><th>الإشارة</th><th>الادعاء</th><th>الحالة</th><th>المصدر</th></tr></thead><tbody>']
    for e in evidence:
        out.append(
            f'<tr><td class="mono">{esc(e["id"])}</td><td>{esc(e["species"])}</td><td>{esc(e["modality"])}</td>'
            f'<td><b>{esc(e["signal"])}</b></td><td class="claim">{esc(e["claim"])}</td>'
            f'<td><span class="chip" style="background:{color(e["status"])}">{esc(e["status"])}</span></td>'
            f'<td class="mono">{esc(e["source_ids"]).replace(" ", " · ")}</td></tr>'
        )
    out.append('</tbody></table>')
    return "\n".join(out)

def register_table():
    out = ['<table class="tbl"><thead><tr><th>#</th><th>المورد</th><th>النوع</th><th>الترخيص</th><th>الاستخدام</th><th>تحقق</th></tr></thead><tbody>']
    for r in register:
        mark = "✓" if r["checked"].strip() == "نعم" else "—"
        out.append(
            f'<tr><td class="mono">{esc(r["id"])}</td><td><b>{esc(r["name"])}</b></td><td>{esc(r["kind"])}</td>'
            f'<td class="claim">{esc(r["license"])}</td><td class="claim">{esc(r["use"])}</td>'
            f'<td class="mono">{mark}</td></tr>'
        )
    out.append('</tbody></table>')
    return "\n".join(out)

def sources_table():
    out = ['<table class="tbl"><thead><tr><th>#</th><th>المصدر</th><th>الدورية والسنة</th><th>النوع</th><th>قرأت النص</th><th>الرابط</th></tr></thead><tbody>']
    for s in sources:
        out.append(
            f'<tr><td class="mono">{esc(s["id"])}</td><td><b>{esc(s["short"])}</b><div class="sub">{esc(s["title"])}</div></td>'
            f'<td>{esc(s["venue"])} · {esc(s["year"])}</td><td>{esc(s["type"])}</td>'
            f'<td class="mono">{esc(s["verified"])}</td>'
            f'<td><a href="{esc(s["url"])}" target="_blank" rel="noopener">فتح</a></td></tr>'
        )
    out.append('</tbody></table>')
    return "\n".join(out)

def log_timeline():
    out = ['<ol class="log">']
    for item in sorted(state["log"], key=lambda x: x["t"], reverse=True):
        out.append(f'<li><div class="logt mono">{esc(item["t"][:16].replace("T"," "))}</div>'
                   f'<div class="logtitle">{esc(item["title"])}</div>'
                   f'<div class="logbody">{esc(item["body"])}</div></li>')
    out.append('</ol>')
    return "\n".join(out)

KPI = [
    ("التقدم الكلي", f"{overall:.0f}%"),
    ("مصادر في السجل", str(len(sources))),
    ("مصادر قرأتها كاملة", str(n_verified)),
    ("صفوف أدلة", str(len(evidence))),
    ("موارد قابلة لإعادة الاستخدام", str(len(register))),
    ("أنواع مغطاة", str(n_species)),
    ("تجارب حية", "0"),
]
kpi_html = "\n".join(
    f'<div class="kpi"><div class="kval">{esc(v)}</div><div class="klab">{esc(k)}</div></div>' for k, v in KPI
)

PAGE = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(state["project"])} — متتبع بحثي</title>
<meta name="description" content="{esc(state["subtitle"])}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Tajawal:wght@400;500;700;800&family=IBM+Plex+Mono:wght@400;600&display=swap" rel="stylesheet">
<style>
:root{{--bg:#fbf7ef;--ink:#152a22;--green:#0f6b4f;--gold:#b8862b;--muted:#6d7b74;--line:#e2dbcb;--card:#fffdf8}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);font-family:'Tajawal',system-ui,'Segoe UI',Tahoma,sans-serif;line-height:1.75}}
.wrap{{max-width:1200px;margin:0 auto;padding:28px 20px 80px}}
header.hero{{background:linear-gradient(135deg,#0f6b4f 0%,#0b4c39 55%,#123b30 100%);color:#f7f3e8;border-radius:22px;padding:34px 30px;position:relative;overflow:hidden}}
header.hero:after{{content:"";position:absolute;inset:auto -60px -90px auto;width:320px;height:320px;border-radius:50%;background:rgba(184,134,43,.22)}}
h1{{margin:0 0 6px;font-size:34px;letter-spacing:-.5px}}
.sub{{margin:0;opacity:.9;font-size:17px;max-width:820px}}
.meta{{margin-top:16px;display:flex;gap:18px;flex-wrap:wrap;font-size:13px;opacity:.85}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin:22px 0 6px}}
.kpi{{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 12px;text-align:center}}
.kval{{font-size:26px;font-weight:800;color:var(--green);font-family:'IBM Plex Mono',monospace}}
.klab{{font-size:12.5px;color:var(--muted)}}
section{{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:24px;margin-top:22px}}
h2{{margin:0 0 4px;font-size:22px}}
h2 .n{{color:var(--gold);font-family:'IBM Plex Mono',monospace;font-size:15px;margin-inline-end:8px}}
.lead{{color:var(--muted);margin:0 0 18px;font-size:14.5px}}
.mind{{width:100%;height:auto;display:block}}
.link{{stroke-width:1.4;fill:none;opacity:.75}}
.link.main{{stroke:#b9ae95;stroke-width:2.2}}
.spnode{{fill:#f2ece0;stroke:#cdbf9f;stroke-width:2}}
.sptext{{font-size:19px;font-weight:800;text-anchor:middle;fill:#152a22}}
.core{{fill:#0f6b4f}}
.coretext{{fill:#f7f3e8;font-size:17px;font-weight:800}}
.leaf{{font-size:12.5px;fill:#33443c}}
.legend{{display:flex;gap:16px;flex-wrap:wrap;margin-top:12px;font-size:13px;color:var(--muted)}}
.legend i{{display:inline-block;width:10px;height:10px;border-radius:50%;margin-inline-end:6px}}
.bars{{display:grid;gap:14px}}
.barrow{{display:grid;grid-template-columns:1fr;gap:6px}}
.barlabel{{display:flex;justify-content:space-between;gap:12px;font-size:14px;flex-wrap:wrap}}
.barlabel .muted{{color:var(--muted);font-size:12.5px}}
.bartrack{{position:relative;background:#efe8d9;border-radius:10px;height:22px;overflow:hidden}}
.barfill{{height:100%;background:linear-gradient(90deg,#0f6b4f,#2f8f6b);border-radius:10px}}
.barpct{{position:absolute;inset-inline-start:8px;top:0;font-size:12px;line-height:22px;font-family:'IBM Plex Mono',monospace;color:#152a22;font-weight:600}}
.chart{{width:100%;height:auto}}
.grid{{stroke:#e6dfd0;stroke-width:1}}
.axis{{font-size:12px;fill:#7c8a83;font-family:'IBM Plex Mono',monospace}}
.line{{stroke:#0f6b4f;stroke-width:2.6;fill:none}}
.dot{{fill:#b8862b;stroke:#fffdf8;stroke-width:2}}
table.tbl{{width:100%;border-collapse:collapse;font-size:13.5px}}
table.tbl th{{text-align:right;font-size:12px;color:var(--muted);border-bottom:2px solid var(--line);padding:8px 6px;white-space:nowrap}}
table.tbl td{{border-bottom:1px solid #efe9db;padding:10px 6px;vertical-align:top}}
table.tbl tr:hover td{{background:#fbf6ea}}
.claim{{font-size:12.8px;color:#3c4c45;max-width:520px}}
.sub{{font-size:11.5px;color:var(--muted);font-weight:400}}
.mono{{font-family:'IBM Plex Mono',monospace;font-size:12px;color:#5c6a63;white-space:nowrap}}
.chip{{display:inline-block;color:#fff;border-radius:999px;padding:2px 10px;font-size:11.5px;font-weight:700;white-space:nowrap}}
.log{{list-style:none;margin:0;padding:0;border-inline-start:3px solid var(--line);padding-inline-start:18px}}
.log li{{margin-bottom:18px;position:relative}}
.log li:before{{content:"";position:absolute;inset-inline-start:-25px;top:8px;width:11px;height:11px;border-radius:50%;background:var(--gold)}}
.logtitle{{font-weight:700}}
.logbody{{font-size:13.5px;color:#3c4c45}}
.grid2{{display:grid;grid-template-columns:1fr 1fr;gap:26px}}
@media(max-width:860px){{.grid2{{grid-template-columns:1fr}}}}
footer{{margin-top:26px;color:var(--muted);font-size:12.5px;text-align:center}}
a{{color:var(--green)}}
.note{{background:#f4efe1;border-inline-start:4px solid var(--gold);padding:12px 14px;border-radius:10px;font-size:13.5px;margin-top:14px}}
</style>
</head>
<body>
<div class="wrap">
<header class="hero">
  <h1>{esc(state["project"])}</h1>
  <p class="sub">{esc(state["subtitle"])}</p>
  <div class="meta">
    <span>آخر تحديث: {esc(state["updated"][:16].replace("T"," "))}</span>
    <span>الدورة: {state["cycle"]}</span>
    <span>تجارب حية: صفر</span>
    <span><a href="https://github.com/NxEG/animal-signals" style="color:#f0d9a8">المستودع على GitHub</a></span>
  </div>
</header>

<div class="kpis">{kpi_html}</div>

<section>
  <h2><span class="n">01</span>الخريطة الذهنية</h2>
  <p class="lead">كل نقطة إشارة واحدة، ولونها يقول حالة دليلها. الخريطة تتحدث من جدول الأدلة نفسه، لا تُرسم يدوياً.</p>
  {mindmap()}
  <div class="legend">
    <span><i style="background:#0f6b4f"></i>مُثبت</span>
    <span><i style="background:#2f8f6b"></i>مُثبت بحدود</span>
    <span><i style="background:#b8862b"></i>مُرجّح</span>
    <span><i style="background:#c99a3f"></i>مُرجّح جزئياً</span>
    <span><i style="background:#8a8f8b"></i>قيد التحقق</span>
    <span><i style="background:#a8443a"></i>غير مُثبت</span>
  </div>
</section>

<section>
  <div class="grid2">
    <div>
      <h2><span class="n">02</span>مراحل المشروع</h2>
      <p class="lead">الوزن يقول كم تساوي المرحلة من المسار الكلي. التحقق الميداني هو الأثقل، وما زال صفراً.</p>
      {phasebars()}
    </div>
    <div>
      <h2><span class="n">03</span>توزيع حالة الأدلة</h2>
      <p class="lead">عدد الصفوف في كل حالة. الصفوف «قيد التحقق» ليست فشلاً، بل عمل قادم محدد.</p>
      {statusbars()}
    </div>
  </div>
</section>

<section>
  <h2><span class="n">04</span>منحنى التقدم</h2>
  <p class="lead">نسبة التقدم الكلية بعد كل دورة عمل، محسوبة من أوزان المراحل. لا نقطة تُرسم إلا بعد عمل فعلي.</p>
  {history()}
</section>

<section>
  <h2><span class="n">05</span>جدول الأدلة</h2>
  <p class="lead">الادعاء، حالته، ومصدره. المصدر بعمود «قرأت النص» = نعم يعني أنني قرأت الملخص والنتائج، و«لا» يعني أنني وقفت عند العنوان فقط.</p>
  {evidence_table()}
</section>

<section>
  <h2><span class="n">06</span>سجل الموارد القابلة لإعادة الاستخدام</h2>
  <p class="lead">لا نعيد توزيع أي صوت؛ ننشر التحليل فقط، ونشير إلى الأصل وترخيصه.</p>
  {register_table()}
</section>

<section>
  <h2><span class="n">07</span>المصادر</h2>
  <p class="lead">كل رابط هنا فُتح فعلاً. ما لم يُفتح لا يُدرج كدليل.</p>
  {sources_table()}
</section>

<section>
  <h2><span class="n">08</span>سجل التشغيل</h2>
  <p class="lead">الذاكرة التراكمية للمشروع: ماذا تغيّر في كل دورة.</p>
  {log_timeline()}
</section>

<section>
  <h2><span class="n">09</span>الحدود</h2>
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

with open(os.path.join(BASE, "index.html"), "w", encoding="utf-8") as f:
    f.write(PAGE)
print(f"built index.html | overall={overall:.1f}% | evidence={len(evidence)} | register={len(register)} | sources={len(sources)}")
