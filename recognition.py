"""Face preprocessing and open-set LBPH recognition for a single local server."""
import os
import threading

# Browser snapshots are restricted to modest dimensions before decoding.
os.environ.setdefault("OPENCV_IO_MAX_IMAGE_PIXELS", "4194304")
import cv2
import numpy as np  # OpenCV's required Python array dependency.
import storage

SHOTS = 10
MAX_DISTANCE = 55
MIN_MARGIN = 5
lock = threading.RLock()
classifier = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
model = None
revision = None

def face(file):
    if file is None:
        raise ValueError("Camera frame missing.")
    raw = np.frombuffer(file.read(), np.uint8)
    try:
        gray = cv2.imdecode(raw, cv2.IMREAD_GRAYSCALE) if raw.size else None
    except cv2.error:
        gray = None
    if gray is None:
        raise ValueError("Camera frame unreadable. Restart the camera.")
    with lock:
        boxes = classifier.detectMultiScale(cv2.equalizeHist(gray), 1.1, 5, minSize=(75,75))
    if len(boxes) != 1:
        raise ValueError("Face the camera alone, with your whole face in view.")
    x,y,w,h = boxes[0]
    crop = gray[y:y+h,x:x+w]
    if not 35 <= crop.mean() <= 220:
        raise ValueError("Adjust the light so your face is evenly lit.")
    crop = cv2.resize(crop, (160,160), interpolation=cv2.INTER_AREA)
    if cv2.Laplacian(crop,cv2.CV_64F).var() < 30:
        raise ValueError("Hold still and move closer. The image is blurry.")
    return cv2.equalizeHist(crop)

def predict(db, crop):
    global model, revision
    with lock:
        current = db.execute("SELECT revision FROM face_revision WHERE id=1").fetchone()[0]
        if model is None or current != revision:
            data = db.execute("SELECT student,png FROM samples").fetchall()
            if not data:
                raise ValueError("Register a student with face samples first.")
            faces = [cv2.imdecode(np.frombuffer(r["png"],np.uint8),0) for r in data]
            labels = np.array([r["student"] for r in data], dtype=np.int32)
            trained = cv2.face.LBPHFaceRecognizer_create()
            trained.train(faces, labels)
            temp = storage.DATA / "trainer.next.yml"
            trained.write(str(temp))
            os.replace(temp, storage.DATA / "trainer.yml")
            model, revision = trained, current
        collector = cv2.face.StandardCollector_create()
        model.predict_collect(crop,collector)
        best = {}
        for label, distance in collector.getResults():
            best[label] = min(distance, best.get(label,float("inf")))
        ranked = sorted((d,label) for label,d in best.items())
        distance,label = ranked[0]
        if distance > MAX_DISTANCE or (len(ranked)>1 and ranked[1][0]-distance < MIN_MARGIN):
            return None
        return label

def encode(crop):
    return cv2.imencode(".png",crop)[1].tobytes()
