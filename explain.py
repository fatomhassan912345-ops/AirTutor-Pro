"""Why did the AI say that?  (Explainable AI: occlusion sensitivity)

We hide a small square of the picture and ask the model again.
If the model becomes much less sure, that part was important.
We repeat this for every position and color the digit: red = important.
"""
import base64

import cv2
import numpy as np

PATCH = 7  # the side of the hidden square, in pixels
BIG = 280  # the size of the picture shown on the screen


def hidden_copies(image):
    """The picture many times, each time with a different square hidden."""
    half = PATCH // 2
    copies, areas = [], []
    for y in range(28):
        for x in range(28):
            top, left = max(y - half, 0), max(x - half, 0)
            bottom, right = min(y + half + 1, 28), min(x + half + 1, 28)
            copy = image.copy()
            copy[top:bottom, left:right] = 0
            copies.append(copy)
            areas.append((top, bottom, left, right))
    return np.array(copies), areas


def importance(model, image):
    """image: 28x28 from 0 to 1.
    Returns (answer, confidence, heat map 28x28, lowest confidence, its square)."""
    start = np.asarray(model.predict(image.reshape(1, 28, 28, 1), verbose=0))[0]
    answer = int(np.argmax(start))
    copies, areas = hidden_copies(image)
    after = np.asarray(model.predict(copies.reshape(-1, 28, 28, 1), batch_size=256,
                                     verbose=0))[:, answer]
    # the log shows small changes even when the model is very sure
    drop = np.maximum(np.log(start[answer] + 1e-7) - np.log(after + 1e-7), 0)
    heat, count = np.zeros((28, 28)), np.zeros((28, 28))
    for value, (top, bottom, left, right) in zip(drop, areas):
        heat[top:bottom, left:right] += value
        count[top:bottom, left:right] += 1
    heat /= count
    worst = int(np.argmin(after))
    return answer, float(start[answer]), heat, float(after[worst]), areas[worst]


def to_text(picture):
    return base64.b64encode(cv2.imencode(".png", picture)[1].tobytes()).decode()


def explain(model, image):
    """Everything the screen needs for one picture (image: 28x28 from 0 to 255)."""
    answer, confidence, heat, lowest, square = importance(model, image / 255.0)
    big = cv2.resize(image.astype(np.uint8), (BIG, BIG), interpolation=cv2.INTER_NEAREST)
    # color only the writing: blue = not important, red = very important
    strength = heat[image > 40].max() if (image > 40).any() else 0
    level = np.clip(heat / max(strength, 1e-9), 0, 1)
    level = cv2.resize((level * 255).astype(np.uint8), (BIG, BIG), interpolation=cv2.INTER_NEAREST)
    colors = cv2.applyColorMap(level, cv2.COLORMAP_JET)
    ink = (big.astype(np.float32) / 255)[..., None]
    picture = (np.array((46, 24, 14), np.float32) * (1 - ink) + colors * ink).astype(np.uint8)
    # a white frame around the square that changed the answer the most
    top, bottom, left, right = square
    important = round(100 * confidence) - round(100 * lowest) >= 5
    if important:
        cv2.rectangle(picture, (left * 10, top * 10), (right * 10 - 1, bottom * 10 - 1),
                      (255, 255, 255), 3)
    return {"digit": answer, "confidence": round(100 * confidence), "lowest": round(100 * lowest),
            "box": important, "original": to_text(big), "heat": to_text(picture)}
