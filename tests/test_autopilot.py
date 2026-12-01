from types import SimpleNamespace

from autopilot import Autopilot, SEARCH, TRACK, REACQUIRE
from face_recog import FaceBox


def make_cfg(**overrides):
    defaults = dict(search_yaw_rate=0.1, reacquire_yaw_rate=0.25, reacquire_timeout=4.0,
                    track_yaw_gain=2.0, track_throttle_gain=0.6, track_throttle_max=0.18,
                    track_pitch_gain=0.8, track_pitch_max=0.15,
                    target_face_height_ratio=0.35, yaw_sign=1.0)
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def face(cx, cy, w=60, h=60, frame_w=640, frame_h=480):
    return FaceBox(int(cx - w / 2), int(cy - h / 2), w, h, 0, 30.0, frame_w, frame_h)


def test_search_rotates_slowly():
    ap = Autopilot(make_cfg())
    ap.reset()
    axes = ap.update([], dt=0.1)
    assert ap.state == SEARCH
    assert axes.yaw == 0.1
    assert axes.throttle == 0.0


def test_search_to_track_and_centering():
    ap = Autopilot(make_cfg())
    ap.reset()
    axes = ap.update([face(cx=800, cy=240, frame_w=640, frame_h=480)], dt=0.1)
    assert ap.state == TRACK
    assert axes.yaw > 0


def test_track_centers_when_face_on_left():
    ap = Autopilot(make_cfg())
    ap.reset()
    axes = ap.update([face(cx=100, cy=240)], dt=0.1)
    assert axes.yaw < 0


def test_track_vertical_correction():
    ap = Autopilot(make_cfg())
    ap.reset()
    up = ap.update([face(cx=320, cy=100)], dt=0.1)
    down = ap.update([face(cx=320, cy=400)], dt=0.1)
    assert up.throttle > 0
    assert down.throttle < 0


def test_lost_face_reacquires_toward_exit_direction():
    ap = Autopilot(make_cfg())
    ap.reset()
    ap.update([face(cx=800, cy=240, frame_w=640, frame_h=480)], dt=0.1)
    axes = ap.update([], dt=0.1)
    assert ap.state == REACQUIRE
    assert axes.yaw > 0
    axes = ap.update([], dt=0.1)
    assert axes.yaw > 0


def test_reacquire_falls_back_to_search():
    cfg = make_cfg(reacquire_timeout=0.5)
    ap = Autopilot(cfg)
    ap.reset()
    ap.update([face(cx=800, cy=240, frame_w=640, frame_h=480)], dt=0.1)
    ap.update([], dt=0.1)
    ap.update([], dt=0.6)
    assert ap.state == SEARCH
    assert abs(ap.update([], dt=0.1).yaw - cfg.search_yaw_rate) < 1e-9


def test_yaw_sign_inverted():
    ap = Autopilot(make_cfg(yaw_sign=-1.0))
    ap.reset()
    axes = ap.update([], dt=0.1)
    assert axes.yaw == -0.1
