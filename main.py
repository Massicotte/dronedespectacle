#!/usr/bin/env python3
"""DroneDeSpectacle : drone suit son propriétaire par reconnaissance faciale.

Pré-requis : backend turbodrone lancé (uvicorn web_server:app), drone allumé,
PC connecté au WiFi du drone, visage enrôlé avec enroll.py.

Touches : t = décollage, l = atterrissage, espace = FAILSAFE (arrêt immédiat),
m = bascule autopilote/manuel. Le gamepad reprend la main dès qu'on touche les
sticks ; le bouton FAILSAFE_BUTTON arrête le drone instantanément.
"""
import logging
import logging.config
import sys
import time

import cv2

from autopilot import Autopilot, FAILSAFE, SEARCH, TRACK, REACQUIRE, IDLE
from config import Config
from face_recog import FaceRecognizer
from gamepad import GamepadInput
from link import DroneLink, VideoStream

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("main")

LOOP_HZ = 30.0

STATE_COLORS = {
    IDLE: (128, 128, 128), SEARCH: (255, 200, 0),
    TRACK: (0, 255, 0), REACQUIRE: (0, 165, 255),
    FAILSAFE: (0, 0, 255),
}


class Supervisor:
    """Priorité : FAILSAFE > manuel (gamepad) > autopilote."""

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.link = DroneLink(cfg.backend_url, cfg.drone_ip,
                              cfg.watchdog_interval, cfg.watchdog_misses)
        self.video = VideoStream(cfg.mjpeg_url)
        self.recognizer = FaceRecognizer(cfg.face_data_dir, cfg.face_confidence_threshold)
        self.gamepad = GamepadInput(cfg)
        self.autopilot = Autopilot(cfg)
        self.manual_since = None
        self.autopilot_enabled = False
        self.failsafe_done = False
        self._last_time = time.time()
        self.link.on_link_lost = self._on_link_lost

    def _on_link_lost(self):
        if not self.failsafe_done and self.autopilot_enabled:
            logger.error("[failsafe] Lien perdu en vol -> estop.")
            self.failsafe()

    def failsafe(self):
        if not self.failsafe_done:
            self.failsafe_done = True
            self.autopilot_enabled = False
        self.autopilot.state = FAILSAFE
        for _ in range(3):
            self.link.emergency_stop()
            time.sleep(0.02)
        logger.critical("[failsafe] ARRÊT D'URGENCE envoyé au drone.")

    def handle_gamepad(self, dt: float):
        for btn in self.gamepad.pop_button_events():
            if btn == self.cfg.autopilot_button:
                self.autopilot_enabled = not self.autopilot_enabled
                logger.info("[gamepad] Autopilote: %s", "ON" if self.autopilot_enabled else "OFF")
                if self.autopilot_enabled:
                    self.autopilot.reset()

        if self.gamepad.failsafe_held():
            self.failsafe()
            return None

        throttle, yaw, pitch, roll, active = self.gamepad.manual_axes()
        if active:
            self.manual_since = time.time()
        if self.manual_since is not None and time.time() - self.manual_since > self.cfg.manual_resume_delay:
            self.manual_since = None

        if self.manual_since is not None:
            return ("manual", (throttle, yaw, pitch, roll))
        return None

    def run(self):
        self.link.start()
        self.video.start()
        self.gamepad.start()
        if not self.recognizer.trained:
            logger.warning("[face] Aucun visage enrôlé (lancez enroll.py). "
                           "L'autopilote suivra n'importe quel visage détecté.")

        logger.info("Touch'és : t=décollage l=atterrissage espace=failsafe m=autopilote")

        while True:
            t = time.time()
            dt = min(0.2, t - self._last_time)
            self._last_time = t

            manual = self.handle_gamepad(dt)

            frame = self.video.latest_frame()
            faces = self.recognizer.detect(frame) if frame is not None else []

            display = frame.copy() if frame is not None else None
            if manual is not None and manual[0] == "manual":
                axes = manual[1]
                self.link.set_axes(*axes, source="gamepad")
                state = "MANUEL"
            elif self.autopilot.state == FAILSAFE:
                axes = (0.0, 0.0, 0.0, 0.0)
                self.link.set_axes(*axes)
                state = "FAILSAFE"
            elif self.autopilot_enabled:
                a = self.autopilot.update(faces, dt)
                self.link.set_axes(a.throttle, a.yaw, a.pitch, a.roll)
                state = self.autopilot.state
            else:
                state = "MANUEL" if manual else "INACTIF"

            if display is not None:
                color = STATE_COLORS.get(self.autopilot.state, (200, 200, 200))
                if faces:
                    f = faces[0]
                    cv2.rectangle(display, (f.x, f.y), (f.x + f.w, f.y + f.h), (0, 255, 0), 2)
                cv2.putText(display, state, (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
                cv2.imshow("dronedespectacle", display)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break
                elif key == ord(" ") and not self.failsafe_done:
                    self.failsafe()
                elif key == ord("t"):
                    self.autopilot_enabled = True
                    self.autopilot.reset()
                    self.link.takeoff()
                    logger.info("[cmd] Décollage.")
                elif key == ord("l"):
                    self.autopilot_enabled = False
                    self.link.land()
                    logger.info("[cmd] Atterrissage.")
                elif key == ord("m"):
                    self.autopilot_enabled = not self.autopilot_enabled
                    if self.autopilot_enabled:
                        self.autopilot.reset()
            elif manual is None and self.autopilot_enabled:
                a = self.autopilot.update(faces, dt)
                self.link.set_axes(a.throttle, a.yaw, a.pitch, a.roll)

            time.sleep(max(0.0, 1.0 / LOOP_HZ - (time.time() - t)))

        self.shutdown()

    def shutdown(self):
        try:
            if not self.failsafe_done:
                self.link.land()
        except Exception:
            pass
        self.link.stop()
        self.video.stop()
        self.gamepad.stop()
        cv2.destroyAllWindows()


def main():
    cfg = Config()
    if not cfg.drone_ip:
        logger.error("DRONE_IP non défini.")
        sys.exit(1)
    supervisor = Supervisor(cfg)
    try:
        supervisor.run()
    except KeyboardInterrupt:
        supervisor.failsafe()
        supervisor.shutdown()


if __name__ == "__main__":
    main()
