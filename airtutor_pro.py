"""AirTutor Pro - the same AI, with a modern interface in the browser.


Parents and the teacher have secret numbers (access.py).
Needs in the same folder: access.py, airtutor6.py, report_designs.py, explain.py, mastery.py,
gesture_ai.py, train_shapes.py, index.html, digits.keras, hand_landmarker.task
For Arabic writing: run train_arabic.py once (it makes arabic.keras)
For the shape game: run train_shapes.py once (it makes shapes.keras)
To learn from your handwriting: collect data in the AI Lab, then run finetune.py
Run:  python airtutor_pro.py          Stop: the exit button, or Ctrl + C
"""
import base64
import hashlib
import html
import json
import os
import random
import threading
import time
import webbrowser
from collections import Counter, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import cv2
import numpy as np

import access  # the secret numbers of the teacher and the parents
import airtutor6 as core  # reading digits, gestures, voice and report
import explain  # "why did the AI say that?"
import gesture_ai  # our own gesture model
import mastery  # Bayesian Knowledge Tracing
import report_designs  # the three report designs
import train_shapes  # the shape pictures (the same for training and for the camera)

PORT = 8765
STUDENTS_FILE = "students.json"
POINTS = {"EASY": 10, "MEDIUM": 20, "HARD": 30, "EXPERT": 40}
CHALLENGE_SECONDS = 90
SAMPLES_PER_DIGIT = 2  # in one lab round
core.LEVELS["EXPERT"] = "+-x/"  # the new level with division
core.NAMES["/"] = ("Division", "القسمة")
ARABIC_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
HOLD_NEEDED = {"CHECK": 12, "CLEAR": 15, "MENU": 18, "LIKE": 15}
SHAPES = {"circle": ("○", "دايرة", "a circle", None),  # sign, name, English, sides
        "square": ("□", "مربع", "a square", "4"),
        "triangle": ("△", "مثلث", "a triangle", "3"),
        "star": ("☆", "نجمة", "a star", None)}
SHAPE_POINTS = 10
BADGES = {  # id: (picture, name, how to get it)
    "first": ("🌟", "أول إجابة", "حل أول مسألة صح"),
    "streak": ("🔥", "سلسلة نار", "3 إجابات صح ورا بعض"),
    "perfect": ("🏆", "جولة كاملة", "5 من 5 في جولة"),
    "speed": ("⚡", "سريع جدًا", "5 إجابات صح في تحدي الوقت"),
    "divide": ("➗", "ملك القسمة", "حل مسألة قسمة صح"),
    "arabic": ("✍️", "خطاط", "جولة بالأرقام العربي"),
    "expert": ("🧠", "خبير", "3 نجوم في مستوى خبير"),
    "rich": ("💎", "500 نقطة", "اجمع 500 نقطة"),
    "shapes": ("📐", "رسام الأشكال", "4 أشكال صح في جولة"),
}


# ---------- students ----------

def load_students():
    try:
        return json.loads(Path(STUDENTS_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_students(students):
    Path(STUDENTS_FILE).write_text(json.dumps(students, ensure_ascii=False, indent=2),
                                encoding="utf-8")


def new_student():
    return {"mastery": {op: mastery.START for op in "+-x/"}, "practiced": {}, "points": 0,
            "correct": 0, "questions": 0, "rounds": 0, "history": [], "badges": [],
            "best_streak": 0}


def leaderboard(students):
    rows = [{"name": name, "points": s["points"], "rounds": s["rounds"],
             "accuracy": round(100 * s["correct"] / s["questions"]) if s["questions"] else 0}
            for name, s in students.items() if s["questions"] or s["points"]]
    return sorted(rows, key=lambda r: (-r["points"], -r["accuracy"]))[:8]


def teacher_summary(students):
    """Every student and the whole class, for the teacher."""
    rows, totals = [], {}
    for name, s in students.items():
        if not s["questions"]:
            continue
        practiced = s.get("practiced", {})
        for op, (correct, total) in practiced.items():
            c, t = totals.get(op, (0, 0))
            totals[op] = (c + correct, t + total)
        wrong = {op: c / t for op, (c, t) in practiced.items() if c < t}
        rows.append({"name": name, "rounds": s["rounds"], "points": s["points"],
                     "accuracy": round(100 * s["correct"] / s["questions"]),
                     "skills": {op: round(100 * c / t) for op, (c, t) in practiced.items()},
                     "mastery": {op: round(100 * v) for op, v in s.get("mastery", {}).items()
                                if op in practiced},
                    "weak": core.NAMES[min(wrong, key=wrong.get)][1] if wrong else None})
    skills = [{"op": op, "name": core.NAMES[op][1], "percent": round(100 * c / t), "total": t}
            for op, (c, t) in totals.items()]
    skills.sort(key=lambda k: k["percent"])
    return {"students": sorted(rows, key=lambda r: r["accuracy"]), "class": skills}


def earned_badges(student, game, lang, timed, stars):
    """All the badges this round deserves."""
    right = [r for r in game.records if r["correct"]]
    rules = {"first": bool(right),
            "streak": game.best_streak >= 3,
            "perfect": game.total >= core.ROUND and game.score == game.total,
            "speed": timed and game.score >= 5,
            "divide": any(r["operation"] == "/" for r in right),
            "arabic": lang == "ar" and bool(right),
            "expert": game.level == "EXPERT" and stars == 3,
            "rich": student["points"] >= 500}
    return [badge for badge, done in rules.items() if done]


def profile(students, name):
    """One student: points, progress over the rounds, skills and badges."""
    s = students.get(name) or new_student()
    practiced = s.get("practiced", {})
    return {"name": name, "points": s["points"], "rounds": s["rounds"],
            "accuracy": round(100 * s["correct"] / s["questions"]) if s["questions"] else 0,
            "streak": s.get("best_streak", 0), "history": s.get("history", []),
            "skills": [{"name": core.NAMES[op][1], "percent": round(100 * c / t), "total": t}
                    for op, (c, t) in practiced.items()],
            "mastery": [{"name": core.NAMES[op][1], "percent": round(100 * v),
                         "next": round(100 * mastery.chance_correct(v)),
                        "done": v >= mastery.MASTERED}
                        for op, v in s.get("mastery", {}).items() if op in practiced],
            "badges": [{"icon": icon, "name": title, "how": how,
                        "earned": key in s.get("badges", [])}
                    for key, (icon, title, how) in BADGES.items()]}


def parent_view(students, name):
    """What a parent may see: only their own child."""
    practiced = students[name].get("practiced", {})
    wrong = {op: c / t for op, (c, t) in practiced.items() if c < t}
    return {**profile(students, name),
            "weak": core.NAMES[min(wrong, key=wrong.get)][1] if wrong else None}


def private(engine, doors, path, data):
    """The pages that need a secret number. Returns the answer, or None if unknown."""
    name, pin = str(data.get("name", "")), data.get("pin")
    with engine.lock:
        if path == "/teacher/setup":  # only the first time
            return {"ok": not doors.has("teacher") and doors.set("teacher", pin)}
        if path == "/parent":
            if name not in engine.students:
                return {"ok": False, "wait": 0}
            ok, wait = doors.check(access.parent(name), pin)
            return {"ok": ok, "wait": wait,
                    **({"child": parent_view(engine.students, name)} if ok else {})}
        if path not in ("/teacher", "/teacher/parent"):
            return None
        ok, wait = doors.check("teacher", pin)
        if not ok:
            return {"ok": False, "wait": wait}
        if path == "/teacher/parent":  # the teacher gives, changes or removes a parent's number
            if name not in engine.students:
                return {"ok": False, "wait": 0}
            if data.get("parentPin") == "":
                doors.remove(access.parent(name))
            elif not doors.set(access.parent(name), data.get("parentPin")):
                return {"ok": False, "wait": 0}
        return {"ok": True, **teacher_summary(engine.students),
                "parents": [{"name": n, "hasPin": doors.has(access.parent(n))}
                            for n in engine.students]}


# ---------- the AI lab (our own data) ----------

def lab_summary():
    """How much data we collected, and the fine-tuning results."""
    summary = {}
    for lang in ("en", "ar"):
        files = list(Path("dataset", lang).glob("*.png"))
        try:
            result = json.loads(Path(f"finetune_{lang}.json").read_text())
        except (OSError, ValueError):
            result = None
        summary[lang] = {"samples": len(files),
                        "people": len({f.stem.split("_")[1] for f in files}),
                        "result": result}
    return summary


# ---------- adaptive learning ----------

class AdaptiveGame(core.Game):
    def __init__(self, level, known):
        self.known = known  # operation -> chance that the student knows it (BKT)
        self.streak = self.best_streak = 0  # correct answers one after another
        super().__init__(level)

    def weights(self):
        return mastery.question_weights(core.LEVELS[self.level], self.known)

    def new_question(self):
        weights = self.weights()
        sign = random.choices(list(weights), weights=list(weights.values()))[0]
        previous = getattr(self, "question", None)
        biggest = 5 if self.level == "EASY" else 9
        while True:  # do not repeat the last question
            a, b = random.randint(1, biggest), random.randint(1, biggest)
            if sign == "-":
                a, b = max(a, b), min(a, b)
            if sign == "/":
                a = a * b  # so the result is a whole number
            self.question = f"{a} {'÷' if sign == '/' else sign} {b}"
            if self.question != previous:
                break
        self.answer = (a + b if sign == "+" else a - b if sign == "-"
                       else a * b if sign == "x" else a // b)
        self.operation, self.tries, self.started = sign, 0, time.time()

    def record(self, correct):
        # Knowledge Tracing looks at the first try only
        first_try = correct and self.tries == 0
        self.known[self.operation] = mastery.update(self.known[self.operation], first_try)
        self.streak = self.streak + 1 if correct else 0
        self.best_streak = max(self.best_streak, self.streak)
        super().record(correct)


# ---------- gestures ----------

def pro_gesture(points, drawing):
    """The usual gestures, plus three fingers to open the menu."""
    mode = core.get_gesture(points, drawing)
    if mode == "PAUSE":
        def distance(i):
            return np.hypot(points[i][0] - points[0][0], points[i][1] - points[0][1])
        up = [distance(i) > 1.1 * distance(i - 2) for i in (8, 12, 16, 20)]
        if up == [True, True, True, False]:
            return "MENU"
    return mode


def find_digits(canvas, smallest):
    """The box of every digit, from left to right."""
    gray = canvas.max(axis=2)
    contours, _ = cv2.findContours(gray, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    merged = []
    for x, y, w, h in sorted(cv2.boundingRect(c) for c in contours):
        if merged:
            px, py, pw, ph = merged[-1]
            if min(px + pw, x + w) - max(px, x) > 0.3 * min(pw, w):  # same digit
                left, top = min(px, x), min(py, y)
                merged[-1] = (left, top, max(px + pw, x + w) - left, max(py + ph, y + h) - top)
                continue
        merged.append((x, y, w, h))
    return [b for b in merged if max(b[2], b[3]) >= smallest]


def prepare_arabic(gray, box):
    """Turn one digit into a 28x28 picture like the Arabic training data."""
    x, y, w, h = box
    digit = cv2.copyMakeBorder(gray[y:y + h, x:x + w], 6, 6, 6, 6, cv2.BORDER_CONSTANT, value=0)
    if max(w, h) > 300:  # a very big digit: make the line thicker before shrinking
        digit = cv2.dilate(digit, np.ones((max(w, h) // 40,) * 2, np.uint8))
    h, w = digit.shape
    scale = 20 / max(h - 8, w - 8)
    size = (max(1, round(w * scale)), max(1, round(h * scale)))
    small = cv2.resize(digit, size, interpolation=cv2.INTER_AREA)
    result = np.zeros((32, 32), np.uint8)
    h, w = small.shape
    result[(32 - h) // 2:(32 - h) // 2 + h, (32 - w) // 2:(32 - w) // 2 + w] = small
    return result[2:30, 2:30]


# ---------- the engine ----------

class Engine:
    """All the game logic. The camera sends it one frame at a time."""

    def __init__(self, model, arabic=None, shape_model=None, gesture_model=None):
        self.pages = {}  # the reports of the last round
        self.shape_model, self.gesture_model = shape_model, gesture_model
        self.shapes = None  # not None in the shape game
        self.recording = None  # not None while recording gestures
        self.training = False
        self.recent = deque(maxlen=5)  # the last answers of the gesture model
        self.answers = []  # what the AI read in this round, for "why?"
        self.strokes = []  # the lines drawn in the air
        self.use_model = gesture_model is not None and bool(
            (gesture_ai.result() or {}).get("use"))
        self.model, self.arabic = model, arabic
        self.base = {"en": model, "ar": arabic}  # the models before fine-tuning
        self.lab = None  # not None while collecting data
        self.lang, self.timed = "en", False
        self.deadline = self.pause_started = None
        self.lock = threading.RLock()
        self.model_lock = threading.Lock()
        self.students = load_students()
        self.screen, self.name, self.game = "home", "", None
        self.canvas = self.previous = None
        self.mode, self.hold, self.finger = "NO HAND", 0, None
        self.message, self.go_next, self.message_until = None, False, 0
        self.reading, self.reading_id, self.celebrate = [], 0, 0
        self.result, self.error = None, ""
        self.paused = False

    # --- actions from the browser ---
    def start(self, name, level, lang="en", timed=False):
        with self.lock:
            name = " ".join(str(name).split())[:24]
            if not name or level not in core.LEVELS or lang not in ("en", "ar"):
                return False
            if lang == "ar" and self.arabic is None:
                return False
            self.lang, self.timed = lang, bool(timed)
            self.lab = self.shapes = self.recording = None
            self.deadline = self.pause_started = None
            self.name, self.answers = name, []
            student = self.students.setdefault(name, new_student())
            known = student.setdefault("mastery", {})
            for op in "+-x/":
                known.setdefault(op, mastery.START)
            self.game = AdaptiveGame(level, known)
            self.screen, self.result, self.reading = "play", None, []
            self.reset_drawing()
            self.say_question()
            return True

    def start_lab(self, name, lang):
        """Collect data: the program asks for digits and saves the writing."""
        with self.lock:
            name = " ".join(str(name).split())[:24]
            if not name or lang not in ("en", "ar") or self.base[lang] is None:
                return False
            # the Arabic zero is a rule (a dot), so the model does not learn it
            digits = list(range(1 if lang == "ar" else 0, 10)) * SAMPLES_PER_DIGIT
            random.shuffle(digits)
            self.name, self.lang, self.timed, self.game = name, lang, False, None
            self.shapes = self.recording = None
            self.answers = []
            self.lab = {"targets": digits, "index": 0, "correct": 0}
            self.screen, self.result, self.reading = "play", None, []
            self.reset_drawing()
            self.say_target()
            return True

    def say_target(self):
        core.speak(f"Write the number {self.lab['targets'][self.lab['index']]}")

    def check_lab(self, now):
        lab = self.lab
        target = lab["targets"][lab["index"]]
        # always judged by the old model, to measure it honestly
        number, details = self.read_answer(self.base[self.lang])
        self.reading, self.reading_id, self.go_next = details, self.reading_id + 1, False
        self.message_until = now + 1.5
        if len(details) != 1 or details[0]["dot"]:
            self.message = {"text": "اكتب رقم واحد وبحجم كبير", "kind": "info"}
            return
        try:
            folder = Path("dataset", self.lang)
            folder.mkdir(parents=True, exist_ok=True)
            person = hashlib.sha1(self.name.encode()).hexdigest()[:6]
            png = base64.b64decode(details[0]["image"])
            (folder / f"{target}_{person}_{time.time_ns()}.png").write_bytes(png)
        except OSError as problem:
            print("Could not save:", problem)
            self.message = {"text": "الصورة متحفظتش، جرب تاني", "kind": "bad"}
            return
        self.go_next = True
        if number == target:
            lab["correct"] += 1
            self.message = {"text": "اتحفظت، والموديل قرأها صح ✔", "kind": "good"}
        else:
            read = "مش متأكد" if number is None else self.show_number(number)
            self.message = {"text": f"اتحفظت، والموديل قرأها: {read}", "kind": "bad"}

    def next_target(self):
        self.lab["index"] += 1
        self.reading = []
        if self.lab["index"] < len(self.lab["targets"]):
            self.say_target()
        else:
            self.result = {"lab": True, "score": self.lab["correct"],
                        "total": len(self.lab["targets"])}
            self.screen = "result"
            self.celebrate += 1
            core.speak("Thank you. The data is saved")

    # --- the shape game ---
    def start_shapes(self, name):
        with self.lock:
            name = " ".join(str(name).split())[:24]
            if not name or self.shape_model is None:
                return False
            targets = []
            while len(targets) < core.ROUND:
                choice = random.choice(list(SHAPES))
                if not targets or targets[-1] != choice:
                    targets.append(choice)
            self.name, self.lang, self.timed, self.game = name, "en", False, None
            self.lab = self.recording = None
            self.answers = []
            self.students.setdefault(name, new_student())
            self.shapes = {"targets": targets, "records": [], "tries": 0}
            self.screen, self.result, self.reading = "play", None, []
            self.reset_drawing()
            self.new_shape()
            return True

    def new_shape(self):
        s = self.shapes
        _, name, english, sides = SHAPES[s["targets"][len(s["records"])]]
        s["tries"] = 0
        if sides and random.random() < 0.5:
            s["question"] = f"ارسم شكل له {sides} أضلاع"
            core.speak(f"Draw a shape with {sides} sides")
        else:
            s["question"] = f"ارسم {name}"
            core.speak(f"Draw {english}")

    def read_shape(self):
        """Return (name of the shape or None, what the screen shows)."""
        strokes = [line for line in self.strokes if len(line) > 1]
        if not strokes or sum(len(line) for line in strokes) < 8:
            return None, []
        image = train_shapes.prepare(strokes)
        with self.model_lock:
            probs = np.array(self.shape_model.predict(
                image.reshape(1, 28, 28, 1) / 255.0, verbose=0))[0]
        best = int(np.argmax(probs))
        details = [{"image": explain.to_text(image), "dot": False, "digit": best,
                    "probs": [round(float(v), 4) for v in probs],
                    "labels": [SHAPES[c][0] if c in SHAPES else "✕" for c in train_shapes.CLASSES]}]
        self.remember(self.shapes["question"], [image], [False], self.shape_model,
                    details[0]["labels"])
        name = train_shapes.CLASSES[best]
        return (name if probs[best] >= 0.6 and name in SHAPES else None), details

    def check_shape(self, now):
        s = self.shapes
        target = s["targets"][len(s["records"])]
        shape, self.reading = self.read_shape()
        self.reading_id += 1
        self.go_next = False
        self.message_until = now + 2.5
        if shape is None:
            self.message = {"text": "الشكل مش واضح، ارسمه تاني", "kind": "info"}
            core.speak("Not clear, draw again")
        elif shape == target:
            s["records"].append(True)
            self.go_next = True
            self.celebrate += 1
            self.message = {"text": f"برافو! دي {SHAPES[shape][1]} ✔" if shape in ("circle", "star")
                            else f"برافو! ده {SHAPES[shape][1]} ✔", "kind": "good"}
            core.speak("Correct! Great job")
        else:
            s["tries"] += 1
            seen = SHAPES[shape][1]
            if s["tries"] < 2:
                self.message = {"text": f"أنا شايف {seen}، حاول تاني", "kind": "bad"}
                core.speak("Try again")
            else:
                s["records"].append(False)
                self.go_next = True
                self.message = {"text": f"المطلوب كان: {SHAPES[target][1]} {SHAPES[target][0]}",
                                "kind": "bad"}
                core.speak(f"It was {SHAPES[target][2]}")

    def finish_shapes(self):
        score, total = sum(self.shapes["records"]), len(self.shapes["records"])
        student = self.students[self.name]
        gained = score * SHAPE_POINTS
        student["points"] += gained
        owned = student.setdefault("badges", [])
        new = [b for b, done in (("shapes", score >= 4), ("rich", student["points"] >= 500))
            if done and b not in owned]
        owned.extend(new)
        try:
            save_students(self.students)
        except OSError as problem:
            print("Could not save:", problem)
        self.result = {"shapes": True, "score": score, "total": total, "points": gained,
                    "stars": core.star_count(score, total),
                    "badges": [{"icon": BADGES[b][0], "name": BADGES[b][1]} for b in new]}
        self.screen = "result"
        self.celebrate += 1
        core.speak(f"Round finished. Your score is {score} out of {total}")

    # --- recording our own gestures ---
    def start_recording(self, name):
        with self.lock:
            if self.training:
                return False
            self.name = " ".join(str(name).split())[:24]
            self.lang, self.timed, self.game = "en", False, None
            self.lab = self.shapes = None
            self.recording = {"steps": [(r, g) for r in (1, 2) for g in gesture_ai.NAMES],
                            "index": 0, "ready_at": None, "frames": [], "seen": None,
                            "points": [], "labels": [], "rounds": []}
            self.screen, self.result, self.reading = "play", None, []
            self.reset_drawing()
            return True

    def record_frame(self, points, now):
        r = self.recording
        if r["seen"] is None or points is not None:
            r["seen"] = now
        if now - r["seen"] > 8:  # hide your hand to cancel
            self.menu()
            return
        turn, gesture = r["steps"][r["index"]]
        if r["ready_at"] is None:
            r["ready_at"] = now + 3  # time to get ready
            core.speak("Get ready")
        if points is None or now < r["ready_at"]:
            return
        r["frames"].append(points)
        if len(r["frames"]) < gesture_ai.FRAMES:
            return
        r["points"] += r["frames"]
        r["labels"] += [gesture_ai.NAMES.index(gesture)] * len(r["frames"])
        r["rounds"] += [turn] * len(r["frames"])
        r["frames"], r["ready_at"] = [], None
        r["index"] += 1
        if r["index"] == len(r["steps"]):
            self.finish_recording()

    def finish_recording(self):
        r, self.recording = self.recording, None
        self.screen, self.training = "result", True
        self.result = {"gestures": True, "training": True}
        core.speak("Thank you. Now the model is learning")
        self.trainer = threading.Thread(
            target=self.train_gestures, args=(r["points"], r["labels"], r["rounds"]), daemon=True)
        self.trainer.start()

    def train_gestures(self, points, labels, rounds):
        try:
            gesture_ai.add_data(points, labels, rounds)
            model, values = gesture_ai.train(pro_gesture)
        except Exception as problem:  # show it instead of waiting forever
            print("Training failed:", problem)
            outcome = {"gestures": True, "failed": True}
        else:
            self.gesture_model, self.use_model = model, values["use"]
            outcome = {"gestures": True, **{k: values[k] for k in
                    ("accuracy", "model_shared", "rules_shared", "use")}}
            self.celebrate += 1
        with self.lock:
            self.training = False
            if self.screen == "result" and self.result and self.result.get("gestures"):
                self.result = outcome

    def use_gestures(self, on):
        with self.lock:
            values = gesture_ai.result()
            if values is None or self.gesture_model is None:
                return False
            values["use"] = self.use_model = bool(on)
            gesture_ai.save_result(values)
            if self.result and self.result.get("gestures"):
                self.result = {**self.result, "use": values["use"]}
            return True

    def forget_gestures(self):
        with self.lock:
            if self.training:
                return False
            gesture_ai.forget()
            self.gesture_model, self.use_model = None, False
            return True

    def gesture_of(self, points, playing):
        """The gesture: from our model while playing (if turned on), else from the rules."""
        rule = pro_gesture(points, self.mode == "DRAW")
        if not (playing and self.use_model):
            self.recent.clear()
            return rule
        x = gesture_ai.features(points)[None]
        probs = np.asarray(self.gesture_model(x, training=False))[0]
        best = int(np.argmax(probs))
        self.recent.append(gesture_ai.NAMES[best] if probs[best] >= 0.7 else "PAUSE")
        if rule == "MENU":
            return rule  # the way out always works
        return Counter(list(self.recent)[-3:]).most_common(1)[0][0]

    # --- why did the AI say that? ---
    def remember(self, question, images, dots, model, labels=None):
        self.answers.append({"question": question, "images": images, "dots": dots,
                            "model": model, "labels": labels, "lang": self.lang})
        del self.answers[:-12]

    def explanation(self, index):
        """The heat maps of one answer (index -1 is the last one)."""
        with self.lock:
            if not self.answers:
                return {"count": 0}
            count = len(self.answers)
            index = max(0, min(index if index >= 0 else count + index, count - 1))
            answer = self.answers[index]
        digits = []
        for image, dot in zip(answer["images"], answer["dots"]):
            if dot:
                digits.append({"dot": True, "original": explain.to_text(image)})
                continue
            with self.model_lock:
                digits.append(explain.explain(answer["model"], image))
        return {"count": count, "index": index, "question": answer["question"],
                "labels": answer["labels"], "lang": answer["lang"], "digits": digits}

    def say_question(self):
        core.speak(core.spoken_question(self.game.question.replace("÷", "divided by")))

    def show_number(self, number):
        return str(number).translate(ARABIC_DIGITS) if self.lang == "ar" else str(number)

    def menu(self):
        with self.lock:
            self.screen, self.lab = "home", None
            self.shapes = self.recording = None
            self.reset_drawing()

    def resume(self):
        with self.lock:
            self.paused, self.hold, self.mode, self.previous = False, 0, "NO HAND", None

    def reset_drawing(self):
        self.paused = False
        self.clear_drawing()
        self.previous, self.message, self.hold, self.mode = None, None, 0, "NO HAND"

    def clear_drawing(self):
        self.strokes = []
        if self.canvas is not None:
            self.canvas[:] = 0

    # --- reading the answer ---
    def read_answer(self, model=None):
        """Return (number or None, details of every digit for the screen)."""
        arabic = self.lang == "ar"
        # the Arabic zero is a small dot, so small shapes are allowed in Arabic
        boxes = find_digits(self.canvas, 12 if arabic else 50)
        if not 1 <= len(boxes) <= 2:
            return None, []
        gray = self.canvas.max(axis=2)
        images = [(prepare_arabic if arabic else core.prepare)(gray, b) for b in boxes]
        dots = [arabic and max(b[2], b[3]) < 60 for b in boxes]
        batch = np.array(images).reshape(-1, 28, 28, 1) / 255.0
        with self.model_lock:
            model = model or (self.arabic if arabic else self.model)
            probs = np.array(model.predict(batch, verbose=0))
        if self.game is not None:
            self.remember(self.game.question, images, dots, model)
        details = []
        for image, p, dot in zip(images, probs, dots):
            if dot:  # a rule, not the model: a small dot is zero
                p[:] = 0
                p[0] = 1
            png = cv2.imencode(".png", image)[1].tobytes()
            details.append({"image": base64.b64encode(png).decode(), "dot": bool(dot),
                            "digit": int(np.argmax(p)),
                            "probs": [round(float(v), 4) for v in p]})
        if min(float(p.max()) for p in probs) < 0.6:
            return None, details
        return int("".join(str(d["digit"]) for d in details)), details

    def check(self, now):
        if self.lab is not None:
            return self.check_lab(now)
        if self.shapes is not None:
            return self.check_shape(now)
        number, self.reading = self.read_answer()
        self.reading_id += 1
        self.go_next = False
        if number is None:
            self.message = {"text": "الكتابة مش واضحة، اكتب تاني", "kind": "info"}
            core.speak("Not clear, write again")
        else:
            _, color, self.go_next = self.game.check(number)
            if color == core.GREEN:
                self.celebrate += 1
                self.message = {"text": f"إجابة صحيحة! برافو ({self.show_number(number)})", "kind": "good"}
                core.speak("Correct! Great job")
            elif self.go_next:
                self.message = {"text": f"الإجابة الصحيحة {self.show_number(self.game.answer)}", "kind": "bad"}
                core.speak(f"The answer is {self.game.answer}")
            else:
                self.message = {"text": f"قرأت {self.show_number(number)}، حاول تاني", "kind": "bad"}
                core.speak("Try again")
        self.message_until = now + (1.5 if self.timed else 2.5)

    def finish_round(self):
        game, student = self.game, self.students[self.name]
        gained = game.score * POINTS[game.level]
        student["points"] += gained
        student["correct"] += game.score
        student["questions"] += game.total
        student["rounds"] += 1
        practiced = student.setdefault("practiced", {})
        for op, (correct, total) in core.by_operation(game.records).items():
            c, t = practiced.get(op, (0, 0))
            practiced[op] = [c + correct, t + total]
        stars = ((3 if game.score >= 6 else 2 if game.score >= 4 else 1 if game.score else 0)
                if self.timed else core.star_count(game.score, game.total))
        student["best_streak"] = max(student.get("best_streak", 0), game.best_streak)
        if game.total:
            history = student.setdefault("history", [])
            history.append({"date": time.strftime("%Y-%m-%d %H:%M"), "level": game.level,
                            "score": game.score, "total": game.total, "points": gained})
            del history[:-20]  # keep the last 20 rounds
        owned = student.setdefault("badges", [])
        new = [b for b in earned_badges(student, game, self.lang, self.timed, stars)
            if b not in owned]
        owned.extend(new)
        self.pages = report_designs.build_pages(
            self.name, game, student, self.lang, self.timed, stars, gained,
            [BADGES[b][:2] for b in new])
        try:
            save_students(self.students)
            folder = Path("reports") / hashlib.sha1(self.name.encode()).hexdigest()[:10]
            folder.mkdir(parents=True, exist_ok=True)
            core.save_report(game, folder)  # adds the round to results.csv (opens in Excel)
            (folder / "report.html").unlink(missing_ok=True)  # the old design
            for design, page in self.pages.items():
                (folder / f"report_{design}.html").write_text(page, encoding="utf-8")
        except OSError as problem:
            print("Could not save:", problem)
        weak = core.weakest(game.records)
        self.result = {"score": game.score, "total": game.total, "points": gained,
                    "stars": stars, "timed": self.timed, "level": game.level,
                    "streak": game.best_streak, "date": time.strftime("%Y-%m-%d"),
                    "badges": [{"icon": BADGES[b][0], "name": BADGES[b][1]} for b in new],
                    "certificate": game.total >= core.ROUND and game.score == game.total,
                    "weak": core.NAMES[weak][1] if weak else None}
        self.screen = "result"
        if stars == 3 or new:
            self.celebrate += 1
        core.speak(f"Round finished. Your score is {game.score} out of {game.total}")

    # --- one frame ---
    def step(self, points, width, height, now):
        """points: the 21 hand points in pixels, or None if there is no hand."""
        with self.lock:
            if self.canvas is None or self.canvas.shape[:2] != (height, width):
                self.canvas = np.zeros((height, width, 3), np.uint8)
            if self.screen == "play" and self.timed and not self.paused:
                if self.deadline is None:
                    self.deadline = now + CHALLENGE_SECONDS
                elif now >= self.deadline and self.message is None:
                    self.finish_round()
            if self.screen == "play" and self.message and now > self.message_until:
                self.clear_drawing()
                self.message = None
                if self.go_next and self.shapes is not None:
                    self.reading = []
                    if len(self.shapes["records"]) >= core.ROUND:
                        self.finish_shapes()
                    else:
                        self.new_shape()
                elif self.go_next and self.lab is not None:
                    self.next_target()
                elif self.go_next:
                    if (self.game.total >= core.ROUND and not self.timed) or (
                            self.timed and now >= self.deadline):
                        self.finish_round()
                    else:
                        self.game.new_question()
                        self.reading = []
                        self.say_question()

            mode, pen, self.finger = "NO HAND", None, None
            if self.recording is not None and self.screen == "play":
                self.mode, self.hold = "NO HAND" if points is None else "RECORD", 0
                self.record_frame(points, now)
                return None
            playing = self.screen == "play" and not self.paused
            if points is not None:
                mode = self.gesture_of(points, playing)
                pen = (int((points[4][0] + points[8][0]) / 2),
                    int((points[4][1] + points[8][1]) / 2))
                self.finger = [round(points[8][0] / width, 3), round(points[8][1] / height, 3)]
            self.hold = self.hold + 1 if mode == self.mode else 1
            self.mode = mode

            if self.screen == "play" and not self.paused and self.pause_started is not None:
                if self.deadline is not None:  # the clock stops while paused
                    self.deadline += now - self.pause_started
                self.pause_started = None
            if self.screen != "play" or self.paused:
                self.previous = None
                return None
            free = self.message is None
            if free and mode == "MENU" and self.hold == HOLD_NEEDED["MENU"]:
                self.paused, self.pause_started = True, now
            if mode == "DRAW" and free:
                if self.previous is not None:
                    pen = ((pen[0] + self.previous[0]) // 2, (pen[1] + self.previous[1]) // 2)
                    cv2.line(self.canvas, self.previous, pen, core.YELLOW, 22)
                    self.strokes[-1].append(pen)
                else:
                    self.strokes.append([pen])
                self.previous = pen
            else:
                self.previous = None
            if free and mode == "CLEAR" and self.hold == HOLD_NEEDED["CLEAR"]:
                self.clear_drawing()
                self.reading = []
            if free and mode == "LIKE" and self.hold == HOLD_NEEDED["LIKE"]:
                if self.game is not None:
                    self.say_question()
            if free and mode == "CHECK" and self.hold == HOLD_NEEDED["CHECK"]:
                self.check(now)
            return pen

    def picture(self, frame, pen):
        """Put the drawing and the pen on the camera picture."""
        if self.screen == "play" and self.canvas is not None:
            mask = self.canvas.any(axis=2)
            if mask.any():
                # a soft light around the writing (made small first, so it is fast)
                size = (frame.shape[1], frame.shape[0])
                small = cv2.resize(self.canvas, (size[0] // 4, size[1] // 4))
                glow = cv2.resize(cv2.GaussianBlur(small, (0, 0), 4), size)
                cv2.add(frame, glow, dst=frame)
            frame[mask] = self.canvas[mask]
            if pen is not None:
                cv2.circle(frame, pen, 12, (255, 255, 255), 2, cv2.LINE_AA)
                cv2.circle(frame, pen, 6, (0, 0, 255), -1, cv2.LINE_AA)
        return frame

    def time_left(self):
        if not self.timed:
            return None
        if self.deadline is None:
            return CHALLENGE_SECONDS
        now = self.pause_started if self.paused else time.time()
        return max(0, int(np.ceil(self.deadline - now)))

    def state(self):
        with self.lock:
            data = {"hasShapes": self.shape_model is not None, "gestureAI": self.use_model,
                    "canExplain": bool(self.answers), "screen": self.screen, "name": self.name, "mode": self.mode,
                    "finger": self.finger, "message": self.message, "result": self.result,
                    "reading": self.reading, "readingId": self.reading_id,
                    "lang": self.lang, "hasArabic": self.arabic is not None,
                    "timeLeft": self.time_left(),
                    "celebrate": self.celebrate, "error": self.error, "paused": self.paused,
                    "progress": min(self.hold / HOLD_NEEDED[self.mode], 1)
                    if self.mode in HOLD_NEEDED and self.message is None and not self.paused else 0}
            if self.lab is not None and self.screen == "play":
                lab = self.lab
                data["lab"] = {"target": lab["targets"][min(lab["index"], len(lab["targets"]) - 1)],
                            "index": lab["index"], "total": len(lab["targets"])}
            if self.shapes is not None and self.screen == "play":
                s = self.shapes
                hint = s["targets"][min(len(s["records"]), core.ROUND - 1)]
                data["shapes"] = {"question": s.get("question", ""), "records": s["records"],
                                "total": core.ROUND,
                                "hint": SHAPES[hint][0] if s["tries"] else None}
            if self.recording is not None:
                r = self.recording
                turn, gesture = r["steps"][r["index"]]
                icon, title, how = gesture_ai.GESTURES[gesture]
                wait = 3 if r["ready_at"] is None else max(0, r["ready_at"] - time.time())
                data["recording"] = {"icon": icon, "name": title, "how": how, "round": turn,
                                    "step": r["index"] + 1, "steps": len(r["steps"]),
                                    "wait": int(np.ceil(wait)),
                                    "done": round(len(r["frames"]) / gesture_ai.FRAMES, 2)}
            if self.game is not None:
                weights = self.game.weights()
                data["game"] = {
                    "level": self.game.level, "question": self.game.question,
                    "score": self.game.score, "round": None if self.timed else core.ROUND,
                    "streak": self.game.streak, "tries": self.game.tries,
                    "records": [r["correct"] for r in self.game.records],
                    "skills": [{"name": core.NAMES[op][1],
                                "mastery": round(100 * self.game.known[op]),
                                "done": self.game.known[op] >= mastery.MASTERED,
                                "chance": round(100 * w)} for op, w in weights.items()]}
            return data


# ---------- model evaluation ----------

def evaluate_model(engine):
    """Test the model on the 10,000 MNIST test pictures (saved after the first time)."""
    cache = Path("evaluation.json")
    model_time = os.path.getmtime("digits.keras") if os.path.exists("digits.keras") else 0
    if cache.exists() and cache.stat().st_mtime >= model_time:
        return json.loads(cache.read_text())
    import keras
    (_, _), (x, y) = keras.datasets.mnist.load_data()
    x = x.reshape(-1, 28, 28, 1).astype("float32") / 255
    with engine.model_lock:
        guess = np.argmax(engine.base["en"].predict(x, batch_size=256, verbose=0), axis=1)
    matrix = np.zeros((10, 10), int)
    np.add.at(matrix, (y, guess), 1)
    result = {"accuracy": round(100 * float(np.mean(guess == y)), 2), "count": len(y),
            "wrong": int(np.sum(guess != y)), "matrix": matrix.tolist(),
            "parameters": int(engine.base["en"].count_params())}
    cache.write_text(json.dumps(result))
    return result


def saved(name):
    """Training results saved in a json file, or None."""
    try:
        return json.loads(Path(name).read_text())
    except (OSError, ValueError):
        return None


# ---------- the local web server ----------

class Video:
    """The latest camera picture, shared with the browser."""

    def __init__(self):
        self.ready = threading.Condition()
        self.jpeg, self.number, self.running = None, 0, True

    def put(self, jpeg):
        with self.ready:
            self.jpeg, self.number = jpeg, self.number + 1
            self.ready.notify_all()


def make_server(engine, video, port=PORT):
    doors = access.Doors()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def local(self):  # only pages from this computer
            return self.headers.get("Host", "").split(":")[0] in ("127.0.0.1", "localhost")

        def send(self, body, kind="application/json; charset=utf-8", code=200):
            if not isinstance(body, bytes):
                body = json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = self.path.split("?")[0]
            if not self.local():
                self.send({}, code=403)
            elif path == "/":
                self.send(Path("index.html").read_bytes(), "text/html; charset=utf-8")
            elif path == "/state":
                self.send(engine.state())
            elif path == "/leaderboard":
                with engine.lock:
                    self.send(leaderboard(engine.students))
            elif path == "/evaluation":
                try:
                    english = evaluate_model(engine)
                except Exception as problem:
                    english = {"error": str(problem)}
                self.send({"english": english, "arabic": saved("comparison.json"),
                        "shapes": saved("shapes.json"), "gestures": gesture_ai.result()})
            elif path == "/lab":
                values = gesture_ai.result()
                self.send({**lab_summary(), "gestures": {
                    "frames": len(gesture_ai.load_data()[1]), "training": engine.training,
                    "ready": engine.gesture_model is not None, "result": values}})
            elif path == "/explain":
                number = parse_qs(urlsplit(self.path).query).get("i", ["-1"])[0]
                try:
                    self.send(engine.explanation(int(number)))
                except ValueError:
                    self.send({}, code=400)
            elif path == "/profile":
                name = parse_qs(urlsplit(self.path).query).get("name", [""])[0]
                with engine.lock:
                    self.send(profile(engine.students, name))
            elif path == "/students":  # only the names, to choose from
                with engine.lock:
                    self.send({"teacherSet": doors.has("teacher"), "students": [
                        {"name": n, "hasPin": doors.has(access.parent(n))} for n in engine.students]})
            elif path == "/report" and engine.pages:
                design = parse_qs(urlsplit(self.path).query).get("style", [""])[0]
                page = engine.pages.get(design, engine.pages["space"])
                self.send(page.encode("utf-8"), "text/html; charset=utf-8")
            elif path == "/video":
                self.stream()
            else:
                self.send({}, code=404)

        def stream(self):
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
            self.end_headers()
            last = 0
            try:
                while video.running:
                    with video.ready:
                        video.ready.wait_for(lambda: video.number != last, timeout=1)
                        jpeg, number = video.jpeg, video.number
                    if number == last:
                        continue
                    last = number
                    self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n")
            except OSError:
                pass  # the browser was closed

        def do_POST(self):
            if not self.local() or self.headers.get("Content-Type") != "application/json":
                return self.send({}, code=403)
            try:
                length = min(int(self.headers.get("Content-Length", 0)), 2000)
                data = json.loads(self.rfile.read(length) or b"{}")
            except ValueError:
                return self.send({}, code=400)
            if self.path == "/start":
                self.send({"ok": engine.start(data.get("name", ""), data.get("level"),
                                            data.get("lang", "en"), data.get("timed"))})
            elif self.path == "/lab":
                self.send({"ok": engine.start_lab(data.get("name", ""), data.get("lang"))})
            elif self.path == "/shapes":
                self.send({"ok": engine.start_shapes(data.get("name", ""))})
            elif self.path == "/gestures/record":
                self.send({"ok": engine.start_recording(data.get("name", ""))})
            elif self.path == "/gestures/use":
                self.send({"ok": engine.use_gestures(data.get("on"))})
            elif self.path == "/gestures/forget":
                self.send({"ok": engine.forget_gestures()})
            elif self.path == "/menu":
                engine.menu()
                self.send({"ok": True})
            elif self.path == "/resume":
                engine.resume()
                self.send({"ok": True})
            elif self.path == "/quit":
                self.send({"ok": True})
                video.running = False
                threading.Thread(target=self.server.shutdown).start()
            else:
                answer = private(engine, doors, self.path, data if isinstance(data, dict) else {})
                self.send({} if answer is None else answer, code=404 if answer is None else 200)

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    return server


def camera_loop(engine, video):
    import mediapipe as mp

    options = mp.tasks.vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path="hand_landmarker.task"),
        running_mode=mp.tasks.vision.RunningMode.VIDEO,
        num_hands=1,
    )
    detector = mp.tasks.vision.HandLandmarker.create_from_options(options)
    camera = cv2.VideoCapture(0)
    start, last_time = time.monotonic(), 0
    while video.running:
        success, frame = camera.read()
        if not success:
            engine.error = "الكاميرا مش شغالة. اقفل أي برنامج تاني بيستخدمها وشغل من جديد"
            time.sleep(0.5)
            continue
        engine.error = ""
        frame = cv2.flip(frame, 1)
        scale = core.SCREEN_WIDTH / frame.shape[1]
        frame = cv2.resize(frame, None, fx=scale, fy=scale)
        height, width = frame.shape[:2]
        image = mp.Image(image_format=mp.ImageFormat.SRGB,
                        data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        last_time = max(last_time + 1, int((time.monotonic() - start) * 1000))
        result = detector.detect_for_video(image, last_time)
        points = None
        if result.hand_landmarks:
            points = [(p.x * width, p.y * height) for p in result.hand_landmarks[0]]
        pen = engine.step(points, width, height, time.time())
        picture = engine.picture(frame, pen)
        video.put(cv2.imencode(".jpg", picture, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes())
    camera.release()
    detector.close()


def main():
    os.chdir(Path(__file__).resolve().parent)
    import keras

    print("Loading AirTutor Pro...")
    model = keras.models.load_model("digits.keras")
    model.predict(np.zeros((1, 28, 28, 1)), verbose=0)
    arabic = None
    if os.path.exists("arabic.keras"):
        arabic = keras.models.load_model("arabic.keras")
        arabic.predict(np.zeros((1, 28, 28, 1)), verbose=0)
    else:
        print("Arabic writing is off. Run train_arabic.py once to turn it on.")
    shape_model = gesture_model = None
    if os.path.exists("shapes.keras"):
        shape_model = keras.models.load_model("shapes.keras")
        shape_model.predict(np.zeros((1, 28, 28, 1)), verbose=0)
    else:
        print("The shape game is off. Run train_shapes.py once to turn it on.")
    if os.path.exists(gesture_ai.MODEL_FILE):
        gesture_model = keras.models.load_model(gesture_ai.MODEL_FILE)
    engine, video = Engine(model, arabic, shape_model, gesture_model), Video()
    # use the fine-tuned models if finetune.py showed that they are better
    for lang, file, attribute in (("en", "digits_air.keras", "model"),
                                ("ar", "arabic_air.keras", "arabic")):
        result = lab_summary()[lang]["result"]
        if result and result["use"] and os.path.exists(file) and engine.base[lang] is not None:
            setattr(engine, attribute, keras.models.load_model(file))
            print("Using the fine-tuned model:", file)
    try:
        server = make_server(engine, video)
    except OSError:
        print("AirTutor Pro is already running. Close the old terminal first.")
        return
    camera = threading.Thread(target=camera_loop, args=(engine, video), daemon=True)
    camera.start()
    address = f"http://127.0.0.1:{PORT}"
    print("Open in the browser:", address)
    webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    video.running = False
    camera.join(timeout=3)
    server.server_close()
    print("Goodbye!")


if __name__ == "__main__":
    main()
