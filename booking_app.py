"""Parking slot prebooking website.

pip install flask waitress
python booking_app.py      then open http://127.0.0.1:5000
"""
import json
import os
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timedelta

from flask import Flask, render_template_string, request

app = Flask(__name__)
DB = "parking.db"
EV_SLOTS = ["EV1", "EV2", "EV3", "EV4"]
NORMAL_SLOTS = [f"P{i}" for i in range(1, 13)]

with closing(sqlite3.connect(DB)) as db, db:
    db.execute("""CREATE TABLE IF NOT EXISTS booking(
        id INTEGER PRIMARY KEY, vehicle TEXT, type TEXT, slot TEXT,
        start TEXT, end TEXT)""")

PAGE = """<!doctype html>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Smart Parking</title>
<style>
 body{font-family:sans-serif;max-width:420px;margin:auto;padding:16px}
 input,select,button{width:100%;padding:10px;margin:6px 0;box-sizing:border-box}
 button{background:#167d3f;color:#fff;border:0;border-radius:6px}
</style>
<h2>Book a parking slot</h2>
{% if msg %}<p><b>{{ msg }}</b></p>{% endif %}
<form method="post">
 <input name="vehicle" placeholder="Vehicle number (TN48AB1234)" required maxlength="12">
 <select name="type">
  <option>EV</option><option>Hybrid</option><option>Petrol</option><option>Diesel</option>
 </select>
 <label>Arrival <input type="datetime-local" name="start" required></label>
 <label>Duration: hours <input type="number" name="hours" min="0" max="12" value="1" required></label>
 <label>Duration: minutes
  <select name="minutes"><option>0</option><option>15</option><option>30</option><option>45</option></select>
 </label>
 <button>Book slot</button>
</form>
<p><a href="/slots">View slot map</a></p>
<p>EVs get charging slots (EV1-EV4). Other vehicles get P1-P12.</p>
"""


def camera_busy():
    """Slots the camera sees as occupied. None if the camera is not running."""
    try:
        if time.time() - os.path.getmtime("camera.json") > 5:
            return None
        with open("camera.json") as f:
            return {slot for slot, busy in json.load(f).items() if busy}
    except (OSError, ValueError):
        return None


def book(vehicle, vtype, start, minutes):
    pool = EV_SLOTS if vtype == "EV" else NORMAL_SLOTS
    end = start + timedelta(minutes=minutes)
    s, e = start.isoformat(), end.isoformat()
    with closing(sqlite3.connect(DB, isolation_level=None)) as db:
        db.execute("BEGIN IMMEDIATE")  # stops two people getting the same slot
        clash = db.execute(
            "SELECT slot, vehicle FROM booking WHERE start < ? AND end > ?",
            (e, s)).fetchall()
        if any(v == vehicle for _, v in clash):
            msg = "This vehicle already has a booking at that time."
        else:
            taken = {slot for slot, _ in clash}
            if start <= datetime.now() + timedelta(minutes=5):
                taken |= camera_busy() or set()  # a car is already there
            slot = next((x for x in pool if x not in taken), None)
            if slot:
                cur = db.execute(
                    "INSERT INTO booking(vehicle,type,slot,start,end) VALUES(?,?,?,?,?)",
                    (vehicle, vtype, slot, s, e))
                msg = (f"Booked slot {slot} from {start:%d %b %H:%M} to {end:%d %b %H:%M}. "
                       f"Booking ID: {cur.lastrowid}")
            else:
                msg = "No slot free at that time."
        db.execute("COMMIT")
    return msg


@app.route("/", methods=["GET", "POST"])
def home():
    msg = ""
    if request.method == "POST":
        try:
            vehicle = request.form["vehicle"].upper().replace(" ", "").replace("-", "")
            vtype = request.form["type"]
            start = datetime.fromisoformat(request.form["start"])
            minutes = int(request.form["hours"]) * 60 + int(request.form["minutes"])
            if (not vehicle or vtype not in ("EV", "Hybrid", "Petrol", "Diesel")
                    or not 15 <= minutes <= 720):
                msg = "Check your details. Duration must be 15 minutes to 12 hours."
            elif start < datetime.now() - timedelta(minutes=5):
                msg = "Arrival time is in the past."
            else:
                msg = book(vehicle, vtype, start, minutes)
        except (KeyError, ValueError):
            msg = "Please check your details."
    return render_template_string(PAGE, msg=msg)


MAP = """<!doctype html>
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="10">
<title>Slot map</title>
<style>
 body{font-family:sans-serif;max-width:420px;margin:auto;padding:16px}
 .grid{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}
 .slot{padding:18px 2px;border-radius:8px;text-align:center;color:#fff;background:#167d3f}
 .busy{background:#c0392b}
 .booked{background:#e67e22}
</style>
<h2>Live slot map</h2>
<p>Green = free, Red = car seen, Orange = booked</p>
<p><b>Camera: {{ 'connected' if live else 'off (bookings only)' }}</b></p>
{% for title, slots in groups %}
 <h3>{{ title }}</h3>
 <div class="grid">
 {% for s in slots %}
  <div class="slot {{ 'busy' if s in seen else 'booked' if s in busy }}"><b>{{ s }}</b><br>
   <small>{{ 'Occupied' if s in seen else 'till ' + busy[s] if s in busy else 'Free' }}</small></div>
 {% endfor %}
 </div>
{% endfor %}
<p><a href="/">Book a slot</a></p>
"""


@app.route("/slots")
def slot_map():
    now = datetime.now().isoformat()
    with closing(sqlite3.connect(DB)) as db:
        rows = db.execute(
            "SELECT slot, end FROM booking WHERE start <= ? AND end > ?",
            (now, now)).fetchall()
    busy = {slot: end[11:16] for slot, end in rows}
    groups = [("EV charging", EV_SLOTS), ("Normal parking", NORMAL_SLOTS)]
    seen = camera_busy()
    return render_template_string(MAP, groups=groups, busy=busy,
                                  seen=seen or set(), live=seen is not None)


if __name__ == "__main__":
    try:
        from waitress import serve  # pip install waitress
        print("Open http://127.0.0.1:5000")
        serve(app, host="0.0.0.0", port=5000)
    except ImportError:
        app.run(host="0.0.0.0", port=5000)