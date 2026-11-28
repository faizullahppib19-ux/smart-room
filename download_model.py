from ultralytics import YOLO
import os
import shutil

os.makedirs("models", exist_ok=True)
model = YOLO("yolov8n.pt")

if not os.path.exists("models/yolov8n.pt"):
    shutil.copy("yolov8n.pt", "models/yolov8n.pt")

print("================================")
print("MODEL YOLOv8 BERHASIL DISIAPKAN")
print("Lokasi: models/yolov8n.pt")
print("================================")
