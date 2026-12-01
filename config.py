import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()


def _f(name: str, default: float) -> float:
    return float(os.getenv(name, str(default)))


def _i(name: str, default: int) -> int:
    return int(os.getenv(name, str(default)))


def _s(name: str, default: str) -> str:
    return os.getenv(name, default)


@dataclass
class Config:
    backend_url: str = field(default_factory=lambda: _s("BACKEND_URL", "ws://127.0.0.1:8000/ws"))
    mjpeg_url: str = field(default_factory=lambda: _s("MJPEG_URL", "http://127.0.0.1:8000/mjpeg"))
    drone_ip: str = field(default_factory=lambda: _s("DRONE_IP", "172.16.10.1"))

    face_data_dir: str = field(default_factory=lambda: _s("FACE_DATA_DIR", "data/face_owner"))
    face_confidence_threshold: float = field(default_factory=lambda: _f("FACE_CONFIDENCE_THRESHOLD", 55.0))

    search_yaw_rate: float = field(default_factory=lambda: _f("SEARCH_YAW_RATE", 0.10))
    reacquire_yaw_rate: float = field(default_factory=lambda: _f("REACQUIRE_YAW_RATE", 0.25))
    reacquire_timeout: float = field(default_factory=lambda: _f("REACQUIRE_TIMEOUT", 4.0))
    track_yaw_gain: float = field(default_factory=lambda: _f("TRACK_YAW_GAIN", 2.0))
    track_throttle_gain: float = field(default_factory=lambda: _f("TRACK_THROTTLE_GAIN", 0.6))
    track_throttle_max: float = field(default_factory=lambda: _f("TRACK_THROTTLE_MAX", 0.18))
    track_pitch_gain: float = field(default_factory=lambda: _f("TRACK_PITCH_GAIN", 0.8))
    track_pitch_max: float = field(default_factory=lambda: _f("TRACK_PITCH_MAX", 0.15))
    target_face_height_ratio: float = field(default_factory=lambda: _f("TARGET_FACE_HEIGHT_RATIO", 0.35))
    yaw_sign: float = field(default_factory=lambda: _f("YAW_SIGN", 1.0))

    gamepad_deadzone: float = field(default_factory=lambda: _f("GAMEPAD_DEADZONE", 0.12))
    gamepad_yaw_axis: int = field(default_factory=lambda: _i("GAMEPAD_YAW_AXIS", 0))
    gamepad_throttle_axis: int = field(default_factory=lambda: _i("GAMEPAD_THROTTLE_AXIS", 1))
    gamepad_pitch_axis: int = field(default_factory=lambda: _i("GAMEPAD_PITCH_AXIS", 3))
    gamepad_roll_axis: int = field(default_factory=lambda: _i("GAMEPAD_ROLL_AXIS", 2))
    failsafe_button: int = field(default_factory=lambda: _i("FAILSAFE_BUTTON", 8))
    autopilot_button: int = field(default_factory=lambda: _i("AUTOPILOT_BUTTON", 9))
    manual_resume_delay: float = field(default_factory=lambda: _f("MANUAL_RESUME_DELAY", 1.5))

    watchdog_interval: float = field(default_factory=lambda: _f("WATCHDOG_INTERVAL", 1.0))
    watchdog_misses: int = field(default_factory=lambda: _i("WATCHDOG_MISSES", 2))
