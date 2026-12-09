"""AirTutor - learn math by writing answers in the air.  (Stage 5)

Gestures:  pinch (thumb + index) = draw    release = pause
        2 fingers = check               fist = clear      Esc = exit
"""
import csv
import os
import random
import subprocess
import time
import webbrowser
from pathlib import Path

import cv2
import numpy as np

YELLOW = (0, 255, 255)
GREEN = (0, 220, 0)
RED = (0, 0, 255)
WHITE = (255, 255, 255)
FONT = cv2.FONT_HERSHEY_DUPLEX
NAVY = (60, 35, 20)
GOLD = (0, 200, 255)
GRAY = (170, 170, 170)
SCREEN_WIDTH = 960


# ---------- the voice (built into Windows) ----------

voice = None


def speak(words):
    """Say the words without stopping the camera."""
    global voice
    words = words.replace("'", "")
    command = ("Add-Type -AssemblyName System.Speech; "
            "$v = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            f"$v.Speak('{words}')")
    try:
        if voice is not None and voice.poll() is None:
            voice.kill()  # stop the old sentence
        voice = subprocess.Popen(["powershell", "-NoProfile", "-Command", command],
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError:
        pass  # no voice on this computer


def spoken_question(question):
    words = question.replace("+", "plus").replace("-", "minus").replace("x", "times")
    return f"What is {words}?"


# ---------- reading the numbers ----------

def split_digits(canvas):
    """Return the box (x, y, w, h) of every digit, from left to right."""
    gray = canvas.max(axis=2)
    contours, _ = cv2.findContours(gray, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = sorted(cv2.boundingRect(c) for c in contours)

    merged = []
    for x, y, w, h in boxes:
        if merged:
            px, py, pw, ph = merged[-1]
            overlap = min(px + pw, x + w) - max(px, x)
            # strokes above each other belong to the same digit
            if overlap > 0.3 * min(pw, w):
                left, top = min(px, x), min(py, y)
                right, bottom = max(px + pw, x + w), max(py + ph, y + h)
                merged[-1] = (left, top, right - left, bottom - top)
                continue
        merged.append((x, y, w, h))

    # ignore small dots
    return [b for b in merged if max(b[2], b[3]) >= 50]


def prepare(gray, box):
    """Turn one digit into a 28x28 picture like MNIST."""
    x, y, w, h = box
    k = max(3, max(w, h) // 20)
    digit = gray[y:y + h, x:x + w]
    digit = cv2.copyMakeBorder(digit, k, k, k, k, cv2.BORDER_CONSTANT, value=0)
    digit = cv2.dilate(digit, np.ones((k, k), np.uint8))

    h, w = digit.shape
    scale = 20 / max(h, w)
    size = (max(1, round(w * scale)), max(1, round(h * scale)))
    small = cv2.resize(digit, size, interpolation=cv2.INTER_AREA)
    result = np.zeros((28, 28), np.uint8)
    h, w = small.shape
    top, left = (28 - h) // 2, (28 - w) // 2
    result[top:top + h, left:left + w] = small

    m = cv2.moments(result)
    shift = np.float32([[1, 0, 14 - m["m10"] / m["m00"]],
                        [0, 1, 14 - m["m01"] / m["m00"]]])
    return cv2.warpAffine(result, shift, (28, 28))


def read_number(model, canvas):
    """Return (number, confidence), or None if nothing readable was drawn."""
    boxes = split_digits(canvas)
    if not 1 <= len(boxes) <= 2:
        return None
    gray = canvas.max(axis=2)
    batch = np.array([prepare(gray, b) for b in boxes]).reshape(-1, 28, 28, 1) / 255.0
    probs = model.predict(batch, verbose=0)
    number = int("".join(str(int(np.argmax(p))) for p in probs))
    confidence = float(min(p.max() for p in probs))
    return number, confidence


# ---------- the gestures ----------

def get_gesture(points, drawing):
    """points: the 21 hand points in pixels. drawing: were we drawing now?"""
    def distance(a, b):
        return float(np.hypot(points[a][0] - points[b][0], points[a][1] - points[b][1]))

    # a finger is open if its tip is far from the wrist (works at any hand angle)
    up = [distance(i, 0) > 1.1 * distance(i - 2, 0) for i in (8, 12, 16, 20)]
    if not any(up) and distance(8, 0) < distance(6, 0):
        return "CLEAR"

    # pinch size compared to the palm; easier to keep drawing than to start
    pinch = distance(4, 8) / max(distance(0, 9), 1)
    if pinch < (0.55 if drawing else 0.35):
        return "DRAW"
    if up[0] and up[1] and not up[2] and not up[3]:
        return "CHECK"
    return "PAUSE"


# ---------- the game ----------

LEVELS = {"EASY": "+", "MEDIUM": "+-", "HARD": "+-x"}
ROUND = 5  # questions in every round


class Game:
    def __init__(self, level="MEDIUM"):
        self.level = level
        self.score = 0
        self.total = 0
        self.records = []  # one line for every finished question
        self.new_question()

    def new_question(self):
        biggest = 5 if self.level == "EASY" else 9
        a, b = random.randint(1, biggest), random.randint(1, biggest)
        sign = random.choice(LEVELS[self.level])
        if sign == "+":
            self.question, self.answer = f"{a} + {b}", a + b
        elif sign == "x":
            self.question, self.answer = f"{a} x {b}", a * b
        else:
            a, b = max(a, b), min(a, b)
            self.question, self.answer = f"{a} - {b}", a - b
        self.tries = 0
        self.operation = sign
        self.started = time.time()

    def record(self, correct):
        self.records.append({"question": self.question, "operation": self.operation,
                            "correct": correct, "tries": self.tries + int(correct),
                            "seconds": round(time.time() - self.started, 1)})

    def check(self, number):
        """Return (message, color, go_to_next_question)."""
        if number == self.answer:
            self.score += 1
            self.total += 1
            self.record(True)
            return f"{number}  CORRECT! Great job", GREEN, True
        self.tries += 1
        if self.tries < 2:
            return f"{number}  Try again", RED, False
        self.total += 1
        self.record(False)
        return f"Answer is {self.answer}", RED, True


def text(frame, message, y, size, color, center=None):
    """Write a line of text, centered, with a soft shadow."""
    width = cv2.getTextSize(message, FONT, size, 2)[0][0]
    if center is None:
        center = frame.shape[1] // 2
    x = max(10, center - width // 2)
    cv2.putText(frame, message, (x + 2, y + 2), FONT, size, (0, 0, 0), 2, cv2.LINE_AA)
    cv2.putText(frame, message, (x, y), FONT, size, color, 2, cv2.LINE_AA)


# ---------- the student report ----------

NAMES = {"+": ("Addition", "الجمع"), "-": ("Subtraction", "الطرح"),
        "x": ("Multiplication", "الضرب")}


def by_operation(records):
    """operation -> (correct answers, questions)"""
    result = {}
    for r in records:
        correct, total = result.get(r["operation"], (0, 0))
        result[r["operation"]] = (correct + r["correct"], total + 1)
    return result


def weakest(records):
    """The operation with the most mistakes, or None if all were correct."""
    wrong = {op: c / t for op, (c, t) in by_operation(records).items() if c < t}
    return min(wrong, key=wrong.get) if wrong else None


def save_report(game, folder="."):
    """Add the round to results.csv and write report.html"""
    history = Path(folder) / "results.csv"
    now = time.strftime("%Y-%m-%d %H:%M")
    try:
        new_file = not os.path.exists(history)
        with open(history, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if new_file:
                writer.writerow(["date", "level", "score", "questions"])
            writer.writerow([now, game.level, game.score, game.total])
        with open(history, newline="", encoding="utf-8") as f:
            rounds = list(csv.DictReader(f))[-10:]
    except OSError:  # for example the file is open in Excel
        rounds = []

    stars = star_count(game.score, game.total)
    percent_all = round(100 * game.score / max(game.total, 1))
    average = sum(r["seconds"] for r in game.records) / max(len(game.records), 1)
    first_try = sum(1 for r in game.records if r["correct"] and r["tries"] == 1)
    weak = weakest(game.records)
    advice = f"محتاج تدريب أكتر على {NAMES[weak][1]}" if weak else "ممتاز! كل الإجابات صحيحة"

    skills = ""
    for op, (correct, total) in by_operation(game.records).items():
        percent = round(100 * correct / total)
        color = "#22c55e" if percent >= 80 else "#f59e0b" if percent >= 50 else "#ef4444"
        skills += (f"<div class='skill'><div class='row'><b>{NAMES[op][1]}</b>"
                f"<span>{correct} من {total} ({percent}%)</span></div>"
                f"<div class='track'><div style='width:{percent}%;background:{color}'></div></div></div>")

    questions = "".join(
        f"<tr><td><bdi dir='ltr'>{r['question']}</bdi></td>"
        f"<td><span class='tag {'ok' if r['correct'] else 'no'}'>{'صح' if r['correct'] else 'غلط'}</span></td>"
        f"<td>{r['tries']}</td><td>{r['seconds']}</td></tr>" for r in game.records)

    chart = ""
    for r in rounds:
        height = round(100 * int(r["score"]) / max(int(r["questions"]), 1))
        chart += (f"<div class='col'><small><bdi dir='ltr'>{r['score']}/{r['questions']}</bdi></small>"
                f"<div class='bar' style='height:{height}px'></div><small>{r['date'][11:]}</small></div>")

    page = f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AirTutor Report</title>
<style>
*{{box-sizing:border-box;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
body{{font-family:'Segoe UI',Tahoma,Arial;margin:0;background:#eef2ff;color:#1e293b}}
main{{max-width:860px;margin:auto;padding:20px 16px}}
header{{background:linear-gradient(135deg,#4f46e5,#0ea5e9);color:#fff;border-radius:20px;padding:28px;
    display:flex;justify-content:space-between;align-items:center;gap:20px;flex-wrap:wrap}}
h1{{margin:0 0 6px;font-size:30px}} h2{{margin:0 0 16px;font-size:20px;color:#4338ca}}
.stars{{font-size:40px;color:#fde047;letter-spacing:6px}}
.ring{{width:140px;height:140px;border-radius:50%;display:grid;place-items:center;
    background:conic-gradient(#fde047 {percent_all}%,rgba(255,255,255,.25) 0)}}
.ring div{{width:108px;height:108px;border-radius:50%;background:#4338ca;display:grid;place-items:center;
    font-size:30px;font-weight:bold}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;margin:16px 0}}
.card,section{{background:#fff;border-radius:16px;padding:20px;box-shadow:0 4px 14px rgba(30,41,59,.07)}}
.card{{text-align:center}} .card b{{display:block;font-size:30px;color:#4f46e5}}
section{{margin-bottom:16px;break-inside:avoid}}
.advice{{background:#fef3c7;border-right:8px solid #f59e0b;font-size:21px;font-weight:bold}}
.row{{display:flex;justify-content:space-between}} .skill{{margin-bottom:16px}}
.track{{height:14px;background:#e2e8f0;border-radius:9px;overflow:hidden;margin-top:6px}}
.track div{{height:100%;border-radius:9px}}
table{{width:100%;border-collapse:collapse}} td,th{{padding:11px;text-align:center;border-bottom:1px solid #e2e8f0}}
th{{color:#64748b}}
.tag{{padding:3px 16px;border-radius:20px;font-weight:bold}}
.ok{{background:#dcfce7;color:#15803d}} .no{{background:#fee2e2;color:#b91c1c}}
.chart{{display:flex;gap:14px;align-items:flex-end;justify-content:center;direction:ltr;min-height:150px}}
.col{{display:flex;flex-direction:column;align-items:center;gap:4px}}
.bar{{width:34px;background:linear-gradient(#0ea5e9,#4f46e5);border-radius:8px 8px 0 0;min-height:3px}}
button{{display:block;margin:auto;background:#4f46e5;color:#fff;border:0;border-radius:30px;
    padding:13px 34px;font-size:17px;cursor:pointer;font-family:inherit}}
@media print{{button{{display:none}}}}
</style></head><body><main>
<header><div><h1>تقرير أداء الطالب</h1><div>AirTutor | {now} | المستوى: {game.level}</div>
<div class="stars">{'★' * stars}{'☆' * (3 - stars)}</div></div>
<div class="ring"><div>{percent_all}%</div></div></header>
<div class="cards">
<div class="card"><b><bdi dir="ltr">{game.score} / {game.total}</bdi></b>إجابات صحيحة</div>
<div class="card"><b>{first_try}</b>صح من أول محاولة</div>
<div class="card"><b>{average:.1f}</b>متوسط وقت السؤال (ثانية)</div></div>
<section class="advice">{advice}</section>
<section><h2>الأداء في كل عملية</h2>{skills}</section>
<section><h2>تفاصيل الأسئلة</h2><table><tr><th>السؤال</th><th>النتيجة</th><th>المحاولات</th>
<th>الوقت (ثانية)</th></tr>{questions}</table></section>
<section><h2>تطور المستوى في آخر الجولات</h2><div class="chart">{chart}</div></section>
<button onclick="window.print()">طباعة أو حفظ PDF</button>
</main></body></html>"""
    path = Path(folder).resolve() / "report.html"
    path.write_text(page, encoding="utf-8")
    return path


# ---------- buttons ----------

def menu_buttons(width, height):
    """Three level buttons: name -> (x1, y1, x2, y2)."""
    gap = width // 20
    size = (width - 4 * gap) // 3
    top, bottom = height // 2 - 70, height // 2 + 70
    return {name: (gap + i * (size + gap), top, gap + i * (size + gap) + size, bottom)
            for i, name in enumerate(LEVELS)}


def button_at(buttons, point):
    """The name of the button under the finger, or None."""
    if point is None:
        return None
    for name, (x1, y1, x2, y2) in buttons.items():
        if x1 <= point[0] <= x2 and y1 <= point[1] <= y2:
            return name
    return None


def panel(frame, x1, y1, x2, y2, color=NAVY, alpha=0.7, radius=22):
    """A rounded, see-through box."""
    x1, y1 = max(x1, 0), max(y1, 0)
    x2, y2 = min(x2, frame.shape[1]), min(y2, frame.shape[0])
    area = frame[y1:y2, x1:x2]
    h, w = area.shape[:2]
    r = min(radius, h // 2, w // 2)
    mask = np.zeros((h, w), np.uint8)
    cv2.rectangle(mask, (r, 0), (w - r - 1, h - 1), 255, -1)
    cv2.rectangle(mask, (0, r), (w - 1, h - r - 1), 255, -1)
    for center in ((r, r), (w - r - 1, r), (r, h - r - 1), (w - r - 1, h - r - 1)):
        cv2.circle(mask, center, r, 255, -1, cv2.LINE_AA)
    weight = (mask.astype(np.float32) / 255 * alpha)[..., None]
    area[:] = (area * (1 - weight) + np.array(color, np.float32) * weight).astype(np.uint8)


def draw_star(frame, x, y, radius, filled):
    angles = np.arange(10) * np.pi / 5 - np.pi / 2
    sizes = np.where(np.arange(10) % 2 == 0, radius, radius * 0.45)
    points = np.stack([x + sizes * np.cos(angles), y + sizes * np.sin(angles)], 1).astype(np.int32)
    if filled:
        cv2.fillPoly(frame, [points], GOLD, cv2.LINE_AA)
    cv2.polylines(frame, [points], True, GOLD if filled else GRAY, 3, cv2.LINE_AA)


def star_count(score, total):
    percent = score / max(total, 1)
    return 3 if percent >= 0.8 else 2 if percent >= 0.6 else 1 if percent > 0 else 0


def new_confetti(width):
    """Colored pieces: [x, y, speed_x, speed_y, color]"""
    colors = [GOLD, GREEN, (255, 120, 60), (200, 80, 255), (255, 220, 0)]
    return [[random.uniform(0, width), random.uniform(-200, 0), random.uniform(-3, 3),
            random.uniform(7, 15), random.choice(colors)] for _ in range(110)]


def draw_confetti(frame, pieces):
    for p in pieces:
        p[0] += p[2]
        p[1] += p[3]
        x, y = int(p[0]), int(p[1])
        cv2.rectangle(frame, (x, y), (x + 8, y + 13), p[4], -1)
    pieces[:] = [p for p in pieces if p[1] < frame.shape[0]]


def draw_progress(frame, records, y):
    """One circle for every question in the round."""
    start = frame.shape[1] // 2 - (ROUND - 1) * 20
    for i in range(ROUND):
        center = (start + i * 40, y)
        if i < len(records):
            cv2.circle(frame, center, 12, GREEN if records[i]["correct"] else RED, -1, cv2.LINE_AA)
        cv2.circle(frame, center, 12, WHITE, 2, cv2.LINE_AA)


def draw_buttons(frame, buttons, active, progress):
    colors = {"EASY": (80, 170, 40), "MEDIUM": (20, 140, 245), "HARD": (80, 60, 220)}
    hints = {"EASY": "+  (1 to 5)", "MEDIUM": "+  -", "HARD": "+  -  x"}
    for name, (x1, y1, x2, y2) in buttons.items():
        if name == active:  # glowing border
            panel(frame, x1 - 7, y1 - 7, x2 + 7, y2 + 7, WHITE, 0.95, 28)
        panel(frame, x1, y1, x2, y2, colors.get(name, (200, 100, 60)), 0.95)
        middle, center_x = (y1 + y2) // 2, (x1 + x2) // 2
        text(frame, name, middle + (0 if name in hints else 12), 1.1, WHITE, center_x)
        if name in hints:
            text(frame, hints[name], middle + 35, 0.65, WHITE, center_x)
        if name == active:  # loading line
            cv2.rectangle(frame, (x1, y2 + 14), (x1 + int((x2 - x1) * progress), y2 + 22), GOLD, -1)


def main():
    import keras
    import mediapipe as mp

    print("Loading AirTutor...")
    model = keras.models.load_model("digits.keras")
    model.predict(np.zeros((1, 28, 28, 1)), verbose=0)

    options = mp.tasks.vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path="hand_landmarker.task"),
        running_mode=mp.tasks.vision.RunningMode.VIDEO,
        num_hands=1,
    )
    detector = mp.tasks.vision.HandLandmarker.create_from_options(options)
    camera = cv2.VideoCapture(0)

    game = Game()
    canvas = previous = None
    timestamp = 0
    last_mode, hold = "", 0
    message, color, go_next, message_until = "", WHITE, False, 0
    screen = "MENU"            # MENU -> PLAY -> RESULT -> MENU
    selected, dwell = None, 0  # button under the finger
    DWELL = 25                 # frames needed to choose a button
    confetti = []

    while True:
        success, frame = camera.read()
        if not success:
            print("Camera not found")
            break
        frame = cv2.flip(frame, 1)
        scale = SCREEN_WIDTH / frame.shape[1]  # bigger window
        frame = cv2.resize(frame, None, fx=scale, fy=scale)
        height, width = frame.shape[:2]
        if canvas is None:
            canvas = np.zeros_like(frame)

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        timestamp += 33
        result = detector.detect_for_video(image, timestamp)

        # end of the feedback message
        if message and time.time() > message_until:
            canvas[:] = 0
            if go_next:
                if game.total >= ROUND:
                    screen = "RESULT"
                    report = save_report(game)
                    if star_count(game.score, game.total) == 3:
                        confetti = new_confetti(width)
                    speak(f"Round finished. Your score is {game.score} out of {game.total}")
                else:
                    game.new_question()
                    speak(spoken_question(game.question))
            message = ""

        mode = "NO HAND"
        tip = finger = None
        if result.hand_landmarks:
            hand = result.hand_landmarks[0]
            points = [(p.x * width, p.y * height) for p in hand]
            # the pen is between the thumb and the index finger
            tip = (int((points[4][0] + points[8][0]) / 2),
                int((points[4][1] + points[8][1]) / 2))
            mode = get_gesture(points, last_mode == "DRAW")
            finger = (int(points[8][0]), int(points[8][1]))

        # ---------- menu and result screens ----------
        if screen != "PLAY":
            if screen == "MENU":
                buttons = menu_buttons(width, height)
            else:
                buttons = {"MENU": (width // 2 - 200, height - 130, width // 2 - 20, height - 50),
                           "REPORT": (width // 2 + 20, height - 130, width // 2 + 200, height - 50)}
            active = button_at(buttons, finger)
            dwell = dwell + 1 if active and active == selected else 0
            selected = active

            frame[:] = (frame * 0.4).astype(np.uint8)
            if screen == "MENU":
                panel(frame, width // 2 - 280, 40, width // 2 + 280, 190)
                text(frame, "AirTutor", 118, 2.4, GOLD)
                text(frame, "Learn math by writing in the air", 165, 0.75, WHITE)
                text(frame, "Point at a level and hold", height - 60, 0.8, WHITE)
            else:
                panel(frame, width // 2 - 300, 40, width // 2 + 300, height - 150)
                text(frame, "Round finished!", 108, 1.5, WHITE)
                for i in range(3):
                    draw_star(frame, width // 2 + (i - 1) * 120, 190 - (15 if i == 1 else 0),
                            48, i < star_count(game.score, game.total))
                text(frame, f"Score: {game.score} / {game.total}", 290, 1.4, GREEN)
                text(frame, "Excellent!" if game.score >= 4 else "Keep practicing!", 335, 0.9, WHITE)
                weak = weakest(game.records)
                if weak:
                    text(frame, f"Practice more: {NAMES[weak][0]}", 375, 0.75, GOLD)
            draw_buttons(frame, buttons, active, min(dwell / DWELL, 1))
            draw_confetti(frame, confetti)
            if finger is not None:
                cv2.circle(frame, finger, 14, WHITE, -1, cv2.LINE_AA)
                cv2.circle(frame, finger, 8, RED, -1, cv2.LINE_AA)

            if active == "REPORT":
                if dwell == DWELL:  # open it only once
                    webbrowser.open(report.as_uri())
            elif dwell >= DWELL:
                if screen == "MENU":
                    game = Game(active)
                    screen = "PLAY"
                    speak(spoken_question(game.question))
                else:
                    screen = "MENU"
                canvas[:] = 0
                selected, dwell, previous, message = None, 0, None, ""
                last_mode, hold = "", 0

            cv2.imshow("AirTutor", frame)
            key = cv2.waitKey(1) & 0xFF
            if key == 27:
                break
            continue

        # how many frames the same gesture is held
        hold = hold + 1 if mode == last_mode else 1
        last_mode = mode

        if mode == "DRAW" and not message:
            if previous is not None:
                # smooth the movement of the finger
                tip = ((tip[0] + previous[0]) // 2, (tip[1] + previous[1]) // 2)
                cv2.line(canvas, previous, tip, YELLOW, 22)
            previous = tip
        else:
            previous = None

        if mode == "CLEAR" and hold == 15 and not message:
            canvas[:] = 0

        if mode == "CHECK" and hold == 12 and not message:
            reading = read_number(model, canvas)
            if reading is None or reading[1] < 0.6:
                message, color, go_next = "Not clear, write again", WHITE, False
            else:
                message, color, go_next = game.check(reading[0])
            message_until = time.time() + 2.5
            if color == GREEN:
                confetti = new_confetti(width)
                speak("Correct! Great job")
            elif color == WHITE:
                speak("Not clear, write again")
            elif go_next:
                speak(f"The answer is {game.answer}")
            else:
                speak("Try again")

        # ---------- screen ----------
        mask = canvas.any(axis=2)
        frame[mask] = canvas[mask]
        if tip is not None:
            cv2.circle(frame, tip, 12, WHITE, 2, cv2.LINE_AA)
            cv2.circle(frame, tip, 6, RED, -1, cv2.LINE_AA)
            needed = {"CHECK": 12, "CLEAR": 15}.get(mode)
            if needed and not message:  # loading circle around the finger
                cv2.ellipse(frame, tip, (30, 30), -90, 0, 360 * min(hold / needed, 1),
                            GOLD, 6, cv2.LINE_AA)

        panel(frame, width // 2 - 190, 10, width // 2 + 190, 100)
        text(frame, f"{game.question} = ?", 74, 1.8, WHITE)
        panel(frame, 12, 10, 200, 100)
        text(frame, game.level, 46, 0.7, GOLD, 106)
        text(frame, f"Score {game.score}", 82, 0.8, WHITE, 106)
        panel(frame, width - 200, 10, width - 12, 100)
        text(frame, mode, 66, 0.8, GOLD, width - 106)
        draw_progress(frame, game.records, 125)
        panel(frame, 12, height - 56, width - 12, height - 10)
        text(frame, "Pinch: Draw   Release: Pause   2 fingers: Check   Fist: Clear   M: Menu",
            height - 26, 0.6, WHITE)
        if message:
            panel(frame, width // 2 - 330, height // 2 - 55, width // 2 + 330, height // 2 + 45, NAVY, 0.88)
            text(frame, message, height // 2 + 10, 1.2, color)
        draw_confetti(frame, confetti)

        cv2.imshow("AirTutor", frame)
        key = cv2.waitKey(1) & 0xFF
        if key == 27:
            break
        if key == ord("m"):  # back to the menu
            screen, message = "MENU", ""
            canvas[:] = 0

    camera.release()
    cv2.destroyAllWindows()
    detector.close()


if __name__ == "__main__":
    main()
