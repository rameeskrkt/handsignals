"""MediaPipe Hand Landmarker wrapper with skeleton visualization."""

from pathlib import Path
from typing import Any, List, Optional, Tuple
import time
import urllib.request

import cv2
import numpy as np

from backend.config import HAND_MODEL_PATH, HAND_MODEL_URL
from backend.utils.logging_utils import get_logger

logger = get_logger("airpilot.landmarks")

# Standard 21-landmark hand skeleton connections
HAND_CONNECTIONS: List[Tuple[int, int]] = [
    (0, 1), (1, 2), (2, 3), (3, 4),         # Thumb
    (0, 5), (5, 6), (6, 7), (7, 8),         # Index
    (5, 9), (9, 10), (10, 11), (11, 12),    # Middle
    (9, 13), (13, 14), (14, 15), (15, 16),  # Ring
    (13, 17), (0, 17), (17, 18), (18, 19), (19, 20),  # Pinky
]

FINGERTIP_IDS = {4, 8, 12, 16, 20}


def ensure_hand_model(model_path: Path = HAND_MODEL_PATH) -> bool:
    """Download the official MediaPipe Hand Landmarker task asset if missing."""
    model_path.parent.mkdir(parents=True, exist_ok=True)
    if model_path.exists() and model_path.stat().st_size > 100_000:
        return True
    try:
        logger.info("Downloading MediaPipe hand_landmarker.task model...")
        urllib.request.urlretrieve(HAND_MODEL_URL, str(model_path))
        logger.info("Saved hand_landmarker.task (%d bytes)", model_path.stat().st_size)
        return True
    except Exception as exc:
        logger.warning("Could not download hand_landmarker.task: %s", exc)
        return False


class HandTracker:
    """Detects 21 hand landmarks per frame using MediaPipe Hand Landmarker."""

    def __init__(self, model_path: Path = HAND_MODEL_PATH, max_hands: int = 1) -> None:
        self.model_path = Path(model_path)
        self.max_hands = max_hands
        self._landmarker: Any = None
        self._legacy_hands: Any = None
        self._mp: Any = None
        self._mode: str = "unavailable"
        self._last_timestamp_ms: int = 0
        self._error: Optional[str] = None
        self._init_backend()

    @property
    def ready(self) -> bool:
        return self._mode != "unavailable"

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def error(self) -> Optional[str]:
        return self._error

    def _init_backend(self) -> None:
        try:
            import mediapipe as mp
            self._mp = mp
        except Exception as exc:
            self._error = f"MediaPipe import failed: {exc}"
            logger.error(self._error)
            return

        # 1. Preferred: MediaPipe Tasks API (HandLandmarker)
        try:
            from mediapipe.tasks import python as mp_tasks
            from mediapipe.tasks.python import vision

            if self.model_path.exists() and self.model_path.stat().st_size > 100_000:
                options = vision.HandLandmarkerOptions(
                    base_options=mp_tasks.BaseOptions(
                        model_asset_path=str(self.model_path)
                    ),
                    running_mode=vision.RunningMode.VIDEO,
                    num_hands=self.max_hands,
                    min_hand_detection_confidence=0.5,
                    min_hand_presence_confidence=0.5,
                    min_tracking_confidence=0.5,
                )
                self._landmarker = vision.HandLandmarker.create_from_options(options)
                self._mode = "tasks"
                self._error = None
                logger.info("MediaPipe HandLandmarker (Tasks API) initialized.")
                return
            else:
                self._error = (
                    f"Model file missing at {self.model_path}. "
                    "Download hand_landmarker.task to enable real-time tracking."
                )
        except Exception as exc:
            self._error = f"Tasks API initialization failed: {exc}"
            logger.warning(self._error)

        # 2. Fallback: Legacy mp.solutions.hands (for older MediaPipe releases)
        try:
            if hasattr(self._mp, "solutions") and hasattr(self._mp.solutions, "hands"):
                self._legacy_hands = self._mp.solutions.hands.Hands(
                    static_image_mode=False,
                    max_num_hands=self.max_hands,
                    min_detection_confidence=0.5,
                    min_tracking_confidence=0.5,
                )
                self._mode = "legacy"
                self._error = None
                logger.info("MediaPipe legacy solutions.hands initialized.")
        except Exception as exc:
            self._error = f"Legacy Hands initialization failed: {exc}"
            logger.warning(self._error)

    def detect_all(
        self, frame_bgr: np.ndarray
    ) -> List[Tuple[List[Tuple[float, float, float]], float, str]]:
        """Return list of (landmarks, confidence, handedness) for up to max_hands."""
        if not self.ready:
            return []

        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        hands_out: List[Tuple[List[Tuple[float, float, float]], float, str]] = []

        if self._mode == "tasks" and self._landmarker is not None:
            try:
                mp_image = self._mp.Image(
                    image_format=self._mp.ImageFormat.SRGB, data=rgb
                )
                ts_ms = int(time.monotonic() * 1000)
                if ts_ms <= self._last_timestamp_ms:
                    ts_ms = self._last_timestamp_ms + 1
                self._last_timestamp_ms = ts_ms

                result = self._landmarker.detect_for_video(mp_image, ts_ms)
                if not result.hand_landmarks:
                    return []

                for idx, hlm in enumerate(result.hand_landmarks):
                    lm_list = [(float(p.x), float(p.y), float(p.z)) for p in hlm]
                    confidence = 0.85
                    handedness = "Unknown"
                    if result.handedness and idx < len(result.handedness) and result.handedness[idx]:
                        cat = result.handedness[idx][0]
                        confidence = float(getattr(cat, "score", 0.85))
                        handedness = str(getattr(cat, "category_name", "Unknown"))
                    hands_out.append((lm_list, confidence, handedness))
                return hands_out
            except Exception as exc:
                logger.debug("Tasks detect_all error: %s", exc)
                return []

        if self._mode == "legacy" and self._legacy_hands is not None:
            try:
                result = self._legacy_hands.process(rgb)
                if not result.multi_hand_landmarks:
                    return []
                for idx, hlm in enumerate(result.multi_hand_landmarks):
                    lm_list = [(float(p.x), float(p.y), float(p.z)) for p in hlm.landmark]
                    confidence = 0.85
                    handedness = "Unknown"
                    if result.multi_handedness and idx < len(result.multi_handedness):
                        cls = result.multi_handedness[idx].classification[0]
                        confidence = float(cls.score)
                        handedness = str(cls.label)
                    hands_out.append((lm_list, confidence, handedness))
                return hands_out
            except Exception as exc:
                logger.debug("Legacy detect_all error: %s", exc)
                return []

        return []

    def detect(
        self, frame_bgr: np.ndarray
    ) -> Tuple[Optional[List[Tuple[float, float, float]]], float, str]:
        """Return (landmarks, confidence, handedness) for the primary hand."""
        hands = self.detect_all(frame_bgr)
        if not hands:
            return None, 0.0, "Unknown"
        return hands[0]

    @staticmethod
    def draw_overlay(
        frame: np.ndarray,
        landmarks: Optional[List[Tuple[float, float, float]]],
        show_landmarks: bool = True,
        show_active_region: bool = True,
        region: Tuple[float, float, float, float] = (0.14, 0.86, 0.14, 0.84),
        gesture: str = "none",
        hold_progress: float = 0.0,
        low_light: bool = False,
    ) -> np.ndarray:
        """Draw active region box, 21-point hand skeleton, and minimal HUD."""
        h, w = frame.shape[:2]

        if show_active_region:
            left, right, top, bottom = region
            x1, y1 = int(left * w), int(top * h)
            x2, y2 = int(right * w), int(bottom * h)
            cv2.rectangle(frame, (x1, y1), (x2, y2), (245, 195, 34), 1)
            corner = 14
            color = (255, 225, 0)
            cv2.line(frame, (x1, y1), (x1 + corner, y1), color, 2)
            cv2.line(frame, (x1, y1), (x1, y1 + corner), color, 2)
            cv2.line(frame, (x2, y1), (x2 - corner, y1), color, 2)
            cv2.line(frame, (x2, y1), (x2, y1 + corner), color, 2)
            cv2.line(frame, (x1, y2), (x1 + corner, y2), color, 2)
            cv2.line(frame, (x1, y2), (x1, y2 - corner), color, 2)
            cv2.line(frame, (x2, y2), (x2 - corner, y2), color, 2)
            cv2.line(frame, (x2, y2), (x2, y2 - corner), color, 2)

        if show_landmarks and landmarks and len(landmarks) >= 21:
            pts = [(int(p[0] * w), int(p[1] * h)) for p in landmarks]
            # Connections (violet-cyan glow)
            for a, b in HAND_CONNECTIONS:
                cv2.line(frame, pts[a], pts[b], (235, 120, 150), 2, cv2.LINE_AA)
            # Landmarks
            for idx, (px, py) in enumerate(pts):
                if idx in FINGERTIP_IDS:
                    cv2.circle(frame, (px, py), 6, (255, 230, 0), -1, cv2.LINE_AA)
                    cv2.circle(frame, (px, py), 9, (255, 230, 0), 1, cv2.LINE_AA)
                else:
                    cv2.circle(frame, (px, py), 3, (235, 240, 255), -1, cv2.LINE_AA)

            # Hold progress ring on wrist
            if hold_progress > 0.05:
                wx, wy = pts[0]
                angle = int(360 * min(1.0, hold_progress))
                cv2.ellipse(
                    frame,
                    (wx, wy),
                    (24, 24),
                    -90,
                    0,
                    angle,
                    (255, 230, 0),
                    3,
                    cv2.LINE_AA,
                )

        if low_light:
            cv2.rectangle(frame, (10, h - 38), (235, h - 10), (20, 20, 50), -1)
            cv2.putText(
                frame,
                "LOW LIGHT DETECTED",
                (20, h - 19),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (60, 180, 255),
                1,
                cv2.LINE_AA,
            )

        if gesture and gesture != "none":
            label = gesture.replace("_", " ").upper()
            cv2.rectangle(frame, (10, 10), (16 + len(label) * 10, 38), (18, 16, 28), -1)
            cv2.putText(
                frame,
                label,
                (16, 29),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.52,
                (255, 230, 0),
                1,
                cv2.LINE_AA,
            )

        return frame

    def close(self) -> None:
        if self._landmarker is not None:
            try:
                self._landmarker.close()
            except Exception:
                pass
            self._landmarker = None
        if self._legacy_hands is not None:
            try:
                self._legacy_hands.close()
            except Exception:
                pass
            self._legacy_hands = None
