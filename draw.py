import cv2
import mediapipe as mp
import numpy as np

# 1) load the hand model
options = mp.tasks.vision.HandLandmarkerOptions(
    base_options=mp.tasks.BaseOptions(model_asset_path="hand_landmarker.task"),
    running_mode=mp.tasks.vision.RunningMode.VIDEO,
    num_hands=1,
)
detector = mp.tasks.vision.HandLandmarker.create_from_options(options)

# 2) open the camera
camera = cv2.VideoCapture(0)
timestamp = 0
canvas = None      # the drawing layer
previous = None    # last position of the finger

while True:
    success, frame = camera.read()
    if not success:
        print("Camera not found")
        break

    frame = cv2.flip(frame, 1)
    if canvas is None:
        canvas = np.zeros_like(frame)

    # 3) find the hand
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    timestamp += 33
    result = detector.detect_for_video(image, timestamp)

    mode = "NO HAND"
    if result.hand_landmarks:
        hand = result.hand_landmarks[0]
        height, width = frame.shape[:2]
        tip = (int(hand[8].x * width), int(hand[8].y * height))

        # which fingers are up? (index, middle, ring, pinky)
        up = [hand[i].y < hand[i - 2].y for i in (8, 12, 16, 20)]

        if all(up):                    # open hand = clear
            mode = "CLEAR"
            canvas[:] = 0
            previous = None
        elif up[0] and not up[1]:      # index only = draw
            mode = "DRAW"
            if previous is not None:
                cv2.line(canvas, previous, tip, (0, 255, 255), 15)
            previous = tip
        else:                          # anything else = pause
            mode = "PAUSE"
            previous = None

        cv2.circle(frame, tip, 10, (0, 0, 255), -1)
    else:
        previous = None

    # 4) put the drawing on top of the camera picture
    mask = canvas.any(axis=2)
    frame[mask] = canvas[mask]

    cv2.putText(frame, mode, (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 0), 3)
    cv2.imshow("AirBoard", frame)

    if cv2.waitKey(1) & 0xFF == 27:  # Esc to exit
        break

camera.release()
cv2.destroyAllWindows()
detector.close()