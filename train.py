import keras
from keras import layers

# 1) load handwritten digits (downloads automatically)
(x_train, y_train), (x_test, y_test) = keras.datasets.mnist.load_data()
x_train = x_train.reshape(-1, 28, 28, 1).astype("float32") / 255
x_test = x_test.reshape(-1, 28, 28, 1).astype("float32") / 255

# 2) build the neural network (CNN)
model = keras.Sequential([
    keras.Input(shape=(28, 28, 1)),
    # small random changes, so it learns different handwriting
    layers.RandomRotation(0.05, fill_mode="constant"),
    layers.RandomTranslation(0.08, 0.08, fill_mode="constant"),
    layers.RandomZoom(0.1, fill_mode="constant"),
    # find shapes in the picture
    layers.Conv2D(32, 3, activation="relu"),
    layers.MaxPooling2D(),
    layers.Conv2D(64, 3, activation="relu"),
    layers.MaxPooling2D(),
    # decide which digit it is
    layers.Flatten(),
    layers.Dropout(0.3),
    layers.Dense(128, activation="relu"),
    layers.Dense(10, activation="softmax"),
])
model.compile(optimizer="adam",
            loss="sparse_categorical_crossentropy",
            metrics=["accuracy"])

# 3) train
model.fit(x_train, y_train, epochs=8, batch_size=128, validation_split=0.1)

# 4) test and save
loss, accuracy = model.evaluate(x_test, y_test)
print(f"Test accuracy: {accuracy * 100:.2f}%")
model.save("digits.keras")
print("MODEL SAVED")