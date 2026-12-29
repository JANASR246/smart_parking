SMART PARKING PROJECT

Setup (once):
  pip install -r requirements.txt
  For yolo_ocr_parking.py, also install the Tesseract OCR program.

Files (replace video.mp4 with your own video):
  entry_exit_counter.py  python entry_exit_counter.py video.mp4 --slots 20 --inside 0
  parking_assist.py      python parking_assist.py video.mp4
  ev_slot_alert.py       python ev_slot_alert.py video.mp4
  yolo_ocr_parking.py    python yolo_ocr_parking.py video.mp4
  booking_app.py         python booking_app.py
                         Booking page: http://127.0.0.1:5000
                         Slot map:     http://127.0.0.1:5000/slots

Each script runs separately. The booking website is not linked to the camera.

Sample video (simulated cartoon cars, 3 minutes, 16 slots):
  video.mp4 is included. make_video.py recreates it: python make_video.py
  For parking_assist.py with this video, set LIMIT = 0.11 and draw each box
  just inside the white lines. YOLO and OCR need real footage.
