"""Guide a driver to the nearest vacant slot (fixed camera).

pip install opencv-python numpy pyttsx3
python parking_assist.py video.mp4

Step 1: drag a box on each slot (Enter after each, Esc when done).
Step 2: click points along the driving lane, starting at the ENTRY, then press Enter.
Press q to quit.
"""
import json
import math
import os
import sqlite3
import sys
import time
from datetime import datetime

import cv2
import numpy as np

try:
    import pyttsx3
    voice = pyttsx3.init()
except Exception:
    voice = None

LIMIT = 0.11  # edge-pixel fraction above this = occupied (tune for your video)
HOLD = 15     # frames a slot must stay changed before we believe it


def say(text):
    print(text)
    if voice:
        voice.say(text)
        voice.runAndWait()


cap = cv2.VideoCapture(sys.argv[1] if len(sys.argv) > 1 else "video.mp4")
ok, first = cap.read()
if not ok:
    raise SystemExit("Cannot open video")
first = cv2.resize(first, (960, 540))

slots = cv2.selectROIs("Mark slots", first, False)
cv2.destroyAllWindows()
if len(slots) == 0:
    raise SystemExit("No slots marked")

lane = []


def click(event, x, y, flags, param):
    if event == cv2.EVENT_LBUTTONDOWN:
        lane.append((x, y))


cv2.namedWindow("Mark lane")
cv2.setMouseCallback("Mark lane", click)
while True:
    view = first.copy()
    for pt in lane:
        cv2.circle(view, pt, 5, (0, 255, 255), -1)
    cv2.imshow("Mark lane", view)
    if cv2.waitKey(20) == 13 and lane:
        break
cv2.destroyAllWindows()


# Box 1-4 = EV1-EV4, box 5-16 = P1-P12 (mark the slots in this order)
NAMES = ["EV1", "EV2", "EV3", "EV4"] + [f"P{i}" for i in range(1, 13)]


def share(occupied):
    """Send the camera result to the website."""
    data = {NAMES[i]: bool(busy) for i, busy in enumerate(occupied[:len(NAMES)])}
    try:
        with open("camera.tmp", "w") as f:
            json.dump(data, f)
        os.replace("camera.tmp", "camera.json")
    except OSError:
        pass  # website is reading the file; try again next time


def label(i):
    return NAMES[i] if i < len(NAMES) else str(i + 1)


def booked_now():
    if not os.path.exists("parking.db"):
        return set()
    now = datetime.now().isoformat()
    db = sqlite3.connect("parking.db")
    try:
        rows = db.execute("SELECT slot FROM booking WHERE start <= ? AND end > ?",
                          (now, now)).fetchall()
    finally:
        db.close()
    return {r[0] for r in rows}


def route(slot):
    """Follow the lane from the entry, then turn into the slot."""
    x, y, w, h = [int(v) for v in slot]
    centre = (x + w // 2, y + h // 2)
    dense = [lane[0]]
    for a, b in zip(lane, lane[1:]):
        for t in np.linspace(0, 1, 30)[1:]:
            dense.append((int(a[0] + (b[0] - a[0]) * t),
                          int(a[1] + (b[1] - a[1]) * t)))
    turn = min(range(len(dense)), key=lambda i: math.dist(dense[i], centre))
    return dense[:turn + 1] + [centre]


def length(path):
    return sum(math.dist(a, b) for a, b in zip(path, path[1:]))


routes = [route(s) for s in slots]
occupied = [False] * len(slots)
count = [0] * len(slots)
target = None
frame_no = 0
cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

while True:
    ok, frame = cap.read()
    if not ok:
        break
    frame = cv2.resize(frame, (960, 540))
    gray = cv2.GaussianBlur(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (3, 3), 1)
    edges = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                  cv2.THRESH_BINARY_INV, 25, 16)

    for i, (x, y, w, h) in enumerate(slots):
        now = cv2.countNonZero(edges[y:y + h, x:x + w]) / (w * h) > LIMIT
        count[i] = count[i] + 1 if now != occupied[i] else 0
        if count[i] >= HOLD:
            occupied[i], count[i] = now, 0

        color = (0, 0, 255) if occupied[i] else (0, 255, 0)
        cv2.rectangle(frame, (int(x), int(y)), (int(x + w), int(y + h)), color, 2)
        cv2.putText(frame, label(i), (int(x) + 4, int(y) + 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

    frame_no += 1
    if frame_no > HOLD and frame_no % 10 == 0:
        share(occupied)
    message = "Checking slots..."
    if frame_no > HOLD:
        booked = booked_now()
        # walk-in cars are not sent to EV slots (boxes 1-4) or booked slots
        free = [i for i in range(4, len(slots))
                if not occupied[i] and (i >= len(NAMES) or NAMES[i] not in booked)]
        best = min(free, key=lambda i: length(routes[i])) if free else -1
        if target is None or (best != target and (target == -1 or target not in free)):
            target = best
            say(f"Please park in slot {label(target)}" if target >= 0 else "Parking is full")

        if target >= 0:
            cv2.polylines(frame, [np.array(routes[target])], False, (0, 255, 255), 4)
            cv2.arrowedLine(frame, routes[target][-2], routes[target][-1],
                            (0, 255, 255), 4, tipLength=0.4)
            message = f"Go to slot {label(target)}  |  Free: {len(free)}"
        else:
            message = "Parking full"

    cv2.rectangle(frame, (0, 0), (380, 40), (0, 0, 0), -1)
    cv2.putText(frame, message, (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                (255, 255, 255), 2)
    cv2.imshow("Parking assist", frame)
    if cv2.waitKey(25) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()