import json
import logging
import socket
import subprocess
import sys
import threading
import time
from typing import Callable, Optional

import cv2
import numpy as np
import requests
from websockets.sync.client import connect
from websockets.exceptions import ConnectionClosed

logger = logging.getLogger(__name__)


class DroneLink:
    """WebSocket de commande vers le backend turbodrone + watchdog WiFi."""

    def __init__(self, backend_url: str, drone_ip: str,
                 watchdog_interval: float = 1.0, watchdog_misses: int = 2):
        self.backend_url = backend_url
        self.drone_ip = drone_ip
        self.watchdog_interval = watchdog_interval
        self.watchdog_misses = watchdog_misses

        self._ws = None
        self._ws_lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._ws_loop, daemon=True, name="drone-ws")

        self.link_lost = False
        self._last_no_ws_log = 0.0
        self.on_link_lost: Optional[Callable[[], None]] = None
        self.on_link_restored: Optional[Callable[[], None]] = None

    def start(self):
        self._thread.start()

    def stop(self):
        self._stop.set()
        with self._ws_lock:
            if self._ws is not None:
                try:
                    self._ws.close()
                except Exception:
                    pass

    def send(self, message: dict) -> bool:
        with self._ws_lock:
            if self._ws is None:
                now = time.time()
                if now - self._last_no_ws_log > 5.0:
                    logger.warning("[link] Backend pas encore connecté, commande ignorée.")
                    self._last_no_ws_log = now
                return False
            try:
                self._ws.send(json.dumps(message))
                return True
            except Exception:
                return False

    def set_axes(self, throttle: float, yaw: float, pitch: float, roll: float, source: str = "autopilot"):
        self.send({"type": "axes", "mode": "abs",
                   "throttle": clamp(throttle), "yaw": clamp(yaw),
                   "pitch": clamp(pitch), "roll": clamp(roll),
                   "source": source})

    def takeoff(self):
        self.send({"type": "takeoff"})

    def land(self):
        self.send({"type": "land"})

    def emergency_stop(self):
        self.send({"type": "estop"})

    def _ws_loop(self):
        while not self._stop.is_set():
            try:
                with self._ws_lock:
                    self._ws = connect(self.backend_url, close_timeout=1.0)
                logger.info("[link] Connecté au backend turbodrone: %s", self.backend_url)
            except Exception as e:
                logger.warning("[link] Backend injoignable (%s), nouvelle tentative...", e)
                if self.on_link_lost:
                    self.on_link_lost()
                time.sleep(2.0)
                continue

            self._watchdog_loop()

            with self._ws_lock:
                self._ws = None

    def _watchdog_loop(self):
        misses = 0
        was_lost = False
        while not self._stop.is_set():
            time.sleep(self.watchdog_interval)
            alive = self._ping_ok()
            if alive:
                misses = 0
                if was_lost:
                    was_lost = False
                    self.link_lost = False
                    logger.info("[link] Lien drone rétabli.")
                    if self.on_link_restored:
                        self.on_link_restored()
            else:
                misses += 1
                if misses >= self.watchdog_misses:
                    if not was_lost:
                        was_lost = True
                        self.link_lost = True
                        logger.error("[link] Perte du lien drone (pas de réponse au ping).")
                        if self.on_link_lost:
                            self.on_link_lost()

    def _ping_ok(self) -> bool:
        if sys.platform == "win32":
            cmd = ["ping", "-n", "1", "-w", "1000", self.drone_ip]
        else:
            cmd = ["ping", "-c", "1", "-W", "1", self.drone_ip]
        try:
            return subprocess.run(cmd, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, timeout=2).returncode == 0
        except Exception:
            return False


def clamp(v: float, lo: float = -1.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(v)))


class VideoStream:
    """Flux MJPEG du backend -> dernière frame disponible en np.ndarray."""

    def __init__(self, mjpeg_url: str):
        self.mjpeg_url = mjpeg_url
        self._latest: Optional[np.ndarray] = None
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="mjpeg")

    def start(self):
        self._thread.start()

    def stop(self):
        self._stop.set()

    def latest_frame(self) -> Optional[np.ndarray]:
        with self._lock:
            return self._latest

    def _loop(self):
        while not self._stop.is_set():
            try:
                with requests.get(self.mjpeg_url, stream=True, timeout=(3, 5)) as r:
                    buffer = b""
                    for chunk in r.iter_content(chunk_size=4096):
                        if self._stop.is_set():
                            return
                        buffer += chunk
                        start = buffer.find(b"\xff\xd8")
                        end = buffer.find(b"\xff\xd9")
                        if start != -1 and end != -1 and end > start:
                            jpg = buffer[start:end + 2]
                            buffer = buffer[end + 2:]
                            frame = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
                            if frame is not None:
                                with self._lock:
                                    self._latest = frame
            except Exception:
                time.sleep(1.0)


class DroneSocketProber:
    """Ping TCP/UDP direct vers le drone, indépendant du backend."""

    @staticmethod
    def drone_reachable(drone_ip: str, port: int = 8080, timeout: float = 1.0) -> bool:
        try:
            with socket.create_connection((drone_ip, port), timeout=timeout):
                return True
        except Exception:
            return False
