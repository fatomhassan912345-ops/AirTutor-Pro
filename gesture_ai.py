"""Our own gesture model.

MediaPipe gives 21 points on the hand. We record them for 6 gestures, then train
a small neural network that tells which gesture it is.
Every gesture is recorded twice: round 1 for training, round 2 only for testing.
"""
import json
from pathlib import Path

import numpy as np

DATA_FILE = "gesture_data.npz"
MODEL_FILE = "gesture.keras"
RESULT_FILE = "gesture.json"
FRAMES = 60  # pictures of the hand for one gesture in one round
GESTURES = {  # id: (picture, name, how to record it)
    "DRAW": ("🤏", "رسم", "لمّ الإبهام والسبابة وحرك إيدك كأنك بتكتب"),
    "PAUSE": ("🖐️", "وقف", "إيد مفتوحة، وشوية مرتخية، وشوية صباع واحد"),
    "CHECK": ("✌️", "تصحيح", "ارفع صباعين"),
    "CLEAR": ("✊", "مسح", "اقفل إيدك"),
    "MENU": ("🖖", "القائمة", "ارفع 3 صوابع"),
    "LIKE": ("👍", "عيد السؤال", "ارفع الإبهام لوحده"),
}
NAMES = list(GESTURES)


def features(points):
    """21 points -> 42 numbers that do not depend on where the hand is or how big it is."""
    p = np.asarray(points, np.float32)
    p = p - p[0]                          # the wrist is the center
    size = np.linalg.norm(p[9]) or 1.0    # wrist to middle finger
    return (p / size).ravel()


def augment(data, labels, copies=8, seed=1):
    """Make more examples: turn the hand a little, stretch it, and mirror it."""
    rng = np.random.default_rng(seed)
    rows, answers = [], []
    for points, label in zip(data, labels):
        base = features(points).reshape(21, 2)
        rows.append(base.ravel())
        answers.append(label)
        for _ in range(copies):
            angle = rng.uniform(-0.45, 0.45)  # about 25 degrees
            turn = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
            p = base @ turn.T * rng.uniform(0.9, 1.1, 2) + rng.normal(0, 0.015, base.shape)
            if rng.random() < 0.5:
                p[:, 0] = -p[:, 0]            # the other hand
            rows.append((p - p[0]).ravel())
            answers.append(label)
    return np.array(rows, np.float32), np.array(answers)


# ---------- the data ----------

def load_data(path=DATA_FILE):
    """(points, labels, rounds), empty if nothing was recorded yet."""
    try:
        with np.load(path) as f:
            return f["points"], f["labels"], f["rounds"]
    except (OSError, ValueError, KeyError):
        return np.zeros((0, 21, 2), np.float32), np.zeros(0, int), np.zeros(0, int)


def add_data(points, labels, rounds, path=DATA_FILE):
    old = load_data(path)
    np.savez_compressed(path, points=np.concatenate([old[0], np.asarray(points, np.float32)]),
                        labels=np.concatenate([old[1], np.asarray(labels, int)]),
                        rounds=np.concatenate([old[2], np.asarray(rounds, int)]))


def result():
    try:
        return json.loads(Path(RESULT_FILE).read_text())
    except (OSError, ValueError):
        return None


def save_result(values):
    Path(RESULT_FILE).write_text(json.dumps(values))


def forget():
    for name in (DATA_FILE, MODEL_FILE, RESULT_FILE):
        Path(name).unlink(missing_ok=True)


# ---------- training ----------

def build():
    import keras
    from keras import layers
    model = keras.Sequential([keras.Input((42,)),
                              layers.Dense(64, activation="relu"), layers.Dropout(0.2),
                              layers.Dense(32, activation="relu"),
                              layers.Dense(len(NAMES), activation="softmax")])
    model.compile("adam", "sparse_categorical_crossentropy", metrics=["accuracy"])
    return model


def fit(points, labels):
    x, y = augment(points, labels)
    model = build()
    model.fit(x, y, batch_size=64, epochs=25, shuffle=True, verbose=0)
    return model


def predict_all(model, points):
    x = np.array([features(p) for p in points], np.float32)
    return np.argmax(np.asarray(model(x, training=False)), axis=1)


def rule_guesses(rules, points, labels):
    """What the hand-written rules say for the same pictures."""
    guesses, previous = [], None
    for p, label in zip(points, labels):
        drawing = bool(guesses) and previous == label and guesses[-1] == "DRAW"
        guesses.append(rules([tuple(v) for v in p], drawing))
        previous = label
    return guesses


def train(rules):
    """Train, test honestly, compare with the rules, and save the model."""
    points, labels, rounds = load_data()
    first, second = rounds == 1, rounds == 2
    tester = fit(points[first], labels[first])  # never sees round 2
    guess = predict_all(tester, points[second])
    truth = labels[second]
    matrix = np.zeros((len(NAMES), len(NAMES)), int)
    np.add.at(matrix, (truth, guess), 1)
    # the rules do not know the new gesture, so compare on the other five
    shared = truth != NAMES.index("LIKE")
    by_rules = rule_guesses(rules, points[second][shared], truth[shared])
    rules_right = [g == NAMES[t] for g, t in zip(by_rules, truth[shared])]
    values = {"accuracy": round(100 * float(np.mean(guess == truth)), 1),
              "model_shared": round(100 * float(np.mean(guess[shared] == truth[shared])), 1),
              "rules_shared": round(100 * float(np.mean(rules_right)), 1),
              "matrix": matrix.tolist(), "train_frames": int(first.sum()),
              "test_frames": int(second.sum()),
              "use": bool((result() or {}).get("use", False))}
    final = fit(points, labels)  # the model we use learns from everything
    final.save(MODEL_FILE)
    save_result(values)
    return final, values
