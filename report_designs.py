"""The round report in three designs: a space trip, a treasure map and a hero card.

airtutor_pro.py calls build_pages() when a round ends.
"""
import html
import math
import random
import time

import airtutor6 as core

FONTS = ("<link href='https://fonts.googleapis.com/css2?family=Baloo+Bhaijaan+2:wght@500;700;800&"
         "family=IBM+Plex+Sans+Arabic:wght@400;500;700&display=swap' rel='stylesheet'>")
DISPLAY = "'Baloo Bhaijaan 2','Segoe UI',Tahoma,sans-serif"
BASE = """*{box-sizing:border-box;margin:0;padding:0;-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{font-family:'IBM Plex Sans Arabic','Segoe UI',Tahoma,sans-serif}
main{max-width:900px;margin:auto;padding:22px;display:flex;flex-direction:column;gap:18px}
h1,h2,b,text{font-family:'Baloo Bhaijaan 2','Segoe UI',Tahoma,sans-serif}
svg{display:block;width:100%;height:auto}text{text-anchor:middle}
.eq{direction:ltr;unicode-bidi:isolate}"""

ARABIC_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
LEVEL_TITLES = {"EASY": "سهل", "MEDIUM": "متوسط", "HARD": "صعب", "EXPERT": "خبير"}
SIGNS = {"+": "+", "-": "−", "x": "×", "/": "÷"}
NAMES = {"+": "الجمع", "-": "الطرح", "x": "الضرب", "/": "القسمة"}
TIPS = {"+": "ابدأ بالرقم الكبير وعد فوقه",
        "-": "تخيل إنك بتشيل حاجات من مجموعة وعد الباقي",
        "x": "راجع جدول الضرب",
        "/": "القسمة توزيع بالتساوي: كل مجموعة فيها كام"}
# printing: make the page smaller, so a normal round fits one sheet
PRINT = """.print{align-self:center;border:0;border-radius:30px;padding:10px 30px;cursor:pointer;
 font:700 17px 'Baloo Bhaijaan 2','Segoe UI',sans-serif;background:#ffc531;color:#3a2a00}
.badges{display:flex;justify-content:center;gap:12px;flex-wrap:wrap}
.badges span{border:3px solid #ffc531;border-radius:40px;padding:3px 20px;font-weight:700}
section,.note,.hero,.bottom,.log,.gems,.fights{break-inside:avoid}
@page{size:A4;margin:7mm}@media print{.print{display:none}main{margin:0 auto}}"""
FIT = """<script>
addEventListener("beforeprint", () => { const m = document.querySelector("main");
  m.style.zoom = Math.max(.45, Math.min(.78, 1045 / m.scrollHeight)); });
addEventListener("afterprint", () => document.querySelector("main").style.zoom = "");
</script>"""


def correct_answer(question):
    a, sign, b = question.split()
    a, b = int(a), int(b)
    return a + b if sign == "+" else a - b if sign == "-" else a * b if sign == "x" else a // b


def collect(name, game, student, lang, timed, stars, gained, new_badges):
    """Everything the designs need to know about one round."""
    show = (lambda t: t.translate(ARABIC_DIGITS)) if lang == "ar" else (lambda t: t)
    records = game.records
    ops = [(NAMES[op], SIGNS[op], round(100 * c / t))
           for op, (c, t) in core.by_operation(records).items()]
    questions = []
    for r in records:
        a, sign, b = r["question"].split()
        sign = SIGNS["/" if sign == "÷" else sign]
        equation = f"{a} {sign} {b} = {correct_answer(r['question'])}"
        questions.append((show(equation), r["correct"], r["seconds"]))

    weak = core.weakest(records)
    if weak:
        wrong = next((r for r in records if not r["correct"] and r["operation"] == weak), None)
        task, tip = NAMES[weak], TIPS[weak]
        if wrong:
            a, sign, b = wrong["question"].split()
            sign = SIGNS["/" if sign == "÷" else sign]
            tip += f"، وجرب تاني المسألة \u2066{show(f'{a} {sign} {b}')}\u2069"
    elif records:
        task = "مستوى أصعب" if game.level != "EXPERT" else "حافظ على مستواك"
        tip = "مفيش ولا غلطة، كمل كده"
    else:
        task, tip = "أول إجابة", "الجولة خلصت من غير إجابات، جرب تاني"

    return {"name": html.escape(name), "date": time.strftime("%Y-%m-%d"),
            "level": LEVEL_TITLES[game.level] + ("، تحدي الوقت" if timed else ""),
            "score": game.score, "total": game.total,
            "percent": round(100 * game.score / game.total) if game.total else 0,
            "stars": stars, "points": gained, "streak": game.best_streak,
            "seconds": (f"{sum(r['seconds'] for r in records) / len(records):.1f}"
                        if records else "0"),
            "ops": ops, "questions": questions, "task": task, "tip": tip,
            "history": [round(100 * h["score"] / h["total"]) for h in student.get("history", [])[-10:]],
            "badges": new_badges}


def page(style, body):
    return (f"<!doctype html><html lang='ar' dir='rtl'><head><meta charset='utf-8'>"
            f"<meta name='viewport' content='width=device-width,initial-scale=1'><title>AirTutor Report</title>"
            f"{FONTS}<style>{BASE}{PRINT}{style}</style></head><body><main>{body}"
            f"<button class='print' onclick='print()'>🖨️ طباعة أو حفظ PDF</button></main>{FIT}</body></html>")


def history_chart(values, line, dot, ink, grid):
    """The accuracy of the last rounds (needs two rounds at least)."""
    x = [790 - i * 720 / (len(values) - 1) for i in range(len(values))][::-1]
    y = [140 - v * 1.1 for v in values]
    parts = "".join(f"<line x1='30' x2='830' y1='{140 - v * 1.1}' y2='{140 - v * 1.1}' stroke='{grid}' stroke-width='2'/>"
                    for v in (0, 50, 100))
    parts += (f"<polyline points='{' '.join(f'{a},{b}' for a, b in zip(x, y))}' fill='none' stroke='{line}' "
              "stroke-width='5' stroke-linejoin='round' stroke-linecap='round'/>")
    for i, (a, b, v) in enumerate(zip(x, y, values)):
        parts += (f"<circle cx='{a}' cy='{b}' r='{11 if i == len(values) - 1 else 7}' fill='{dot}'/>"
                  f"<text x='{a}' y='{b - 17}' font-size='16' font-weight='700' fill='{ink}'>{v}%</text>")
    return f"<svg viewBox='0 -14 860 170' style='direction:ltr'>{parts}</svg>"


def badge_row(d):
    if not d["badges"]:
        return ""
    return "<div class='badges'>" + "".join(f"<span>{i} وسام جديد: {n}</span>" for i, n in d["badges"]) + "</div>"


def star(x, y, r, fill, extra=""):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        s = r if i % 2 == 0 else r * .46
        pts.append(f"{x + s * math.cos(a):.1f},{y + s * math.sin(a):.1f}")
    return f"<polygon points='{' '.join(pts)}' fill='{fill}' {extra}/>"


def snake(count, per_row=3, width=860, top=80, step=170, margin=130):
    """Places along a winding road, starting from the right."""
    places = []
    for i in range(count):
        row, col = divmod(i, per_row)
        gap = (width - 2 * margin) / (per_row - 1)
        x = width - margin - col * gap if row % 2 == 0 else margin + col * gap
        places.append((x, top + row * step + (18 if col == 1 else 0)))
    return places


def road(places):
    d = f"M{places[0][0]} {places[0][1]}"
    for (x1, y1), (x2, y2) in zip(places, places[1:]):
        if abs(y2 - y1) < 60:
            d += f" C{(x1 + x2) / 2} {y1} {(x1 + x2) / 2} {y2} {x2} {y2}"
        else:
            side = -110 if x1 < 430 else 110
            d += f" C{x1 + side} {y1} {x2 + side} {y2} {x2} {y2}"
    return d


# ---------- 1: the space trip ----------
def space(d):
    rnd = random.Random(4)
    sky = ""
    for _ in range(110):
        a, b = rnd.randint(0, 860), rnd.randint(0, 330)
        size, light = rnd.choice([1, 1, 1.6, 2.4]), rnd.uniform(.25, .95)
        if not (310 < a < 550 and 160 < b < 285):  # keep the number clear
            sky += f"<circle cx='{a}' cy='{b}' r='{size}' fill='#fff' opacity='{light:.2f}'/>"
    percent = d["percent"]
    # the rocket goes along an arc from the earth to the moon, as far as the score
    def point(t):
        x = (1 - t) ** 2 * 750 + 2 * (1 - t) * t * 480 + t ** 2 * 120
        y = (1 - t) ** 2 * 270 + 2 * (1 - t) * t * -10 + t ** 2 * 90
        return x, y
    t = percent / 100 * .86 + .04
    rx, ry = point(t)
    nx, ny = point(t + .01)
    angle = math.degrees(math.atan2(ny - ry, nx - rx)) + 90
    done = " ".join(f"{point(t * i / 40)[0]:.1f},{point(t * i / 40)[1]:.1f}" for i in range(41))
    hero = f"""<svg viewBox='0 0 860 330'>{sky}
<path d='M750 270Q480 -10 120 90' fill='none' stroke='#ffffff55' stroke-width='3' stroke-dasharray='3 11' stroke-linecap='round'/>
<polyline points='{done}' fill='none' stroke='#ffc531' stroke-width='7' stroke-linecap='round'/>
<circle cx='762' cy='262' r='62' fill='#2f7ae5'/><path d='M716 238q22-28 48-13t6 27q-26 7-33 25t-26-5z M778 284q24-26 42-8q-8 24-30 34z' fill='#35b56f'/>
<circle cx='115' cy='90' r='52' fill='#e9ecf7'/><circle cx='96' cy='72' r='11' fill='#c5cbe0'/><circle cx='135' cy='103' r='15' fill='#c5cbe0'/><circle cx='100' cy='115' r='6' fill='#c5cbe0'/>
<g transform='translate({rx} {ry}) rotate({angle}) scale(1.25)'>
<path d='M-9 30Q0 66 9 30Z' fill='#ff8a3d'/><path d='M-5 30Q0 49 5 30Z' fill='#ffe27a'/>
<path d='M-14 8-30 33-12 27Z M14 8 30 33 12 27Z' fill='#ff5d6c'/>
<path d='M0-38C20-20 20 8 13 30H-13C-20 8-20-20 0-38Z' fill='#fff'/><path d='M0-38C8-31 12-24 14-18H-14C-12-24-8-31 0-38Z' fill='#ff5d6c'/>
<circle cy='-2' r='8' fill='#4cc9ff' stroke='#24306b' stroke-width='3'/></g>
<text x='430' y='232' font-size='78' font-weight='800' fill='#fff'>{percent}%</text>
<text x='430' y='268' font-size='21' fill='#b9c4ff'>{'وصلت القمر!' if percent == 100 else 'من الطريق للقمر'}</text></svg>"""
    places = snake(len(d["questions"]), step=165, top=70)
    nodes = ""
    for i, ((eq, ok, sec), (x, y)) in enumerate(zip(d["questions"], places), 1):
        color = "#35d69b" if ok else "#ff6b78"
        nodes += (f"<circle cx='{x}' cy='{y}' r='50' fill='{color}' opacity='.18'/>"
                  f"<circle cx='{x}' cy='{y}' r='36' fill='{color}'/>"
                  f"<ellipse cx='{x}' cy='{y}' rx='57' ry='13' fill='none' stroke='#fff' opacity='.45' stroke-width='3' transform='rotate(-16 {x} {y})'/>"
                  f"<text x='{x}' y='{y + 12}' font-size='34' font-weight='800' fill='#0d1440'>{'✓' if ok else '✗'}</text>"
                  f"<text class='eq' x='{x}' y='{y + 80}' font-size='25' font-weight='700' fill='#fff'>{eq}</text>"
                  f"<text x='{x}' y='{y + 102}' font-size='14' fill='#9aa6e8'>كوكب {i} · {sec} ثانية</text>")
    if places:
        trip = (f"<svg viewBox='0 0 860 {places[-1][1] + 120}'><path d='{road(places)}' fill='none' stroke='#8d9bf0' "
                f"stroke-width='4' stroke-dasharray='2 13' stroke-linecap='round'/>{nodes}</svg>")
    else:
        trip = "<p style='text-align:center'>الصاروخ لسه مستني أول إجابة 🚀</p>"
    log = ""
    if len(d["history"]) > 1:
        log = f"<section><h2>سجل الرحلات</h2>{history_chart(d['history'], '#4cc9ff', '#ffc531', '#fff', '#ffffff1f')}</section>"
    OP_COLORS = {"+": "#35d69b", "−": "#4cc9ff", "×": "#ffc531", "÷": "#c58bff"}
    gauges = "".join(
        f"<div><svg viewBox='0 0 140 140'><circle cx='70' cy='70' r='54' fill='none' stroke='#ffffff1c' stroke-width='12'/>"
        f"<circle cx='70' cy='70' r='54' fill='none' stroke='{c}' stroke-width='12' stroke-linecap='round' stroke-dasharray='{p * 3.393:.0f} 340' transform='rotate(-90 70 70)'/>"
        f"<text x='70' y='70' font-size='44' fill='{c}' font-weight='800'>{s}</text><text x='70' y='100' font-size='18' fill='#fff'>{p}%</text></svg><b>{n}</b></div>"
        for (n, s, p), c in zip(d["ops"], (OP_COLORS[o[1]] for o in d["ops"])))
    stars = "".join(star(30 + i * 58, 30, 27, "#ffc531" if i < d["stars"] else "#ffffff26") for i in range(3))
    style = """body{background:#0b1038;color:#fff}
header{text-align:center}h1{font-size:44px;line-height:1.5;overflow-wrap:anywhere}header p{color:#b9c4ff}
section{background:#151c55;border:1px solid #2c378a;border-radius:30px;padding:18px 22px}
h2{font-size:23px;margin-bottom:8px}
.log{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;text-align:center}
.log div{border:2px dashed #4655b8;border-radius:22px;padding:6px}.log b{display:block;font-size:34px;color:#ffc531}
.log span{color:#b9c4ff;font-size:14px}.gauges{display:flex;justify-content:center;flex-wrap:wrap;gap:26px;text-align:center;font-size:19px}.gauges div{width:160px}
.next{background:linear-gradient(100deg,#ff8a3d,#ff5d9e);border:0;display:flex;gap:18px;align-items:center}
.next i{font-size:56px;font-style:normal}.next b{font-size:25px;display:block}.next p{font-size:18px}"""
    body = f"""<header><h1>🚀 رحلة {d['name']} في فضاء الحساب</h1><p>{d['date']} · مستوى {d['level']}</p></header>
<section style='padding:0;overflow:hidden'>{hero}<div style='width:190px;margin:-6px auto 14px'><svg viewBox='0 0 176 60'>{stars}</svg></div></section>
<div class='log'><div><b class='eq'>{d['score']} / {d['total']}</b><span>كواكب اتفتحت</span></div><div><b>{d['streak']}</b><span>أطول سلسلة</span></div>
<div><b>{d['seconds']}</b><span>ثانية للسؤال</span></div><div><b class='eq'>+{d['points']}</b><span>وقود (نقاط)</span></div></div>
<section><h2>خط سير الرحلة</h2>{trip}</section>
{f"<section><h2>أنظمة المركبة</h2><div class='gauges'>{gauges}</div></section>" if gauges else ""}
<section class='next'><i>🛰️</i><div><b>المهمة الجاية: {d['task']}</b><p>{d['tip']}</p></div></section>
{badge_row(d)}{log}"""
    return page(style, body)


# ---------- 2: the treasure map ----------
def treasure(d):
    places = snake(len(d["questions"]) + 1, step=180, top=95)
    nodes = ""
    for (eq, ok, sec), (x, y) in zip(d["questions"], places):
        if ok:
            mark = (f"<path d='M{x - 6} {y + 4}V{y - 62}' stroke='#5a3418' stroke-width='6' stroke-linecap='round'/>"
                    f"<path d='M{x - 3} {y - 62}q24-10 46 4t30-2v34q-14 12-34 2t-42 0z' fill='#1d8a5b'/>"
                    f"<text x='{x + 33}' y='{y - 35}' font-size='24' fill='#fff' font-weight='800'>✓</text>"
                    f"<ellipse cx='{x - 6}' cy='{y + 6}' rx='26' ry='8' fill='#5a341844'/>")
        else:
            mark = (f"<circle cx='{x}' cy='{y - 22}' r='35' fill='#c9452f'/>"
                    f"<path d='M{x - 15} {y - 37}l30 30M{x + 15} {y - 37}l-30 30' stroke='#fff' stroke-width='9' stroke-linecap='round'/>")
        nodes += (mark + f"<rect x='{x - 82}' y='{y + 18}' width='164' height='44' rx='10' fill='#fdf0cc' stroke='#8a5a2b' stroke-width='2.5'/>"
                  f"<text class='eq' x='{x}' y='{y + 49}' font-size='25' font-weight='800' fill='#4a2a10'>{eq}</text>")
    x, y = places[-1]
    nodes += (f"<g transform='translate({x} {y - 6})'><circle r='74' fill='#ffd45c' opacity='.35'/>"
              "<path d='M-52-14q0-42 52-42t52 42z' fill='#9a5b25' stroke='#4a2a10' stroke-width='4'/>"
              "<rect x='-52' y='-14' width='104' height='56' rx='6' fill='#b46d2e' stroke='#4a2a10' stroke-width='4'/>"
              "<path d='M-30-50V42M30-50V42' stroke='#f2b632' stroke-width='9'/>"
              "<rect x='-12' y='-22' width='24' height='27' rx='5' fill='#ffd45c' stroke='#4a2a10' stroke-width='3'/>"
              f"<text y='74' font-size='23' font-weight='800' fill='#4a2a10'>الكنز: <tspan>{d['points']}</tspan> نقطة</text></g>")
    height = max(p[1] for p in places) + 100
    decor = ""
    rnd = random.Random(9)
    for _ in range(26):
        a, b = rnd.randint(20, 840), rnd.randint(20, height - 20)
        if all((a - px) ** 2 + (b - py) ** 2 > 120 ** 2 for px, py in places):
            decor += (f"<path d='M{a} {b}l14-24 14 24zM{a + 20} {b}l10-17 10 17z' fill='#8a7a3a' opacity='.45'/>" if rnd.random() < .5
                      else f"<path d='M{a} {b}q10-9 20 0t20 0' fill='none' stroke='#4d8a99' stroke-width='3' opacity='.55'/>")
    chart = (f"<svg viewBox='0 0 860 {height}'>{decor}<path d='{road(places)}' fill='none' stroke='#8a3b1c' stroke-width='6' "
             f"stroke-dasharray='15 13' stroke-linecap='round'/>{nodes}</svg>")
    OP_COLORS = {"+": "#1d8a5b", "−": "#2370b8", "×": "#c9452f", "÷": "#7a46b8"}
    gems = ""
    for i, (n, s, p) in enumerate(d["ops"]):
        c = OP_COLORS[s]
        top = 128 - p * 1.12
        gems += (f"<div><svg viewBox='0 0 140 140'><defs><clipPath id='g{i}'><path d='M35 16h70l30 38-65 76L5 54z'/></clipPath></defs>"
                 f"<path d='M35 16h70l30 38-65 76L5 54z' fill='#00000014'/><rect clip-path='url(#g{i})' y='{top}' width='140' height='140' fill='{c}'/>"
                 f"<path d='M35 16h70l30 38-65 76L5 54zM5 54h130M35 16l12 38 23 76 23-76 12-38M47 54l23-38 23 38' fill='none' stroke='#4a2a10' stroke-width='3' stroke-linejoin='round'/>"
                 f"</svg><b>{n} {p}%</b></div>")
    log = ""
    if len(d["history"]) > 1:
        log = f"<section><h2>⛵ رحلاتك السابقة</h2>{history_chart(d['history'], '#8a3b1c', '#1d8a5b', '#4a2a10', '#8a5a2b33')}</section>"
    stars = "".join(star(30 + i * 62, 31, 28, "#f2b632" if i < d["stars"] else "#00000018", "stroke='#4a2a10' stroke-width='3'") for i in range(3))
    style = """body{background:#5a3418}
main{background:radial-gradient(ellipse at 50% 30%,#fbeec4,#efd698 75%,#d9b56a);color:#4a2a10;border-radius:14px;margin:14px auto;
 box-shadow:inset 0 0 70px #8a5a2b99;padding:30px 28px}
header{text-align:center}h1{font-size:46px;line-height:1.5;overflow-wrap:anywhere}header p{font-size:17px}
.stats{display:flex;justify-content:center;gap:14px;flex-wrap:wrap}.stats span{border:2.5px solid #8a5a2b;border-radius:40px;padding:3px 20px;font-weight:700;background:#fff6da}
h2{font-size:26px;text-align:center;border-bottom:3px dashed #8a5a2b;padding-bottom:4px}
.gems{display:flex;justify-content:center;flex-wrap:wrap;gap:30px;text-align:center;font-size:19px}.gems div{width:155px}
.note{background:#fff8e2;border:3px solid #8a5a2b;border-radius:8px 26px;padding:16px 22px;transform:rotate(-.8deg);box-shadow:6px 8px 0 #8a5a2b44}
.note b{font-size:24px;display:block}.note p{font-size:19px}"""
    body = f"""<header><h1>🗺️ خريطة كنز {d['name']}</h1><p>{d['date']} · مستوى {d['level']}</p>
<div style='width:200px;margin:6px auto'><svg viewBox='0 0 184 62'>{stars}</svg></div></header>
<div class='stats'><span>⚑ {d['score']} أعلام من {d['total']}</span><span>🔥 سلسلة {d['streak']}</span><span>⏳ {d['seconds']} ثانية للسؤال</span></div>
{chart}{f"<h2>💎 جواهر العمليات</h2><div class='gems'>{gems}</div>" if gems else ""}
<div class='note'><b>📜 رسالة القبطان: {d['task']}</b><p>{d['tip']}.</p></div>{badge_row(d)}{log}"""
    return page(style, body)


# ---------- 3: the hero card ----------
def card(d):
    percent = d["percent"]
    cx, cy, r = 220, 190, 128
    count = len(d["ops"])
    dirs = [(math.sin(2 * math.pi * i / max(count, 1)), -math.cos(2 * math.pi * i / max(count, 1)))
            for i in range(count)]
    dirs = [(round(a, 3), round(b, 3)) for a, b in dirs]
    web = "".join(f"<polygon points='{' '.join(f'{cx + dx * r * k},{cy + dy * r * k}' for dx, dy in dirs)}' fill='none' stroke='#ffffff30' stroke-width='2'/>"
                  for k in (.25, .5, .75, 1))
    shape = " ".join(f"{cx + dx * r * p / 100},{cy + dy * r * p / 100}" for (dx, dy), (_, _, p) in zip(dirs, d["ops"]))
    labels = ""
    for (dx, dy), (n, s, p) in zip(dirs, d["ops"]):
        x, y = cx + dx * (r + 46), cy + dy * (r + 34) + 8
        labels += f"<text x='{x}' y='{y}' font-size='19' font-weight='700' fill='#fff'>{n}</text>"
    radar = (f"<svg viewBox='0 0 440 390'>{web}<polygon points='{shape}' fill='#ffd23fbb' stroke='#ffd23f' stroke-width='5' stroke-linejoin='round'/>"
             + "".join(f"<circle cx='{a.split(',')[0]}' cy='{a.split(',')[1]}' r='7' fill='#fff'/>" for a in shape.split()) + labels + "</svg>")
    if count < 3:  # a radar picture needs three skills at least
        radar = "<div class='rings'>" + "".join(
            f"<svg viewBox='0 0 160 190'><circle cx='80' cy='80' r='62' fill='none' stroke='#ffffff22' stroke-width='16'/>"
            f"<circle cx='80' cy='80' r='62' fill='none' stroke='#ffd23f' stroke-width='16' stroke-dasharray='{p * 3.896:.0f} 390' transform='rotate(-90 80 80)'/>"
            f"<text x='80' y='92' font-size='34' font-weight='800' fill='#fff'>{p}%</text>"
            f"<text x='80' y='180' font-size='22' fill='#fff'>{n}</text></svg>" for n, s, p in d["ops"]) + "</div>"
    log = ""
    if len(d["history"]) > 1:
        log = f"<section class='trend'><h2>📈 تطور قوة البطل</h2>{history_chart(d['history'], '#28d7ff', '#ffd23f', '#fff', '#ffffff1f')}</section>"
    rank = "أسطورة" if percent == 100 else "بطل" if percent >= 80 else "مقاتل" if percent >= 50 else "متدرب"
    battles = "".join(
        f"<div class='fight {'win' if ok else 'lose'}'><small>جولة {i}</small><b class='eq'>{eq}</b><span>{'انتصار ⚔️' if ok else 'محتاجة إعادة'}</span><small>{sec} ثانية</small></div>"
        for i, (eq, ok, sec) in enumerate(d["questions"], 1))
    medals = "".join(f"<div><i>{icon}</i><b>{n}</b></div>" for icon, n in d["badges"])
    if medals:
        medals = f"<div class='medals'><h2>أوسمة جديدة</h2><section>{medals}</section></div>"
    fights = battles or "<p>لسه مفيش معارك في الجولة دي</p>"
    style = """body{background:#17102e;color:#fff}
.hero{border-radius:36px;padding:7px;background:conic-gradient(from 40deg,#ffd23f,#ff5fa2,#8b5cff,#28d7ff,#4dffb0,#ffd23f)}
.inner{border-radius:30px;background:linear-gradient(160deg,#2b1c63,#17102e 70%);padding:22px 28px}
.top{display:flex;justify-content:space-between;align-items:center;gap:20px}
.rings{display:flex;justify-content:center;gap:18px}.rings svg{max-width:170px}
.trend{background:#251a52;border-radius:28px;padding:16px}
h1{font-size:58px;line-height:1.35;overflow-wrap:anywhere}.rank{display:inline-block;background:#ffd23f;color:#2b1c00;border-radius:40px;padding:0 24px;font:800 24px/1.8 'Baloo Bhaijaan 2',sans-serif}
.power{text-align:center}.power b{display:block;font-size:112px;line-height:1.15;color:#ffd23f;text-shadow:0 7px 0 #a8449e}
.mid{display:grid;grid-template-columns:1.25fr 1fr;align-items:center;gap:10px}
.attr{display:flex;flex-direction:column;gap:12px}.attr div{display:flex;justify-content:space-between;align-items:center;background:#ffffff14;border-radius:18px;padding:5px 20px;font-size:18px}
.attr b{font-size:32px;color:#4dffb0}
h2{font-size:27px;text-align:center}
.fights{display:flex;gap:12px;flex-wrap:wrap;justify-content:center}
.fight{width:158px;border-radius:22px;padding:12px 6px;text-align:center;display:flex;flex-direction:column;gap:4px;border:3px solid}
.fight b{font-size:23px}.fight small{opacity:.75}.win{border-color:#4dffb0;background:linear-gradient(#4dffb033,#4dffb008)}
.lose{border-color:#ff5f7e;background:linear-gradient(#ff5f7e3a,#ff5f7e0a)}
.bottom{display:flex;gap:16px}.bottom>div{flex:1}
.medals,.boss{background:#251a52;border-radius:28px;padding:18px;text-align:center}
.medals>section{display:flex;justify-content:center;gap:16px}.medals i{font-style:normal;font-size:40px;width:78px;height:78px;border-radius:50%;display:grid;place-items:center;margin:auto;background:radial-gradient(circle,#fff6c9,#ffd23f 60%,#e89a00);box-shadow:0 0 0 5px #ffd23f44}
.boss{background:linear-gradient(120deg,#6d2bd9,#d9347f)}.boss b{font-size:30px;display:block}.boss p{font-size:18px}"""
    body = f"""<div class='hero'><div class='inner'><div class='top'><div><h1>{d['name']}</h1><span class='rank'>{rank} الحساب</span>
<p style='margin-top:8px;color:#c9bcff'>مستوى {d['level']} · {d['date']}</p></div>
<div class='power'><b>{percent}</b>قوة البطل</div></div>
<div class='mid'>{radar}<div class='attr'><div>إجابات صحيحة<b class='eq'>{d['score']} / {d['total']}</b></div><div>🔥 أطول سلسلة<b>{d['streak']}</b></div>
<div>⚡ سرعة (ثانية)<b>{d['seconds']}</b></div><div>💎 نقاط<b class='eq'>+{d['points']}</b></div></div></div></div></div>
<h2>⚔️ معارك الجولة</h2><div class='fights'>{fights}</div>
<div class='bottom'>{medals}<div class='boss'><h2>👾 التحدي الجاي</h2><b>{d['task']}</b><p>{d['tip']}</p></div></div>{log}"""
    return page(style, body)


DESIGNS = {"space": space, "treasure": treasure, "card": card}


def build_pages(name, game, student, lang, timed, stars, gained, new_badges):
    """{design name: the whole report page} for one round."""
    data = collect(name, game, student, lang, timed, stars, gained, new_badges)
    return {key: design(data) for key, design in DESIGNS.items()}
