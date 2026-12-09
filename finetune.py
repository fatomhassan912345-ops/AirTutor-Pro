"""Teach the models from our own air handwriting (fine-tuning).

1) Collect data in AirTutor Pro: AI Lab button.
2) Run:  python finetune.py
It measures the accuracy BEFORE and AFTER on pictures that were not used in training:
- 3 people or more: test on one person at a time, train on the others
- fewer people:     the pictures are split into 5 parts (cross validation)
Makes: digits_air.keras / arabic_air.keras  and  finetune_en.json / finetune_ar.json
"""
import json
from pathlib import Path

import cv2
import numpy as np

MINIMUM = 40  # pictures needed to start
BASE = {"en": "digits.keras", "ar": "arabic.keras"}
NEW = {"en": "digits_air.keras", "ar": "arabic_air.keras"}


def load_air_data(lang):
    """File names look like:  digit_person_time.png"""
    images, labels, people = [], [], []
    for path in sorted(Path("dataset", lang).glob("*.png")):
        image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
        if image is None or image.shape != (28, 28):
            continue
        digit, person, _ = path.stem.split("_")
        images.append(image)
        labels.append(int(digit))
        people.append(person)
    x = np.array(images, np.float32).reshape(-1, 28, 28, 1) / 255
    return x, np.array(labels, int), np.array(people)


def make_folds(labels, people):
    """Return (name of the method, list of test masks)."""
    if len(set(people)) >= 3:
        return "person", [people == p for p in sorted(set(people))]
    part = np.zeros(len(labels), int)
    random = np.random.default_rng(1)
    for digit in set(labels):  # every part gets all the digits
        index = random.permutation(np.where(labels == digit)[0])
        part[index] = (np.arange(len(index)) + digit) % 5
    return "parts", [part == i for i in range(5) if np.any(part == i)]


def original_data(lang):
    if lang == "ar":
        import train_arabic
        return train_arabic.load_data()
    import keras
    (x, y), (tx, ty) = keras.datasets.mnist.load_data()
    shape = lambda a: a.reshape(-1, 28, 28, 1).astype("float32") / 255
    return shape(x), y, shape(tx), ty


def tune(lang, x, y, old_x, old_y):
    """A copy of the old model that learns a little from the new pictures."""
    import keras

    keras.utils.set_random_seed(1)
    model = keras.models.load_model(BASE[lang])
    model.compile(optimizer=keras.optimizers.Adam(1e-4),
                loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    random = np.random.default_rng(1)
    # keep some old pictures, so the model does not forget what it knows
    old = random.choice(len(old_x), min(4000, len(old_x)), replace=False)
    new = random.choice(len(x), 2000)  # repeat the new pictures
    mix_x = np.concatenate([old_x[old], x[new]])
    mix_y = np.concatenate([old_y[old], y[new]])
    model.fit(mix_x, mix_y, epochs=3, batch_size=64, shuffle=True, verbose=0)
    return model


def guess(model, x):
    return np.argmax(model.predict(x, batch_size=256, verbose=0), axis=1)


def run(lang):
    import keras

    x, y, people = load_air_data(lang)
    name = "English" if lang == "en" else "Arabic"
    if len(y) < MINIMUM:
        print(f"{name}: {len(y)} pictures. Collect at least {MINIMUM} to fine-tune.")
        return
    if not Path(BASE[lang]).exists():
        print(f"{name}: {BASE[lang]} is missing.")
        return

    print(f"\n===== {name}: {len(y)} air pictures from {len(set(people))} people =====")
    old_x, old_y, test_x, test_y = original_data(lang)
    base = keras.models.load_model(BASE[lang])
    before = guess(base, x) == y

    method, folds = make_folds(y, people)
    after = np.zeros(len(y), bool)
    for number, test in enumerate(folds, 1):
        print(f"Test round {number} of {len(folds)}...")
        model = tune(lang, x[~test], y[~test], old_x, old_y)
        after[test] = guess(model, x[test]) == y[test]

    print("Training the final model on all the pictures...")
    final = tune(lang, x, y, old_x, old_y)
    final.save(NEW[lang])

    percent = lambda values: round(100 * float(np.mean(values)), 2)
    result = {"samples": len(y), "people": len(set(people)), "method": method,
            "before": percent(before), "after": percent(after),
            "original_before": percent(guess(base, test_x) == test_y),
            "original_after": percent(guess(final, test_x) == test_y)}
    # use the new model only if it is better in the air and did not forget much
    result["use"] = bool(result["after"] > result["before"]
                        and result["original_after"] >= result["original_before"] - 1)
    Path(f"finetune_{lang}.json").write_text(json.dumps(result))

    print(f"Air accuracy      before {result['before']}%   after {result['after']}%")
    print(f"Original test     before {result['original_before']}%   after {result['original_after']}%")
    print("The new model will be used." if result["use"]
        else "No clear improvement, so the old model stays.")


if __name__ == "__main__":
    for language in ("en", "ar"):
        run(language)
    print("DONE")
