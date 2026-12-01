import os
from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np


@dataclass
class FaceBox:
    x: int
    y: int
    w: int
    h: int
    label: int
    confidence: float
    frame_w: int = 0
    frame_h: int = 0

    @property
    def cx(self) -> float:
        return self.x + self.w / 2.0

    @property
    def cy(self) -> float:
        return self.y + self.h / 2.0


class FaceRecognizer:
    """Détection (Haar) + reconnaissance (LBPH) du visage du propriétaire."""

    def __init__(self, data_dir: str, confidence_threshold: float = 55.0):
        self.data_dir = data_dir
        self.confidence_threshold = confidence_threshold
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        self.detector = cv2.CascadeClassifier(cascade_path)
        self.model = None
        self.trained = False
        self._load()

    def _load(self):
        if not os.path.isdir(self.data_dir):
            return
        images, labels = [], []
        for name in sorted(os.listdir(self.data_dir)):
            if not name.lower().endswith((".jpg", ".jpeg", ".png")):
                continue
            img = cv2.imread(os.path.join(self.data_dir, name), cv2.IMREAD_GRAYSCALE)
            if img is None:
                continue
            faces = self.detector.detectMultiScale(img, 1.2, 5)
            for (x, y, w, h) in faces:
                images.append(cv2.resize(img[y:y + h, x:x + w], (100, 100)))
                labels.append(0)
        if len(images) >= 5:
            try:
                self.model = cv2.face.LBPHFaceRecognizer_create()
                self.model.train(images, np.array(labels))
                self.trained = True
            except AttributeError:
                print("ERREUR : OpenCV sans module 'face' (contrib).")
                print("Lancez :  pip uninstall -y opencv-python opencv-python-headless")
                print("puis :    pip install --force-reinstall --no-deps opencv-contrib-python")
                print("-> La reconnaissance propre à votre visage est désactivée ;")
                print("   l'autopilote suivra n'importe quel visage détecté.")

    def detect(self, frame: np.ndarray, recognize: bool = True) -> list:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.equalizeHist(gray)
        rects = self.detector.detectMultiScale(gray, 1.2, 5, minSize=(40, 40))
        results = []
        for (x, y, w, h) in rects:
            label, confidence = 0, 0.0
            if recognize and self.trained:
                label, confidence = self.model.predict(
                    cv2.resize(gray[y:y + h, x:x + w], (100, 100)))
            else:
                label = 0
            recognized = (not self.trained) or (label == 0 and confidence <= self.confidence_threshold)
            if recognized:
                results.append(FaceBox(int(x), int(y), int(w), int(h), label, float(confidence),
                                       frame_w=frame.shape[1], frame_h=frame.shape[0]))
        results.sort(key=lambda f: -f.w * f.h)
        return results
