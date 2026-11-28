from flask import Flask, render_template, jsonify, request
from datetime import datetime, timezone, timedelta
import os
import json
import time
import requests

app = Flask(
    __name__,
    template_folder="../templates",
    static_folder="../static"
)

# ==========================================
# KONFIGURASI UPSTASH REDIS (ENVIRONMENT VARS)
# ==========================================
# Tambahkan di Vercel -> Settings -> Environment Variables:
# 1. UPSTASH_REDIS_REST_URL
# 2. UPSTASH_REDIS_REST_TOKEN

REDIS_URL = os.environ.get("UPSTASH_REDIS_REST_URL", "").rstrip("/")
REDIS_TOKEN = os.environ.get("UPSTASH_REDIS_REST_TOKEN", "")
STATE_KEY = "smart_room_state"
CAMERA_KEY = "smart_room_camera_frame"

ESP_TIMEOUT = 10.0  # Toleransi latency internet (10 detik)
WIB = timezone(timedelta(hours=7))

DEFAULT_STATE = {
    "temperature": 0,
    "humidity": 0,
    "people": 0,
    "fan_speed": 0,
    "fan_status": "OFF",
    "mode": "AUTO",
    "manual_fan_speed": 0,
    "esp_online": False,
    "esp_ip": "--",
    "last_esp_seen": 0.0,
    "timestamp": "--"
}

memory_fallback = DEFAULT_STATE.copy()
memory_frame = ""


def load_state():
    global memory_fallback
    if not REDIS_URL or not REDIS_TOKEN:
        return memory_fallback.copy()

    try:
        res = requests.get(
            f"{REDIS_URL}/get/{STATE_KEY}",
            headers={"Authorization": f"Bearer {REDIS_TOKEN}"},
            timeout=3
        )
        data = res.json().get("result")
        if data:
            state = DEFAULT_STATE.copy()
            state.update(json.loads(data))
            return state
    except Exception as e:
        print("[REDIS GET ERROR]", e)

    return memory_fallback.copy()


def save_state(state):
    global memory_fallback
    memory_fallback = state.copy()

    if not REDIS_URL or not REDIS_TOKEN:
        return

    try:
        requests.post(
            f"{REDIS_URL}/set/{STATE_KEY}",
            headers={"Authorization": f"Bearer {REDIS_TOKEN}"},
            data=json.dumps(state),
            timeout=3
        )
    except Exception as e:
        print("[REDIS SET ERROR]", e)


# ==========================================
# HALAMAN DASHBOARD
# ==========================================

@app.route("/")
def index():
    return render_template("index.html")


# ==========================================
# API KONTROL MANUAL / OTOMATIS DARI WEB
# ==========================================

@app.route("/api/control", methods=["POST"])
def set_control():
    incoming = request.get_json(silent=True)
    if not isinstance(incoming, dict):
        return jsonify({"status": "error", "message": "Data JSON tidak valid"}), 400

    state = load_state()

    if "mode" in incoming and incoming["mode"] in ["AUTO", "MANUAL"]:
        state["mode"] = incoming["mode"]

    if "manual_fan_speed" in incoming:
        speed = int(incoming["manual_fan_speed"])
        state["manual_fan_speed"] = max(0, min(100, speed))

    if state["mode"] == "MANUAL":
        state["fan_speed"] = state["manual_fan_speed"]
        state["fan_status"] = "ON" if state["fan_speed"] > 0 else "OFF"

    save_state(state)

    return jsonify({
        "status": "success",
        "control": {
            "mode": state["mode"],
            "manual_fan_speed": state["manual_fan_speed"],
            "fan_speed": state["fan_speed"],
            "fan_status": state["fan_status"]
        }
    }), 200


# ==========================================
# API MENERIMA DATA DARI ESP32
# ==========================================

@app.route("/api/esp32", methods=["POST"])
def receive_esp32():
    incoming = request.get_json(silent=True)
    if not isinstance(incoming, dict):
        return jsonify({"status": "error", "message": "Data JSON tidak valid"}), 400

    state = load_state()
    state["last_esp_seen"] = time.time()
    state["esp_online"] = True

    forwarded_ip = request.headers.get("X-Forwarded-For", request.remote_addr or "--")
    state["esp_ip"] = forwarded_ip.split(",")[0].strip()

    if "temperature" in incoming:
        state["temperature"] = incoming["temperature"]
    elif "suhu" in incoming:
        state["temperature"] = incoming["suhu"]

    if "humidity" in incoming:
        state["humidity"] = incoming["humidity"]
    elif "kelembapan" in incoming:
        state["humidity"] = incoming["kelembapan"]

    if state["mode"] == "AUTO":
        if "fan_speed" in incoming:
            state["fan_speed"] = incoming["fan_speed"]
        if "fan_status" in incoming:
            state["fan_status"] = incoming["fan_status"]
    else:
        state["fan_speed"] = state["manual_fan_speed"]
        state["fan_status"] = "ON" if state["manual_fan_speed"] > 0 else "OFF"

    state["timestamp"] = datetime.now(WIB).strftime("%d-%m-%Y %H:%M:%S")
    save_state(state)

    return jsonify({
        "status": "success",
        "mode": state["mode"],
        "manual_fan_speed": state["manual_fan_speed"],
        "people": state["people"]
    }), 200


# ==========================================
# API MENERIMA DATA & FRAME DARI LAPTOP YOLO
# ==========================================

@app.route("/api/yolo", methods=["POST"])
def receive_yolo():
    global memory_frame
    incoming = request.get_json(silent=True)
    if not isinstance(incoming, dict):
        return jsonify({"status": "error", "message": "Data JSON tidak valid"}), 400

    state = load_state()
    if "people" in incoming:
        state["people"] = max(0, int(incoming["people"]))
    save_state(state)

    if "frame_base64" in incoming and incoming["frame_base64"]:
        memory_frame = incoming["frame_base64"]
        if REDIS_URL and REDIS_TOKEN:
            try:
                requests.post(
                    f"{REDIS_URL}/set/{CAMERA_KEY}",
                    headers={"Authorization": f"Bearer {REDIS_TOKEN}"},
                    data=memory_frame,
                    timeout=3
                )
            except Exception as e:
                print("[REDIS FRAME ERROR]", e)

    return jsonify({"status": "success", "people": state["people"]}), 200


@app.route("/api/camera_frame", methods=["GET"])
def get_camera_frame():
    frame_b64 = memory_frame
    if REDIS_URL and REDIS_TOKEN:
        try:
            res = requests.get(
                f"{REDIS_URL}/get/{CAMERA_KEY}",
                headers={"Authorization": f"Bearer {REDIS_TOKEN}"},
                timeout=3
            )
            result = res.json().get("result")
            if result:
                frame_b64 = result
        except Exception as e:
            print("[REDIS FRAME GET ERROR]", e)

    return jsonify({"frame": frame_b64})


# ==========================================
# API DATA UNTUK DASHBOARD & ESP32
# ==========================================

@app.route("/api/data", methods=["GET"])
def get_data():
    state = load_state()
    last_seen = float(state.get("last_esp_seen", 0))
    state["esp_online"] = last_seen > 0 and (time.time() - last_seen) <= ESP_TIMEOUT
    return jsonify(state)


@app.route("/api/status", methods=["GET"])
def system_status():
    state = load_state()
    last_seen = float(state.get("last_esp_seen", 0))
    is_esp_alive = last_seen > 0 and (time.time() - last_seen) <= ESP_TIMEOUT
    return jsonify({
        "flask": "ONLINE (VERCEL)",
        "esp32": "ONLINE" if is_esp_alive else "OFFLINE",
        "esp_ip": state.get("esp_ip", "--")
    })
