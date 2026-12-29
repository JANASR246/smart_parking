"""Alert when a non-EV car parks in an EV charging slot.

pip install opencv-python numpy pyttsx3
python ev_slot_alert.py video.mp4

Drag a box on each EV slot (number plate must be visible), Enter after each,
Esc when done. Press q to quit.
"""
import sys
import time

import cv2
import numpy as np

try:
    import pyttsx3
    voice = pyttsx3.init()
except Exception:
    voice = None

OCCUPIED = 0.11 # edge fraction above this = car present (tune)
WAIT = 45        # frames before raising the alert
REPEAT = 15      # seconds between voice warnings


def has_green_plate(roi):
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, (40, 80, 50), (90, 255, 255))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 15), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for c in contours:
        x, y, w, h = cv2.boundingRect(c)
        if w * h > 300 and 2 < w / h < 6 and cv2.contourArea(c) > 0.6 * w * h:
            return True
    return False


cap = cv2.VideoCapture(sys.argv[1])
ok, first = cap.read()
if not ok:
    raise SystemExit("Cannot open video")
slots = cv2.selectROIs("Mark EV slots", cv2.resize(first, (960, 540)), False)
cv2.destroyAllWindows()
if len(slots) == 0:
    raise SystemExit("No slots marked")

busy_frames = [0] * len(slots)
ev_seen = [False] * len(slots)
last_warned = [0.0] * len(slots)

while True:
    ok, frame = cap.read()
    if not ok:
        break
    frame = cv2.resize(frame, (960, 540))
    clean = frame.copy()
    gray = cv2.GaussianBlur(cv2.cvtColor(clean, cv2.COLOR_BGR2GRAY), (3, 3), 1)
    edges = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                  cv2.THRESH_BINARY_INV, 25, 16)

    for i, (x, y, w, h) in enumerate(slots):
        x, y, w, h = int(x), int(y), int(w), int(h)
        present = cv2.countNonZero(edges[y:y + h, x:x + w]) / (w * h) > OCCUPIED

        if present:
            busy_frames[i] += 1
            ev_seen[i] = ev_seen[i] or has_green_plate(clean[y:y + h, x:x + w])
        else:
            busy_frames[i], ev_seen[i], last_warned[i] = 0, False, 0.0

        label, color = f"EV{i + 1} free", (0, 255, 0)
        if present and ev_seen[i]:
            label, color = f"EV{i + 1} EV parked", (255, 200, 0)
        elif busy_frames[i] >= WAIT:
            label, color = f"EV{i + 1} ALERT: move car", (0, 0, 255)
            if time.time() - last_warned[i] > REPEAT:
                text = (f"Attention driver. Slot E V {i + 1} is only for electric "
                        "vehicles. Please move your car.")
                print(time.strftime("%H:%M:%S"), text)
                if voice:
                    voice.say(text)
                    voice.runAndWait()
                last_warned[i] = time.time()
        elif present:
            label, color = f"EV{i + 1} checking", (0, 255, 255)

        cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
        cv2.putText(frame, label, (x, max(20, y - 6)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

    cv2.imshow("EV slot alert", frame)
    if cv2.waitKey(25) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()
