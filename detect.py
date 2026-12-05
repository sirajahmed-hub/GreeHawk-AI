# detector.py - PRODUCTION VERSION with Cloudinary
import cv2
from ultralytics import YOLO
import torch
import time
import os
import json
import socket
import firebase_admin
from firebase_admin import credentials, db

# New imports for Cloudinary + .env
import cloudinary
import cloudinary.uploader
from dotenv import load_dotenv
from PIL import Image
import io

# ================= LOAD ENV & CLOUDINARY SETUP =================
load_dotenv()

cloudinary.config(
    cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
    api_key=os.getenv("CLOUDINARY_API_KEY"),
    api_secret=os.getenv("CLOUDINARY_API_SECRET"),
    secure=True
)

# ================= FIREBASE SETUP =================
try:
    cred = credentials.Certificate("firebase_key.json")
    firebase_admin.initialize_app(cred, {
        "databaseURL": "https://ai-trash-fyp-default-rtdb.firebaseio.com/"
    })
    print("✅ Firebase initialized successfully")
except FileNotFoundError:
    print("❌ firebase_key.json not found. Firebase features will be disabled.")
    db = None
except Exception as e:
    print(f"❌ Firebase init failed: {e}")
    db = None

# ================= CONFIG =================
MODEL_PATH = r"D:\yolo 1920 x1080 50 epchs results\yolo1920 50 epochs results\best.pt"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

OFFLINE_DIR = "offline_data"
JSON_FILE = os.path.join(OFFLINE_DIR, "detections.json")
os.makedirs(OFFLINE_DIR, exist_ok=True)

# Filtration parameters
SAVE_INTERVAL = 30
CONFIDENCE_THRESHOLD = 0.4
BLUR_THRESHOLD = 100
DISTANCE_THRESHOLD = 9

KNOWN_WIDTH = 0.2
FOCAL_LENGTH = 500

PROCESS_EVERY_N_FRAMES = 50

# ================= KNOWN TRASH CLASSES =================
KNOWN_CLASSES = {
    "plastic_bag",
    "plastic_wrapper",
    # add all your actual class names here
}

def classify_label(label):
    """Returns label as-is if trash, else marks as Anomaly."""
    if label.lower() in {c.lower() for c in KNOWN_CLASSES}:
        return label
    return f"ANOMALY ({label})"

last_save_time = 0
internet_cache = None
internet_cache_time = 0
INTERNET_CACHE_TTL = 10

# ================= UTILITIES =================
def internet_available():
    global internet_cache, internet_cache_time
    now = time.time()
    if now - internet_cache_time < INTERNET_CACHE_TTL:
        return internet_cache
    try:
        socket.create_connection(("8.8.8.8", 53), timeout=2)
        internet_cache = True
    except:
        internet_cache = False
    internet_cache_time = now
    return internet_cache


def estimate_distance(w_pix):
    if w_pix == 0:
        return 999
    return (KNOWN_WIDTH * FOCAL_LENGTH) / w_pix


def is_blurry(frame):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    variance = cv2.Laplacian(gray, cv2.CV_64F).var()
    return variance < BLUR_THRESHOLD, variance


def upload_to_cloudinary(frame, labels_list):
    """Upload image directly to Cloudinary and save metadata to Firebase"""
    try:
        pil_image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        img_byte_arr = io.BytesIO()
        pil_image.save(img_byte_arr, format='JPEG', quality=95)
        img_bytes = img_byte_arr.getvalue()

        result = cloudinary.uploader.upload(
            img_bytes,
            folder="detections",
            resource_type="image"
        )

        upload_data = {
            "labels":      [obj["label"]      for obj in labels_list],
            "confidences": [obj["confidence"] for obj in labels_list],
            "cloudinary_url": result["secure_url"],
            "public_id": result["public_id"],
            "timestamp": int(time.time()),
            "synced": True
        }

        if db is not None:
            db.reference("detections").push(upload_data)
            print(f"✅ Uploaded to Cloudinary: {result['secure_url']}")
        else:
            print("⚠️ Firebase not available.")

        return True

    except Exception as e:
        print(f"❌ Cloudinary upload failed: {e}")
        return False


# ================= OFFLINE FALLBACK =================
def save_offline(frame, labels_list):
    """Save to local disk when no internet (old method)"""
    timestamp = int(time.time())
    ms = int((time.time() % 1) * 1000)
    img_name = f"{timestamp}_{ms:03d}.jpg"
    img_path = os.path.join(OFFLINE_DIR, img_name)

    cv2.imwrite(img_path, frame)

    record = {
        "image": img_name,
        "labels":      [obj["label"]      for obj in labels_list],
        "confidences": [obj["confidence"] for obj in labels_list],
        "labels": labels_list,
        "count": len(labels_list),
        "timestamp": timestamp,
        "synced": False
    }

    data = []
    if os.path.exists(JSON_FILE):
        with open(JSON_FILE, 'r') as f:
            data = json.load(f)

    data.append(record)

    unsynced = [item for item in data if not item.get("synced", False)]
    synced = [item for item in data if item.get("synced", False)][-50:]
    data = unsynced + synced

    with open(JSON_FILE, 'w') as f:
        json.dump(data, f, indent=2)

    print(f"💾 SAVED OFFLINE: {img_name} with {len(labels_list)} objects")


def sync_to_firebase():
    """Sync offline images to Cloudinary + Firebase when internet returns"""
    if db is None or not internet_available() or not os.path.exists(JSON_FILE):
        print("⚠️ Nothing to sync or Firebase not available.")
        return False

    print("🌐 Internet available. Syncing offline data...")

    with open(JSON_FILE, 'r') as f:
        data = json.load(f)

    synced_count = 0
    for item in data[:]:
        if not item.get("synced", False):
            img_path = os.path.join(OFFLINE_DIR, item["image"])

            if not os.path.exists(img_path):
                continue

            frame = cv2.imread(img_path)
            if frame is None:
                continue

            success = upload_to_cloudinary(frame, item["labels"])
            if success:
                item["synced"] = True
                synced_count += 1

    if synced_count > 0:
        with open(JSON_FILE, 'w') as f:
            json.dump(data, f, indent=2)
        print(f"✅ Synced {synced_count} offline records successfully")
        return True
    else:
        print("ℹ️ No unsynced records found.")
        return True


# ================= YOLO SETUP =================
model = YOLO(MODEL_PATH)
model.to(DEVICE)


# ================= MAIN =================
def main():
    global last_save_time

    # ================= NEW MENU =================
    print("\n" + "="*50)
    print("🚀 AI Trash Detection System")
    print("="*50)
    print("1. Sync to Firebase (Offline → Cloud)")
    print("2. Run Detections")
    print("="*50)

    while True:
        choice = input("Enter your choice (1 or 2): ").strip()
        if choice in ['1', '2']:
            break
        print("❌ Invalid input! Please enter 1 or 2.")

    if choice == '1':
        print("\n🔄 Starting sync only...")
        sync_to_firebase()
        print("\n✅ Sync completed. Exiting program.")
        return  # Exit after sync

    # If choice == 2, continue with normal detection flow
    print("\n🔄 Checking for unsynced offline data on startup...")
    sync_to_firebase()

    VIDEO_PATH = r"D:\Fast Trash\DJI_0106.MP4"

    cap = cv2.VideoCapture(VIDEO_PATH)
    if not cap.isOpened():
        print(f"❌ Video file not found: {VIDEO_PATH}")
        return

    print("=" * 60)
    print("🚀 DETECTION STARTED (Cloudinary Mode)")
    print("=" * 60)

    frame_count = 0
    last_frame_copy = None

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        frame_count += 1

        if frame_count % 30 == 0:
            sync_to_firebase()

        if frame_count % PROCESS_EVERY_N_FRAMES != 0:
            if last_frame_copy is not None:
                cv2.imshow("Live Detection", last_frame_copy)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
            continue

        results = model(frame)
        print(model.overrides)
        detected_objects = []
        frame_copy = frame.copy()

        for r in results:
            for box in r.boxes:
                confidence = float(box.conf)
                if confidence < CONFIDENCE_THRESHOLD:
                    continue

                x1, y1, x2, y2 = map(int, box.xyxy[0])
                label = model.names[int(box.cls)]
                label = classify_label(label)  
                w = x2 - x1
                distance = estimate_distance(w)

                if "wrapper" in label.lower():
                    color = (100, 255, 255)
                elif "bag" in label.lower():
                    color = (255, 100, 100)
                else:
                    color = (0, 255, 0)

                cv2.rectangle(frame_copy, (x1, y1), (x2, y2), color, 2)
                cv2.putText(frame_copy, f"{label} {distance:.1f}m", 
                        (x1, y1-10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

                if distance < DISTANCE_THRESHOLD:
                     detected_objects.append({
                         "label": label,
                         "confidence": round(confidence, 3)
                     })

        current_time = time.time()

        if detected_objects and (current_time - last_save_time >= SAVE_INTERVAL):
            blurry, blur_value = is_blurry(frame_copy)

            if not blurry:
                print(f"📷 Clear frame detected → Attempting upload...")

                if internet_available():
                    success = upload_to_cloudinary(frame_copy, detected_objects)
                    if success:
                        last_save_time = current_time
                else:
                    print("🌐 No internet → Saving offline")
                    save_offline(frame_copy, detected_objects)
                    last_save_time = current_time
            else:
                print(f"❌ Blurry frame skipped (blur={blur_value:.1f})")

        if detected_objects:
            cv2.putText(frame_copy, f"Objects: {len(detected_objects)}", 
                       (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)

        last_frame_copy = frame_copy
        cv2.imshow("Live Detection", frame_copy)

        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cap.release()
    cv2.destroyAllWindows()
    print("\n🛑 Detection stopped")


if __name__ == "__main__":
    main()