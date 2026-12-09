"""Train the Arabic digits model, and compare a simple network with a CNN.

Data: MADBase (Arabic handwritten digits), 60,000 training + 10,000 test pictures
    https://github.com/mloey/Arabic-Handwritten-Digits-Dataset
Run:  python train_arabic.py
Makes: arabic.keras  and  comparison.json
"""
import json
import urllib.request
import zipfile
from pathlib import Path

import numpy as np

URL = ("https://github.com/mloey/Arabic-Handwritten-Digits-Dataset/raw/master/"
    "Arabic%20Handwritten%20Digits%20Dataset%20CSV.zip")
ZIP = Path("arabic_digits.zip")
EPOCHS = 8


def load_data():
    if not ZIP.exists():
        print("Downloading the Arabic digits (14 MB)...")
        part = ZIP.with_suffix(".part")
        urllib.request.urlretrieve(URL, part)
        part.replace(ZIP)

    def read(archive, name):
        print("Reading", name)
        with archive.open(name) as f:
            return np.loadtxt(f, delimiter=",", dtype=np.uint8)

    def pictures(table):
        # the pictures are saved rotated, so we swap rows and columns
        images = table.reshape(-1, 28, 28).transpose(0, 2, 1)
        return images[..., None].astype("float32") / 255

    with zipfile.ZipFile(ZIP) as archive:
        x_train = pictures(read(archive, "csvTrainImages 60k x 784.csv"))
        y_train = read(archive, "csvTrainLabel 60k x 1.csv")
        x_test = pictures(read(archive, "csvTestImages.csv"))
        y_test = read(archive, "csvTestLabel 10k x 1.csv")
    # shuffle, so the validation pictures are mixed
    order = np.random.default_rng(1).permutation(len(x_train))
    return x_train[order], y_train[order], x_test, y_test


def build(kind):
    import keras
    from keras import layers

    # both networks get the same random changes, to make the comparison fair
    start = [keras.Input(shape=(28, 28, 1)),
            layers.RandomRotation(0.05, fill_mode="constant"),
            layers.RandomTranslation(0.08, 0.08, fill_mode="constant"),
            layers.RandomZoom(0.1, fill_mode="constant")]
    if kind == "simple":
        middle = [layers.Flatten(), layers.Dense(128, activation="relu")]
    else:
        middle = [layers.Conv2D(32, 3, activation="relu"), layers.MaxPooling2D(),
                layers.Conv2D(64, 3, activation="relu"), layers.MaxPooling2D(),
                layers.Flatten(), layers.Dropout(0.3),
                layers.Dense(128, activation="relu")]
    model = keras.Sequential(start + middle + [layers.Dense(10, activation="softmax")])
    model.compile(optimizer="adam", loss="sparse_categorical_crossentropy",
                metrics=["accuracy"])
    return model


def main():
    import keras

    keras.utils.set_random_seed(1)
    x_train, y_train, x_test, y_test = load_data()
    report = {"train": len(x_train), "test": len(x_test), "epochs": EPOCHS, "models": []}

    for kind, name in (("simple", "Simple network"), ("cnn", "CNN")):
        print(f"\n===== Training: {name} =====")
        model = build(kind)
        history = model.fit(x_train, y_train, epochs=EPOCHS, batch_size=128,
                            validation_split=0.1)
        guess = np.argmax(model.predict(x_test, batch_size=256, verbose=0), axis=1)
        accuracy = float(np.mean(guess == y_test))
        report["models"].append({
            "name": name,
            "accuracy": round(100 * accuracy, 2),
            "parameters": int(model.count_params()),
            "history": [round(100 * float(v), 2) for v in history.history["val_accuracy"]],
        })
        if kind == "cnn":
            matrix = np.zeros((10, 10), int)
            np.add.at(matrix, (y_test, guess), 1)
            report["matrix"] = matrix.tolist()
            report["wrong"] = int(np.sum(guess != y_test))
            model.save("arabic.keras")

    Path("comparison.json").write_text(json.dumps(report))
    print("\n===== Result =====")
    for m in report["models"]:
        print(f"{m['name']:15} accuracy {m['accuracy']}%   parameters {m['parameters']:,}")
    print("MODEL SAVED")


if __name__ == "__main__":
    main()
