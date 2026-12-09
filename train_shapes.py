"""Train the shape model on real drawings from Google "Quick, Draw!".

Run once:  python train_shapes.py        (needs the internet, downloads about 40 MB)
It makes shapes.keras and shapes.json
Data: Quick, Draw! by Google, license CC BY 4.0
"""
import json
import os
import urllib.request
from pathlib import Path

import cv2
import numpy as np

URL = "https://storage.googleapis.com/quickdraw_dataset/full/numpy_bitmap/{}.npy"
CLASSES = ["circle", "square", "triangle", "star", "other"]
SOURCES = {"circle": ["circle"], "square": ["square"], "triangle": ["triangle"],
           "star": ["star"], "other": ["line", "squiggle", "zigzag"]}  # not a shape
PER_CLASS = 10000
TEST_PER_CLASS = 1000


# ---------- the picture the model sees ----------

def frame_picture(picture):
    """Cut around the drawing and center it. Used for training AND for the camera."""
    ys, xs = np.nonzero(picture > 30)
    result = np.zeros((28, 28), np.uint8)
    if len(xs) == 0:
        return result
    cut = picture[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = cut.shape
    scale = 24 / max(h, w)
    size = (max(1, round(w * scale)), max(1, round(h * scale)))
    small = cv2.resize(cut, size, interpolation=cv2.INTER_AREA)
    h, w = small.shape
    result[(28 - h) // 2:(28 - h) // 2 + h, (28 - w) // 2:(28 - w) // 2 + w] = small
    return (result.astype(np.float32) * 255 / max(int(result.max()), 1)).astype(np.uint8)


def prepare(strokes):
    """strokes: lists of (x, y) points drawn in the air -> 28x28 picture."""
    everything = np.array([p for line in strokes for p in line], np.float32)
    low = everything.min(axis=0)
    side = max(float((everything.max(axis=0) - low).max()), 1.0)
    paper = np.zeros((256, 256), np.uint8)
    for line in strokes:
        p = ((np.array(line, np.float32) - low) * (220 / side) + 18).astype(np.int32)
        if len(p) == 1:
            p = np.repeat(p, 2, axis=0)
        cv2.polylines(paper, [p], False, 255, 18, cv2.LINE_AA)
    return frame_picture(paper)


# ---------- the data ----------

def download(name, count):
    """The first `count` drawings of one word (kept in the quickdraw folder)."""
    path = Path("quickdraw", f"{name}_{count}.npy")
    if path.exists():
        return np.load(path)
    print(f"Downloading {count} drawings of: {name}")
    wanted = 1024 + count * 784  # the header, then 784 bytes for every drawing
    request = urllib.request.Request(URL.format(name), headers={"Range": f"bytes=0-{wanted}"})
    with urllib.request.urlopen(request, timeout=60) as answer:
        data = b""
        while len(data) < wanted:
            part = answer.read(wanted - len(data))
            if not part:
                break
            data += part
    start = 10 + int.from_bytes(data[8:10], "little")  # the length of the header
    pictures = np.frombuffer(data[start:start + count * 784], np.uint8).reshape(-1, 28, 28)
    if len(pictures) < count:
        raise OSError("The download stopped early")
    path.parent.mkdir(exist_ok=True)
    np.save(path, pictures)
    return pictures


def load_dataset(per_class=PER_CLASS, test_per_class=TEST_PER_CLASS):
    rng = np.random.default_rng(1)
    train_x, train_y, test_x, test_y = [], [], [], []
    for label, name in enumerate(CLASSES):
        words = SOURCES[name]
        pictures = np.concatenate([download(w, per_class // len(words)) for w in words])
        pictures = np.array([frame_picture(p) for p in pictures[rng.permutation(len(pictures))]])
        test_x.append(pictures[:test_per_class])
        test_y += [label] * len(pictures[:test_per_class])
        rest = pictures[test_per_class:]
        # some thicker lines, because air writing is not always the same
        thick = rng.random(len(rest)) < 0.3
        for i in np.nonzero(thick)[0]:
            rest[i] = cv2.dilate(rest[i], np.ones((2, 2), np.uint8))
        train_x.append(rest)
        train_y += [label] * len(rest)

    def ready(parts):
        return np.concatenate(parts).reshape(-1, 28, 28, 1).astype("float32") / 255

    return ready(train_x), np.array(train_y), ready(test_x), np.array(test_y)


# ---------- training ----------

def main(per_class=PER_CLASS, test_per_class=TEST_PER_CLASS, epochs=6):
    os.chdir(Path(__file__).resolve().parent)
    import keras
    from keras import layers

    try:
        x, y, test_x, test_y = load_dataset(per_class, test_per_class)
    except OSError as problem:
        print("Could not download the drawings. Check the internet and run again.")
        print(problem)
        return
    order = np.random.default_rng(2).permutation(len(x))
    x, y = x[order], y[order]
    model = keras.Sequential([
        keras.Input((28, 28, 1)),
        layers.RandomRotation(0.05, fill_mode="constant"),  # only while training
        layers.RandomZoom(0.1, fill_mode="constant"),
        layers.RandomTranslation(0.05, 0.05, fill_mode="constant"),
        layers.Conv2D(32, 3, activation="relu"), layers.MaxPooling2D(),
        layers.Conv2D(64, 3, activation="relu"), layers.MaxPooling2D(),
        layers.Flatten(), layers.Dropout(0.3),
        layers.Dense(128, activation="relu"),
        layers.Dense(len(CLASSES), activation="softmax")])
    model.compile("adam", "sparse_categorical_crossentropy", metrics=["accuracy"])
    print(f"Training on {len(x)} drawings...")
    model.fit(x, y, batch_size=128, epochs=epochs, validation_split=0.1, verbose=2)

    guess = np.argmax(model.predict(test_x, batch_size=256, verbose=0), axis=1)
    matrix = np.zeros((len(CLASSES), len(CLASSES)), int)
    np.add.at(matrix, (test_y, guess), 1)
    accuracy = round(100 * float(np.mean(guess == test_y)), 2)
    model.save("shapes.keras")
    Path("shapes.json").write_text(json.dumps(
        {"accuracy": accuracy, "count": len(test_y), "train": len(x), "matrix": matrix.tolist()}))
    print(f"Test accuracy: {accuracy}%")
    print("DONE. The shape game is ready: run airtutor_pro.py")


if __name__ == "__main__":
    main()
