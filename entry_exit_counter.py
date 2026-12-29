"""Count cars at the entry and exit of a parking area (fixed camera).

pip install opencv-python
python entry_exit_counter.py video.mp4 --slots 20 --inside 0

Drag a box over the ENTRY point, press Enter. Repeat for EXIT. Press q to quit.
"""
import argparse
import csv
from datetime import datetime

import cv2

ON_RATIO = 0.25    # zone becomes busy above this fraction of moving pixels
OFF_RATIO = 0.08   # zone becomes clear below this fraction
ON_FRAMES = 5      # frames needed to confirm a car
OFF_FRAMES = 15    # frames needed to confirm it has left

p = argparse.ArgumentParser()
p.add_argument("video")
p.add_argument("--slots", type=int, default=20)
p.add_argument("--inside", type=int, default=0, help="cars already parked")
args = p.parse_args()

cap = cv2.VideoCapture(args.video)
ok, first = cap.read()
if not ok:
    raise SystemExit("Cannot open video")
first = cv2.resize(first, (960, 540))

zones = {}
for name in ("ENTRY", "EXIT"):
    title = f"Drag {name} zone, then press Enter"
    x, y, w, h = cv2.selectROI(title, first, False)
    cv2.destroyWindow(title)
    if w == 0 or h == 0:
        raise SystemExit(f"{name} zone not selected")
    zones[name] = {"box": (x, y, w, h), "busy": False, "frames": 0, "count": 0}

bg = cv2.createBackgroundSubtractorMOG2(history=500, varThreshold=40)
kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
inside = args.inside
cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

with open("parking_log.csv", "w", newline="") as f:
    log = csv.writer(f)
    log.writerow(["clock_time", "video_seconds", "event", "inside"])

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frame = cv2.resize(frame, (960, 540))
        mask = bg.apply(frame)
        _, mask = cv2.threshold(mask, 200, 255, cv2.THRESH_BINARY)  # drop shadows
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

        for name, z in zones.items():
            x, y, w, h = z["box"]
            ratio = cv2.countNonZero(mask[y:y + h, x:x + w]) / (w * h)

            changing = ratio < OFF_RATIO if z["busy"] else ratio > ON_RATIO
            z["frames"] = z["frames"] + 1 if changing else 0

            if z["frames"] >= (OFF_FRAMES if z["busy"] else ON_FRAMES):
                z["busy"] = not z["busy"]
                z["frames"] = 0
                if z["busy"]:
                    z["count"] += 1
                    inside += 1 if name == "ENTRY" else -1
                    inside = max(0, inside)
                    log.writerow([
                        datetime.now().strftime("%H:%M:%S"),
                        round(cap.get(cv2.CAP_PROP_POS_MSEC) / 1000, 1),
                        name,
                        inside,
                    ])

            color = (0, 0, 255) if z["busy"] else (0, 255, 0)
            cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
            cv2.putText(frame, f"{name}: {z['count']}", (x, max(20, y - 8)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

        free = max(0, args.slots - inside)
        cv2.rectangle(frame, (0, 0), (330, 40), (0, 0, 0), -1)
        cv2.putText(frame, f"Inside: {inside}  Free: {free}/{args.slots}", (10, 28),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

        cv2.imshow("Parking entry/exit", frame)
        if cv2.waitKey(25) & 0xFF == ord("q"):
            break

cap.release()
cv2.destroyAllWindows()
