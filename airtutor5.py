"""AirTutor - learn math by writing answers in the air.  (Stage 4)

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
FONT = cv2.FONT_HERSHEY_SIMPLEX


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


def bar(frame, top, bottom):
    """Draw a dark transparent bar."""
    frame[top:bottom] = (frame[top:bottom] * 0.35).astype(np.uint8)


def text(frame, message, y, size, color):
    """Write a centered line of text."""
    width = cv2.getTextSize(message, FONT, size, 2)[0][0]
    x = max(10, (frame.shape[1] - width) // 2)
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

    def table(titles, rows):
        head = "".join(f"<th>{t}</th>" for t in titles)
        body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows)
        return f"<table><tr>{head}</tr>{body}</table>"

    skills = ""
    for op, (correct, total) in by_operation(game.records).items():
        percent = round(100 * correct / total)
        skills += (f"<p>{NAMES[op][1]}: {correct} من {total} ({percent}%)</p>"
                f"<div class='line'><div style='width:{percent}%'></div></div>")
    weak = weakest(game.records)
    advice = f"محتاج تدريب أكتر على {NAMES[weak][1]}" if weak else "ممتاز! كل الإجابات صحيحة"
    average = sum(r["seconds"] for r in game.records) / max(len(game.records), 1)
    questions = [(f"<bdi dir='ltr'>{r['question']}</bdi>", "✅" if r["correct"] else "❌",
                r["tries"], r["seconds"]) for r in game.records]
    old = [(r["date"], r["level"], f"<bdi dir='ltr'>{r['score']} / {r['questions']}</bdi>")
        for r in rounds]

    page = f"""<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8">
<title>AirTutor Report</title>
<style>
body{{font-family:Tahoma,Arial;max-width:700px;margin:30px auto;padding:0 16px;background:#f5f7fb}}
h1{{color:#1f4e8c}} table{{width:100%;border-collapse:collapse;background:#fff}}
td,th{{border:1px solid #ccd;padding:8px;text-align:center}} th{{background:#1f4e8c;color:#fff}}
.line{{background:#ddd;height:16px}} .line div{{background:#2e9e4f;height:16px}}
.advice{{background:#fff3cd;padding:14px;font-size:20px}}
</style>
<h1>تقرير أداء الطالب - AirTutor</h1>
<p>{now} | المستوى: {game.level} | متوسط وقت السؤال: {average:.1f} ثانية</p>
<h2>النتيجة: <bdi dir="ltr">{game.score} / {game.total}</bdi></h2>
<p class="advice">{advice}</p>
<h2>الأداء في كل عملية</h2>{skills}
<h2>تفاصيل الأسئلة</h2>{table(["السؤال", "النتيجة", "المحاولات", "الوقت (ثانية)"], questions)}
<h2>آخر الجولات</h2>{table(["التاريخ", "المستوى", "النتيجة"], old)}
</html>"""
    path = Path(folder).resolve() / "report.html"
    path.write_text(page, encoding="utf-8")
    return path


# ---------- buttons ----------

def menu_buttons(width, height):
    """Three level buttons: name -> (x1, y1, x2, y2)."""
    gap = width // 20
    size = (width - 4 * gap) // 3
    top, bottom = height // 2 - 50, height // 2 + 50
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


def draw_buttons(frame, buttons, active, progress):
    colors = {"EASY": (60, 150, 60), "MEDIUM": (0, 140, 230), "HARD": (60, 60, 200)}
    for name, (x1, y1, x2, y2) in buttons.items():
        cv2.rectangle(frame, (x1, y1), (x2, y2), colors.get(name, (150, 90, 40)), -1)
        cv2.rectangle(frame, (x1, y1), (x2, y2), WHITE, 4 if name == active else 1)
        size = cv2.getTextSize(name, FONT, 0.9, 2)[0]
        cv2.putText(frame, name, ((x1 + x2 - size[0]) // 2, (y1 + y2 + size[1]) // 2),
                    FONT, 0.9, WHITE, 2, cv2.LINE_AA)
        if name == active:  # loading line
            cv2.rectangle(frame, (x1, y2 + 8), (x1 + int((x2 - x1) * progress), y2 + 18), YELLOW, -1)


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

    while True:
        success, frame = camera.read()
        if not success:
            print("Camera not found")
            break
        frame = cv2.flip(frame, 1)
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

            frame[:] = (frame * 0.45).astype(np.uint8)
            if screen == "MENU":
                text(frame, "AirTutor", 90, 2.2, YELLOW)
                text(frame, "Point at a level and hold", 140, 0.8, WHITE)
            else:
                text(frame, "Round finished!", 100, 1.6, YELLOW)
                text(frame, f"Score: {game.score} / {game.total}", 190, 1.5, GREEN)
                text(frame, "Excellent!" if game.score >= 4 else "Keep practicing!", 250, 1.0, WHITE)
            if screen == "RESULT":
                weak = weakest(game.records)
                if weak:
                    text(frame, f"Practice more: {NAMES[weak][0]}", 300, 0.8, YELLOW)
            draw_buttons(frame, buttons, active, min(dwell / DWELL, 1))
            if finger is not None:
                cv2.circle(frame, finger, 12, RED, -1)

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
                cv2.line(canvas, previous, tip, YELLOW, 18)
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
            cv2.circle(frame, tip, 10, RED, -1)

        bar(frame, 0, 90)
        text(frame, f"{game.question} = ?", 62, 1.8, WHITE)
        cv2.putText(frame, f"{game.level}  Score {game.score}/{game.total}", (10, 25), FONT, 0.6, GREEN, 2)
        cv2.putText(frame, mode, (width - 110, 25), FONT, 0.6, YELLOW, 2)
        bar(frame, height - 40, height)
        text(frame, "Pinch:Draw  Release:Pause  2 fingers:Check  Fist:Clear", height - 13, 0.5, WHITE)
        if message:
            bar(frame, height // 2 - 40, height // 2 + 30)
            text(frame, message, height // 2 + 8, 1.1, color)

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
