from dataclasses import dataclass

from face_recog import FaceBox

IDLE = "IDLE"
TAKEOFF = "TAKEOFF"
SEARCH = "SEARCH"
TRACK = "TRACK"
REACQUIRE = "REACQUIRE"
FAILSAFE = "FAILSAFE"


@dataclass
class Axes:
    throttle: float = 0.0
    yaw: float = 0.0
    pitch: float = 0.0
    roll: float = 0.0


class Autopilot:
    """
    Machine à états:
      SEARCH    : rotation lente à la recherche du visage (altitude ~30 cm maintenue)
      TRACK     : visage trouvé -> centrage dans le cadre + suivi
      REACQUIRE : visage perdu -> rotation dans la direction de sortie du cadre
      puis retour à SEARCH.
    """

    def __init__(self, cfg):
        self.cfg = cfg
        self.state = IDLE
        self._reacquire_timer = 0.0
        self._reacquire_dir = 1.0
        self._last_err_x = 0.0
        self._last_yaw_dir = 1.0
        self.tracked_face: FaceBox | None = None

    def reset(self):
        self.state = SEARCH
        self._reacquire_timer = 0.0

    def update(self, faces: list, dt: float) -> Axes:
        if self.state not in (SEARCH, TRACK, REACQUIRE):
            return Axes()

        if faces:
            return self._track(faces[0])

        if self.state == TRACK:
            self._reacquire_dir = 1.0 if self._last_err_x >= 0 else -1.0
            if abs(self._last_err_x) < 0.05:
                self._reacquire_dir = self._last_yaw_dir if self._last_yaw_dir else 1.0
            self.state = REACQUIRE
            self._reacquire_timer = 0.0
            self.tracked_face = None

        if self.state == REACQUIRE:
            self._reacquire_timer += dt
            if self._reacquire_timer >= self.cfg.reacquire_timeout:
                self.state = SEARCH
            yaw = self._reacquire_dir * self.cfg.reacquire_yaw_rate * self.cfg.yaw_sign
            self._last_yaw_dir = self._reacquire_dir
            return Axes(yaw=yaw)

        yaw = self.cfg.search_yaw_rate * self.cfg.yaw_sign
        self._last_yaw_dir = 1.0 if self.cfg.search_yaw_rate >= 0 else -1.0
        return Axes(yaw=yaw)

    def _track(self, face: FaceBox) -> Axes:
        self.state = TRACK
        self.tracked_face = face
        h, w = face.frame_h, face.frame_w
        err_x = (face.cx - w / 2.0) / w
        err_y = (face.cy - h / 2.0) / h
        self._last_err_x = err_x

        yaw = err_x * self.cfg.track_yaw_gain * self.cfg.yaw_sign
        yaw = max(-1.0, min(1.0, yaw))

        throttle = -err_y * self.cfg.track_throttle_gain
        throttle = max(-self.cfg.track_throttle_max, min(self.cfg.track_throttle_max, throttle))

        face_h_ratio = face.h / float(h)
        pitch = (self.cfg.target_face_height_ratio - face_h_ratio) * self.cfg.track_pitch_gain
        pitch = max(-self.cfg.track_pitch_max, min(self.cfg.track_pitch_max, pitch))

        self._last_yaw_dir = 1.0 if yaw >= 0 else -1.0
        return Axes(throttle=throttle, yaw=yaw, pitch=pitch, roll=0.0)
