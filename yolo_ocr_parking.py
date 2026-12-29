"""YOLO finds vehicles in parking slots, OCR reads their number plates.

pip install ultralytics pytesseract opencv-python
Also install the Tesseract program itself (see TESSERACT_PATH below).
python yolo_ocr_parking.py video.mp4

Drag a box on each slot (Enter after each, Esc when done). Press q to quit.
The first run downloads the models, so it needs internet.
"""
import csv
import re
import sys
from datetime import datetime

import cv2
import pytesseract
from ultralytics import YOLO

PLATE = re.compile(r"[A-Z]{2}\d{1,2}[A-Z]{0,3}\d{4}")  # e.g. TN48AB1234
VEHICLES = [2, 3, 5, 7]  # car, motorcycle, bus, truck
EVERY = 10               # run detection every N frames (faster)

# Windows: path of the installed Tesseract program
TESSERACT_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
if sys.platform == "win32":
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH

model = YOLO("yolov8n.pt")


def read_plate(crop):
    if crop.size == 0:
        return None
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    gray = cv2.bilateralFilter(gray, 9, 75, 75)
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    # try normal and inverted (green EV plates have light letters)
    for image in (binary, cv2.bitwise_not(binary)):
        text = pytesseract.image_to_string(image, config="--oem 3 --psm 11")
        found = PLATE.search(re.sub(r"[^A-Z0-9]", "", text.upper()))
        if found:
            return found.group()
    return None


cap = cv2.VideoCapture(sys.argv[1])
ok, first = cap.read()
if not ok:
    raise SystemExit("Cannot open video")
height, width = first.shape[:2]
view = cv2.resize(first, (960, 540))
boxes = cv2.selectROIs("Mark slots", view, False)
cv2.destroyAllWindows()
if len(boxes) == 0:
    raise SystemExit("No slots marked")

# scale slots back to full resolution, which OCR needs
sx, sy = width / 960, height / 540
slots = [(int(x * sx), int(y * sy), int((x + w) * sx), int((y + h) * sy))
         for x, y, w, h in boxes]
plates = [None] * len(slots)
busy = [False] * len(slots)
cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
n = 0

with open("plate_log.csv", "w", newline="") as f:
    log = csv.writer(f)
    log.writerow(["time", "slot", "plate"])

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if n % EVERY == 0:
            result = model(frame, classes=VEHICLES, conf=0.35, verbose=False)[0]
            cars = [list(map(int, b)) for b in result.boxes.xyxy.tolist()]
            for i, (x1, y1, x2, y2) in enumerate(slots):
                inside = [c for c in cars
                          if x1 <= (c[0] + c[2]) / 2 <= x2
                          and y1 <= (c[1] + c[3]) / 2 <= y2]
                busy[i] = bool(inside)
                if not inside:
                    plates[i] = None
                elif plates[i] is None:
                    cx1, cy1, cx2, cy2 = inside[0]
                    lower = frame[(cy1 + cy2) // 2:cy2, cx1:cx2]
                    plates[i] = read_plate(lower)
                    if plates[i]:
                        log.writerow([datetime.now().strftime("%H:%M:%S"),
                                      i + 1, plates[i]])
                        f.flush()
        n += 1

        for i, (x1, y1, x2, y2) in enumerate(slots):
            color = (0, 0, 255) if busy[i] else (0, 255, 0)
            label = f"{i + 1} {plates[i] or ('Occupied' if busy[i] else 'Free')}"
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 3)
            cv2.putText(frame, label, (x1, max(30, y1 - 8)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.9, color, 2)

        cv2.imshow("YOLO + OCR parking", cv2.resize(frame, (960, 540)))
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

cap.release()
cv2.destroyAllWindows()
