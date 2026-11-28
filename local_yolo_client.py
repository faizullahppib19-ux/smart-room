from ultralytics import YOLO
import cv2
import base64
import requests
import time

# GANTI dengan URL Vercel Anda setelah deploy selesai
VERCEL_YOLO_URL = "https://nama-project-anda.vercel.app/api/yolo"

print("[YOLO] Memuat model...")
model = YOLO("models/yolov8n.pt")

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

if not cap.isOpened():
    raise RuntimeError("Webcam tidak ditemukan!")

print("[YOLO] Mulai mengirim data deteksi ke Vercel...")
last_sent = 0

try:
    while True:
        ret, frame = cap.read()
        if not ret:
            time.sleep(0.1)
            continue

        results = model.predict(
            source=frame,
            classes=[0],
            conf=0.5,
            imgsz=640,
            verbose=False
        )

        jumlah_orang = len(results[0].boxes)
        frame_hasil = results[0].plot()

        cv2.putText(
            frame_hasil,
            f"Jumlah Orang: {jumlah_orang}",
            (20, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (0, 255, 0),
            2
        )

        cv2.imshow("YOLOv8 Local Streamer (Tekan Q untuk keluar)", frame_hasil)

        # Kirim ke Vercel setiap 1.5 detik
        if time.time() - last_sent >= 1.5:
            last_sent = time.time()

            small_frame = cv2.resize(frame_hasil, (480, 360))
            _, buffer = cv2.imencode(".jpg", small_frame, [cv2.IMWRITE_JPEG_QUALITY, 60])
            frame_b64 = base64.b64encode(buffer).decode("utf-8")

            try:
                res = requests.post(
                    VERCEL_YOLO_URL,
                    json={
                        "people": jumlah_orang,
                        "frame_base64": f"data:image/jpeg;base64,{frame_b64}"
                    },
                    timeout=5
                )
                print(f"[SYNC] Orang: {jumlah_orang} | HTTP: {res.status_code}")
            except Exception as e:
                print("[SYNC ERROR]", e)

        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

finally:
    cap.release()
    cv2.destroyAllWindows()
