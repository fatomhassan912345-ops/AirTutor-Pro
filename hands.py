import cv2
import mediapipe as mp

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

while True:
    success, frame = camera.read()
    if not success:
        print("Camera not found")
        break

    frame = cv2.flip(frame, 1)

    # 3) find the hand in the picture
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    timestamp += 33  # time of each frame in milliseconds
    result = detector.detect_for_video(image, timestamp)

    # 4) draw the 21 points of the hand
    height, width = frame.shape[:2]
    for hand in result.hand_landmarks:
        for i, point in enumerate(hand):
            x = int(point.x * width)
            y = int(point.y * height)
            if i == 8:  # tip of the index finger
                cv2.circle(frame, (x, y), 12, (0, 0, 255), -1)
            else:
                cv2.circle(frame, (x, y), 5, (0, 255, 0), -1)

    cv2.imshow("AirBoard", frame)

    if cv2.waitKey(1) & 0xFF == 27:  # press Esc to exit
        break

camera.release()
cv2.destroyAllWindows()
detector.close()