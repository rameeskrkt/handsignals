"""Central configuration and constants for AirPilot."""

from pathlib import Path
from typing import Dict, List

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"
DB_PATH = DATA_DIR / "airpilot.db"
HAND_MODEL_PATH = MODELS_DIR / "hand_landmarker.task"
FACE_MODEL_PATH = MODELS_DIR / "face_landmarker.task"
YUNET_MODEL_PATH = MODELS_DIR / "face_detection_yunet_2023mar.onnx"
SFACE_MODEL_PATH = MODELS_DIR / "face_recognition_sface_2021dec.onnx"

HAND_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/"
    "hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
)

FACE_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/"
    "face_landmarker/face_landmarker/float16/1/face_landmarker.task"
)

ALLOWED_ORIGINS: List[str] = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

HOST = "127.0.0.1"
PORT = 8000

CONTROL_MODES = [
    "mouse",
    "media",
    "presentation",
    "custom",
    "practice",
]

MODE_LABELS: Dict[str, str] = {
    "mouse": "Mouse Control Mode",
    "media": "Media Control Mode",
    "presentation": "Presentation Mode",
    "custom": "Custom Gesture Mode",
    "practice": "Gesture Practice Mode",
}

SUPPORTED_GESTURES = [
    {"id": "index_move", "label": "Index Finger Move", "category": "mouse"},
    {"id": "pinch_index", "label": "Thumb + Index Pinch", "category": "mouse"},
    {"id": "double_pinch", "label": "Double Pinch", "category": "mouse"},
    {"id": "pinch_middle", "label": "Thumb + Middle Pinch", "category": "mouse"},
    {"id": "drag_hold", "label": "Hold Pinch & Move", "category": "mouse"},
    {"id": "two_fingers_up", "label": "Two Fingers Scroll Up", "category": "scroll"},
    {"id": "two_fingers_down", "label": "Two Fingers Scroll Down", "category": "scroll"},
    {"id": "open_palm", "label": "Open Palm (Hold 1s)", "category": "media"},
    {"id": "closed_fist", "label": "Closed Fist (Hold 1s)", "category": "media"},
    {"id": "thumbs_up", "label": "Thumbs Up", "category": "media"},
    {"id": "thumbs_down", "label": "Thumbs Down", "category": "media"},
    {"id": "three_fingers", "label": "Three Fingers Raised", "category": "presentation"},
    {"id": "four_fingers", "label": "Four Fingers Raised", "category": "custom"},
    {"id": "swipe_right", "label": "Swipe Right", "category": "navigation"},
    {"id": "swipe_left", "label": "Swipe Left", "category": "navigation"},
]

SAFE_ACTIONS = [
    {"id": "none", "label": "No Action"},
    {"id": "play_pause", "label": "Play / Pause Media"},
    {"id": "mute_toggle", "label": "Mute / Unmute Volume"},
    {"id": "volume_up", "label": "Increase Volume"},
    {"id": "volume_down", "label": "Decrease Volume"},
    {"id": "next_track", "label": "Next Track"},
    {"id": "prev_track", "label": "Previous Track"},
    {"id": "next_slide", "label": "Next Slide"},
    {"id": "prev_slide", "label": "Previous Slide"},
    {"id": "start_presentation", "label": "Start Presentation (F5)"},
    {"id": "exit_presentation", "label": "Exit Presentation (Esc)"},
    {"id": "open_calculator", "label": "Open Calculator"},
    {"id": "open_notepad", "label": "Open Notepad"},
    {"id": "open_chrome", "label": "Open Chrome"},
    {"id": "left_click", "label": "Left Click"},
    {"id": "right_click", "label": "Right Click"},
    {"id": "double_click", "label": "Double Click"},
]

DEFAULT_SETTINGS = {
    "sensitivity": 1.35,
    "smoothing": 0.72,
    "confidence_threshold": 0.65,
    "pinch_threshold": 0.36,
    "cooldown_ms": 550,
    "hold_duration_ms": 1000,
    "click_method": "pinch_freeze",
    "dwell_ms": 1000,
    "camera_index": 0,
    "camera_width": 640,
    "camera_height": 480,
    "mirror_camera": True,
    "active_region_left": 0.14,
    "active_region_right": 0.86,
    "active_region_top": 0.14,
    "active_region_bottom": 0.84,
    "scroll_speed": 40,
    "natural_scroll": True,
    "low_light_threshold": 52,
    "show_landmarks": True,
    "show_active_region": True,
    "eye_tracking_enabled": False,
    "eye_sensitivity": 1.0,
    "eye_blink_ms": 800,
    "voice_control_enabled": False,
    "face_lock_enabled": False,
    "face_lock_threshold": 0.363,
}

DEFAULT_MAPPINGS = [
    {"gesture_id": "thumbs_up", "action_id": "open_calculator", "enabled": True, "description": "Launch Windows Calculator"},
    {"gesture_id": "three_fingers", "action_id": "open_notepad", "enabled": True, "description": "Launch Windows Notepad"},
    {"gesture_id": "four_fingers", "action_id": "open_chrome", "enabled": True, "description": "Launch Google Chrome"},
    {"gesture_id": "open_palm", "action_id": "play_pause", "enabled": True, "description": "Play or pause active media"},
    {"gesture_id": "closed_fist", "action_id": "mute_toggle", "enabled": True, "description": "Mute or unmute system audio"},
    {"gesture_id": "swipe_right", "action_id": "next_slide", "enabled": True, "description": "Advance to next slide"},
    {"gesture_id": "swipe_left", "action_id": "prev_slide", "enabled": True, "description": "Go back to previous slide"},
]

DEFAULT_CALIBRATION = {
    "min_x": 0.14,
    "max_x": 0.86,
    "min_y": 0.14,
    "max_y": 0.84,
    "pinch_baseline": 0.36,
    "hand_scale": 1.0,
    "calibrated_at": None,
}
