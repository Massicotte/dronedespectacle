import logging
import threading
import time

logger = logging.getLogger(__name__)

BUTTON_CODES = {
    "BTN_SOUTH": 0,
    "BTN_EAST": 1,
    "BTN_C": 2,
    "BTN_NORTH": 3,
    "BTN_WEST": 4,
    "BTN_TL": 5,
    "BTN_TR": 6,
    "BTN_TL2": 7,
    "BTN_TR2": 8,
    "BTN_SELECT": 9,
    "BTN_START": 10,
    "BTN_MODE": 11,
    "BTN_THUMBL": 12,
    "BTN_THUMBR": 13,
}

AXIS_CODES = {
    "ABS_X": "yaw",
    "ABS_Y": "throttle",
    "ABS_RX": "roll",
    "ABS_RY": "pitch",
    "ABS_Z": "left_trigger",
    "ABS_RZ": "right_trigger",
    "ABS_HAT0X": "dpad_x",
    "ABS_HAT0Y": "dpad_y",
}


class GamepadInput:
    """Lecture du gamepad branché au PC + détection de reprise manuelle.

    Les axes sont auto-calibrés : la première valeur lue devient le centre,
    ce qui gère les deux conventions (-1..1 au centre 0, ou 0..1 au centre 0.5).
    """

    def __init__(self, cfg):
        self.cfg = cfg
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None
        self._gamepad = None
        self._centers = {}
        self._values = {}
        self._buttons = set()
        self.button_events = []

    def start(self):
        try:
            import inputs
            pads = inputs.devices.gamepads
            if not pads:
                logger.warning("[gamepad] Aucun gamepad détecté (branchez-le avant de lancer).")
                return False
            self._gamepad = pads[0]
            logger.info("[gamepad] Gamepad détecté : %s", self._gamepad)
        except Exception as e:
            logger.warning("[gamepad] Impossible d'initialiser le gamepad: %s", e)
            return False
        self._thread = threading.Thread(target=self._loop, daemon=True, name="gamepad")
        self._thread.start()
        time.sleep(0.3)
        return True

    def stop(self):
        self._stop.set()

    def _loop(self):
        while not self._stop.is_set():
            try:
                events = self._gamepad.read()
            except Exception:
                time.sleep(0.5)
                continue
            with self._lock:
                for ev in events:
                    code = ev.code
                    if ev.ev_type == "Absolute":
                        name = AXIS_CODES.get(code, code)
                        if name not in self._values and name not in ("dpad_x", "dpad_y"):
                            self._centers[name] = ev.state
                        self._values[name] = ev.state
                    elif ev.ev_type == "Key":
                        idx = BUTTON_CODES.get(code)
                        if idx is None:
                            continue
                        if ev.state and idx not in self._buttons:
                            self._buttons.add(idx)
                            self.button_events.append(idx)
                        elif not ev.state:
                            self._buttons.discard(idx)

    def _normalized(self, name) -> float:
        raw = self._values.get(name)
        if raw is None:
            return 0.0
        center = self._centers.get(name, 0.0)
        lo, hi = (0.0, 1.0) if center >= 0.25 else (-1.0, 1.0)
        if raw >= center:
            v = (raw - center) / max(1e-6, hi - center)
        else:
            v = (raw - center) / max(1e-6, center - lo)
        v = max(-1.0, min(1.0, v))
        dz = self.cfg.gamepad_deadzone
        return v if abs(v) > dz else 0.0

    def manual_axes(self):
        """Retourne (throttle, yaw, pitch, roll, active)."""
        if not self._gamepad:
            return 0.0, 0.0, 0.0, 0.0, False
        with self._lock:
            yaw = self._normalized("yaw")
            raw_throttle = self._normalized("throttle")
            pitch = self._normalized("pitch")
            roll = self._normalized("roll")
        throttle = -raw_throttle
        active = any(abs(v) > 0.0 for v in (yaw, raw_throttle, pitch, roll))
        return throttle, yaw, pitch, roll, active

    def pop_button_events(self):
        with self._lock:
            events = list(self.button_events)
            self.button_events = []
        return events

    def button_held(self, idx: int) -> bool:
        with self._lock:
            return idx in self._buttons

    def failsafe_held(self) -> bool:
        return self.button_held(self.cfg.failsafe_button)
