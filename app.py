import cv2
import keras
import mediapipe as mp
import numpy as np

# 1) load our trained model
model = keras.models.load_model("digits.keras")
model.predict(np.zeros((1, 28, 28, 1)), verbose=0)  # warm up


def prepare(canvas):
    """Turn the drawing into a 28x28 picture like MNIST."""
    gray = canvas.max(axis=2)
    points = cv2.findNonZero(gray)
    if points is None:
        return None
    x, y, w, h = cv2.boundingRect(points)
    if max(w, h) < 50:  # too small to be a digit
        return None

    # cut the digit and make the line thicker
    k = max(3, max(w, h) // 20)
    digit = gray[y:y + h, x:x + w]
    digit = cv2.copyMakeBorder(digit, k, k, k, k, cv2.BORDER_CONSTANT, value=0)
    digit = cv2.dilate(digit, np.ones((k, k), np.uint8))

    # resize to 20 pixels and put it inside a 28x28 box
    h, w = digit.shape
    scale = 20 / max(h, w)
    size = (max(1, round(w * scale)), max(1, round(h * scale)))
    small = cv2.resize(digit, size, interpolation=cv2.INTER_AREA)
    box = np.zeros((28, 28), np.uint8)
    h, w = small.shape
    top, left = (28 - h) // 2, (28 - w) // 2
    box[top:top + h, left:left + w] = small

    # center it
    m = cv2.moments(box)
    shift = np.float32([[1, 0, 14 - m["m10"] / m["m00"]],
                        [0, 1, 14 - m["m01"] / m["m00"]]])
    return cv2.warpAffine(box, shift, (28, 28))


# 2) load the hand model
options = mp.tasks.vision.HandLandmarkerOptions(
    base_options=mp.tasks.BaseOptions(model_asset_path="hand_landmarker.task"),
    running_mode=mp.tasks.vision.RunningMode.VIDEO,
    num_hands=1,
)
detector = mp.tasks.vision.HandLandmarker.create_from_options(options)

# 3) open the camera
camera = cv2.VideoCapture(0)
timestamp = 0
canvas = None
previous = None
hold = 0        # how long the "read" gesture is held
answer = ""
seen = None     # the picture the model sees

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

    mode = "NO HAND"
    if result.hand_landmarks:
        hand = result.hand_landmarks[0]
        tip = (int(hand[8].x * width), int(hand[8].y * height))
        up = [hand[i].y < hand[i - 2].y for i in (8, 12, 16, 20)]

        if all(up):                                # open hand = clear
            mode = "CLEAR"
            canvas[:] = 0
            previous, answer, seen = None, "", None
        elif up[0] and up[1] and up[2]:            # 3 fingers = read
            mode = "READ"
            previous = None
        elif up[0] and not up[1]:                  # index = draw
            mode = "DRAW"
            if previous is not None:
                cv2.line(canvas, previous, tip, (0, 255, 255), 18)
            previous = tip
        else:
            mode = "PAUSE"
            previous = None

        cv2.circle(frame, tip, 10, (0, 0, 255), -1)
    else:
        previous = None

    # 4) read the digit after holding the gesture for a moment
    hold = hold + 1 if mode == "READ" else 0
    if hold == 10:
        digit = prepare(canvas)
        if digit is not None:
            probs = model.predict(digit.reshape(1, 28, 28, 1) / 255.0, verbose=0)[0]
            number = int(np.argmax(probs))
            answer = f"Digit: {number}  ({probs[number] * 100:.1f}%)"
            seen = digit

    # 5) show everything
    mask = canvas.any(axis=2)
    frame[mask] = canvas[mask]
    cv2.putText(frame, mode, (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 0), 3)
    cv2.putText(frame, answer, (20, height - 30), cv2.FONT_HERSHEY_SIMPLEX, 1.3, (255, 0, 255), 3)
    if seen is not None:
        preview = cv2.resize(seen, (140, 140), interpolation=cv2.INTER_NEAREST)
        frame[10:150, -150:-10] = cv2.cvtColor(preview, cv2.COLOR_GRAY2BGR)

    cv2.imshow("AirBoard", frame)
    if cv2.waitKey(1) & 0xFF == 27:  # Esc to exit
        break

camera.release()
cv2.destroyAllWindows()
detector.close()