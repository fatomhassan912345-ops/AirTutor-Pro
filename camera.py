import cv2

camera = cv2.VideoCapture(0)  # open the laptop camera

while True:
    success, frame = camera.read()  # take one picture
    if not success:
        print("Camera not found")
        break

    frame = cv2.flip(frame, 1)  # mirror the picture
    cv2.imshow("AirBoard", frame)  # show it in a window

    if cv2.waitKey(1) & 0xFF == ord("q"):  # press q to exit
        break

camera.release()
cv2.destroyAllWindows()