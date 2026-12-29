"""Make a 3-minute top-view parking video (16 slots, cartoon cars).

pip install opencv-python numpy
python make_video.py        creates video.mp4
"""
import cv2
import numpy as np

W, H, FPS, SECONDS = 960, 540, 20, 180
MOVE = 4.0  # seconds a car takes to drive in or out
COLOURS = [(40, 40, 200), (200, 120, 30), (230, 230, 230), (30, 180, 220),
           (60, 140, 60), (150, 60, 150), (30, 100, 230), (180, 180, 60)]


def slot_centre(i):
    return 130 + (i % 8) * 100, 130 if i < 8 else 410


def draw_car(img, x, y, colour, sideways=False):
    w, h = (110, 56) if sideways else (56, 110)
    x, y = int(x), int(y)
    cv2.rectangle(img, (x - w // 2, y - h // 2), (x + w // 2, y + h // 2), colour, -1)
    for d in (-24, 24):  # windscreens
        dx, dy = (d, 0) if sideways else (0, d)
        ww, wh = (9, 22) if sideways else (22, 9)
        cv2.rectangle(img, (x + dx - ww, y + dy - wh), (x + dx + ww, y + dy + wh),
                      (60, 45, 35), -1)
    cv2.rectangle(img, (x - w // 2, y - h // 2), (x + w // 2, y + h // 2), (20, 20, 20), 2)


background = np.full((H, W, 3), 95, np.uint8)
for i in range(16):
    x, y = slot_centre(i)
    cv2.rectangle(background, (x - 45, y - 70), (x + 45, y + 70), (255, 255, 255), 2)
cv2.putText(background, "ENTRY >", (10, 250), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
cv2.putText(background, "EXIT >", (875, 250), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

# (start time, slot, arriving?)  one car moves at a time
events = [(5, 2, True), (15, 9, True), (25, 5, True), (35, 14, True), (45, 0, True),
          (55, 2, False), (65, 11, True), (75, 7, True), (85, 9, False), (95, 3, True),
          (105, 12, True), (115, 5, False), (125, 2, True), (135, 14, False),
          (145, 6, True), (155, 0, False), (165, 9, True)]

out = cv2.VideoWriter("video.mp4", cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
for n in range(FPS * SECONDS):
    t = n / FPS
    img = background.copy()
    parked, moving = {}, None
    for start, slot, arriving in events:
        if t >= start + MOVE:
            if arriving:
                parked[slot] = COLOURS[slot % 8]
            else:
                parked.pop(slot, None)
        elif t >= start:
            moving = (slot, arriving, (t - start) / MOVE)
            parked.pop(slot, None)

    for slot, colour in parked.items():
        draw_car(img, *slot_centre(slot), colour)

    if moving:
        slot, arriving, p = moving
        x, y = slot_centre(slot)
        # path: entry -> along lane -> slot (or slot -> lane -> exit)
        path = [(-60, 270), (x, 270), (x, y)] if arriving else [(x, y), (x, 270), (1020, 270)]
        k = min(int(p * 2), 1)
        f = p * 2 - k
        (x1, y1), (x2, y2) = path[k], path[k + 1]
        draw_car(img, x1 + (x2 - x1) * f, y1 + (y2 - y1) * f,
                 COLOURS[slot % 8], sideways=(y1 == y2))
    out.write(img)
out.release()
print("Saved video.mp4")
