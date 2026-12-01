import logging
import threading
import time

logger = logging.getLogger(__name__)


class GamepadInput:
    """Lecture du gamepad branché au PC + détection de reprise manuelle."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.axes = [0.0] * 16
        self.buttons = [0] * 20
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None
        self._gamepad = None
        self._prev_buttons = []
        self.button_events = []

    def start(self):
        try:
            import inputs
            pads = inputs.devices.gamepads
            if not pads:
                logger.warning("[gamepad] Aucun gamepad détecté (branchez-le avant de lancer).")
                return False
            self._gamepad = pads[0]
        except Exception as e:
            logger.warning("[gamepad] Impossible d'initialiser le gamepad: %s", e)
            return False
        self._thread = threading.Thread(target=self._loop, daemon=True, name="gamepad")
        self._thread.start()
        return True

    def stop(self):
        self._stop.set()

    def _loop(self):
        import inputs
        while not self._stop.is_set():
            try:
                events = self._gamepad.read()
                with self._lock:
                    for ev in events:
                        if ev.ev_type == "Absolute":
                            idx = ev.code.replace("ABS_", "")
                            if idx.isdigit():
                                i = int(idx)
                                if i < len(self.axes):
                                    self.axes[i] = ev.state
                        elif ev.ev_type == "Key":
                            idx = ev.code.replace("BTN_", "")
                            if idx.isdigit():
                                i = int(idx)
                                while i >= len(self.buttons):
                                    self.buttons.append(0)
                                if ev.state == 0 and i < len(self._prev_buttons) and self._prev_buttons[i]:
                                    self.button_events.append(i)
                                if i < len(self.buttons):
                                    self.buttons[i] = ev.state
                    self._prev_buttons = list(self.buttons)
            except Exception:
                time.sleep(0.5)

    @staticmethod
    def _normalize(raw: float, deadzone: float) -> float:
        v = raw * 2.0 - 1.0 if raw >= 0 else raw
        if abs(v) < deadzone:
            return 0.0
        return max(-1.0, min(1.0, v))

    def manual_axes(self):
        """Retourne (throttle, yaw, pitch, roll, active)."""
        with self._lock:
            a = list(self.axes)
        if not self._gamepad or len(a) < 4:
            return 0.0, 0.0, 0.0, 0.0, False
        dz = self.cfg.gamepad_deadzone

        def ax(idx):
            return self._normalize(a[idx], dz) if idx < len(a) else 0.0

        yaw = ax(self.cfg.gamepad_yaw_axis)
        throttle = -ax(self.cfg.gamepad_throttle_axis)
        pitch = -ax(self.cfg.gamepad_pitch_axis)
        roll = ax(self.cfg.gamepad_roll_axis)
        active = any(abs(v) > 0.0 for v in (yaw, throttle, pitch, roll))
        return throttle, yaw, pitch, roll, active

    def button_pressed(self, idx: int) -> bool:
        with self._lock:
            buttons = list(self.buttons)
        return idx < len(buttons) and buttons[idx] == 1

    def pop_button_events(self):
        with self._lock:
            events = list(self.button_events)
            self.button_events = []
        return events

    def failsafe_held(self) -> bool:
        return self.button_pressed(self.cfg.failsafe_button)
