#!/usr/bin/env python3
"""Enregistre le visage du propriétaire pour la reconnaissance.

Exemples:
  python enroll.py --source drone --count 30
  python enroll.py --source webcam --count 30

Capture des visages depuis le flux vidéo du drone ou la webcam, les recadre
et les enregistre dans data/face_owner/ pour entraîner le modèle LBPH.
"""
import argparse
import os
import time

import cv2

from config import Config
from link import VideoStream


def main():
    parser = argparse.ArgumentParser(description="Enrôlement du visage du propriétaire")
    parser.add_argument("--source", choices=["drone", "webcam"], default="drone")
    parser.add_argument("--count", type=int, default=30)
    parser.add_argument("--delay", type=float, default=0.5)
    args = parser.parse_args()

    cfg = Config()
    os.makedirs(cfg.face_data_dir, exist_ok=True)

    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")

    if args.source == "drone":
        video = VideoStream(cfg.mjpeg_url)
        video.start()
        cap = None
        print(f"Flux vidéo du drone: {cfg.mjpeg_url} (backend turbodrone requis)")
        print("Attente du flux vidéo... (drone allumé, PC connecté à son WiFi,")
        print("backend démarré, sinon Ctrl+C et relancez start.bat)")
    else:
        cap = cv2.VideoCapture(0)
        video = None
        print("Webcam locale.")

    print(f"Placez votre visage bien en face, tourné légèrement à chaque capture. "
          f"{args.count} photos seront prises. Vitesse recommandée : ~1 photo/seconde.")

    import numpy as np
    waiting = np.zeros((480, 640, 3), dtype=np.uint8)

    saved = 0
    while saved < args.count:
        if cap is not None:
            ok, frame = cap.read()
            if not ok:
                continue
        else:
            frame = video.latest_frame()
            if frame is None:
                time.sleep(0.1)
                continue

        if frame is None:
            frame = None
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if frame is not None else None
        faces = cascade.detectMultiScale(gray, 1.2, 5, minSize=(60, 60)) if gray is not None else []
        disp = frame.copy() if frame is not None else waiting.copy()
        if frame is None:
            cv2.putText(disp, "Attente du flux video...", (180, 240),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
        for (x, y, w, h) in faces:
            cv2.rectangle(disp, (x, y), (x + w, y + h), (0, 255, 0), 2)
        cv2.putText(disp, f"{saved}/{args.count}", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        cv2.imshow("enroll - q pour quitter", disp)
        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break

        if len(faces) > 0 and key != ord("q"):
            x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
            face = cv2.resize(gray[y:y + h, x:x + w], (100, 100))
            path = os.path.join(cfg.face_data_dir, f"owner_{int(time.time())}_{saved}.jpg")
            cv2.imwrite(path, face)
            saved += 1
            print(f"  photo {saved}/{args.count} -> {path}")
            time.sleep(args.delay)

    if cap is not None:
        cap.release()
    if video is not None:
        video.stop()
    cv2.destroyAllWindows()
    print(f"Terminé : {saved} visages dans {cfg.face_data_dir}. "
          f"Lancez maintenant main.py (le modèle s'entraîne au démarrage).")


if __name__ == "__main__":
    main()
