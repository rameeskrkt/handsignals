"""Eye tracking & double-blink (2x) click detector using MediaPipe Face Landmarker."""

import math
from pathlib import Path
import time
from typing import Optional, Tuple
import urllib.request

from backend.config import FACE_MODEL_PATH, FACE_MODEL_URL
from backend.utils.logging_utils import get_logger

logger = get_logger("airpilot.eye_tracking")


def ensure_face_model(model_path: Path = FACE_MODEL_PATH) -> bool:
    """Download the official MediaPipe Face Landmarker task asset if missing."""
    model_path.parent.mkdir(parents=True, exist_ok=True)
    if model_path.exists() and model_path.stat().st_size > 100_000:
        return True
    try:
        logger.info("Downloading MediaPipe face_landmarker.task model...")
        urllib.request.urlretrieve(FACE_MODEL_URL, str(model_path))
        logger.info("Saved face_landmarker.task (%d bytes)", model_path.stat().st_size)
        return True
    except Exception as exc:
        logger.warning("Could not download face_landmarker.task: %s", exc)
        return False


def _dist2d(a, b) -> float:
    return math.hypot(float(a.x) - float(b.x), float(a.y) - float(b.y))


class EyeTrackingModule:
    """Detects double-blink (2x eye close) for hands-free zero-shake clicking."""

    def __init__(self) -> None:
        self.enabled = False
        self._available = False
        self._status_message = "Ready (face_landmarker.task)"
        self._landmarker = None
        self._mp = None
        self._last_ts_ms = 0

        # Double-blink state machine
        self._eyes_closed = False
        self._closed_since: float = 0.0
        self._blink_times: list[float] = []
        self._last_double_blink: float = 0.0
        self._last_ear: float = 0.30

        # Optional long-blink timer
        self._blink_start: Optional[float] = None

    @property
    def available(self) -> bool:
        return self._available

    @property
    def last_ear(self) -> float:
        return round(self._last_ear, 3)

    @property
    def eyes_closed(self) -> bool:
        return self._eyes_closed

    @property
    def status(self) -> dict:
        return {
            "enabled": self.enabled,
            "available": self._available,
            "message": self._status_message,
            "model_present": FACE_MODEL_PATH.exists(),
            "ear": self.last_ear,
            "eyes_closed": self._eyes_closed,
        }

    def ensure_initialized(self) -> bool:
        """Lazily initialize MediaPipe FaceLandmarker when double-blink click is active."""
        if self._landmarker is not None:
            self._available = True
            return True

        if not ensure_face_model(FACE_MODEL_PATH):
            self._available = False
            self._status_message = (
                "face_landmarker.task not found in backend/models/."
            )
            return False

        try:
            import mediapipe as mp
            from mediapipe.tasks import python as mp_tasks
            from mediapipe.tasks.python import vision

            opts = vision.FaceLandmarkerOptions(
                base_options=mp_tasks.BaseOptions(
                    model_asset_path=str(FACE_MODEL_PATH)
                ),
                running_mode=vision.RunningMode.VIDEO,
                num_faces=1,
                min_face_detection_confidence=0.45,
                min_face_presence_confidence=0.45,
                min_tracking_confidence=0.45,
            )
            self._landmarker = vision.FaceLandmarker.create_from_options(opts)
            self._mp = mp
            self._available = True
            self._status_message = "Active — Double-blink (2x) click ready"
            logger.info("MediaPipe FaceLandmarker initialized for double-blink click.")
            return True
        except Exception as exc:
            self._available = False
            self._status_message = f"Eye tracking unavailable: {exc}"
            logger.warning(self._status_message)
            return False

    def set_enabled(self, enabled: bool) -> dict:
        if not enabled:
            self.enabled = False
            self.reset_blink_state()
            self._status_message = "Disabled (optional module)"
            return self.status

        if self.ensure_initialized():
            self.enabled = True
        else:
            self.enabled = False
        return self.status

    def reset_blink_state(self) -> None:
        self._eyes_closed = False
        self._closed_since = 0.0
        self._blink_times.clear()
        self._blink_start = None

    @staticmethod
    def _eye_ear(lm, top_idx: int, bottom_idx: int, left_idx: int, right_idx: int) -> float:
        vert = _dist2d(lm[top_idx], lm[bottom_idx])
        horiz = _dist2d(lm[left_idx], lm[right_idx])
        if horiz < 1e-4:
            return 0.30
        return vert / horiz

    def detect_double_blink(
        self,
        frame_bgr,
        ear_threshold: float = 0.19,
        max_gap_s: float = 0.95,
        cooldown_s: float = 0.85,
        now: Optional[float] = None,
    ) -> Tuple[bool, bool, float]:
        """Detect a 2x blink (two intentional eye closures within max_gap_s).

        Returns (eyes_closed, double_blink_triggered, current_ear).
        """
        if not self.ensure_initialized() or self._landmarker is None:
            return False, False, 0.30

        current_time = time.monotonic() if now is None else now
        try:
            import cv2

            rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
            mp_img = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
            ts_ms = int(current_time * 1000)
            if ts_ms <= self._last_ts_ms:
                ts_ms = self._last_ts_ms + 1
            self._last_ts_ms = ts_ms

            res = self._landmarker.detect_for_video(mp_img, ts_ms)
            if not res.face_landmarks:
                self._eyes_closed = False
                return False, False, 0.30

            lm = res.face_landmarks[0]
            if len(lm) < 387:
                return False, False, 0.30

            # Normalized EAR for BOTH eyes (stable at any webcam distance)
            right_ear = self._eye_ear(lm, 159, 145, 33, 133)
            left_ear = self._eye_ear(lm, 386, 374, 362, 263)
            ear = (right_ear + left_ear) * 0.5
            self._last_ear = ear

            closed_now = ear < ear_threshold
            double_blink = False

            if closed_now and not self._eyes_closed:
                # Eyes just closed
                self._eyes_closed = True
                self._closed_since = current_time
            elif not closed_now and self._eyes_closed:
                # Eyes just reopened -> count valid blink
                self._eyes_closed = False
                blink_duration = current_time - self._closed_since
                if 0.04 <= blink_duration <= 0.75:
                    # Keep only recent blinks inside window
                    self._blink_times = [
                        t for t in self._blink_times if (current_time - t) <= max_gap_s
                    ]
                    self._blink_times.append(current_time)
                    if len(self._blink_times) >= 2:
                        if (current_time - self._last_double_blink) >= cooldown_s:
                            double_blink = True
                            self._last_double_blink = current_time
                        self._blink_times.clear()

            return self._eyes_closed, double_blink, round(ear, 3)
        except Exception as exc:
            logger.debug("double_blink detect error: %s", exc)
            return False, False, 0.30

    def close(self) -> None:
        if self._landmarker is not None:
            try:
                self._landmarker.close()
            except Exception:
                pass
            self._landmarker = None
