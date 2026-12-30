"""Local-only Owner Face Lock using OpenCV YuNet + SFace ONNX models.

Stores only a 128-D numerical embedding vector in SQLite — never stores user photos.
"""

import time
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from backend.config import SFACE_MODEL_PATH, YUNET_MODEL_PATH
from backend.utils.logging_utils import get_logger

logger = get_logger("airpilot.face_lock")


class FaceLockService:
    """Verifies the owner's face locally so only the registered user can control the PC."""

    def __init__(self, owner_embedding: Optional[List[float]] = None) -> None:
        self._detector = None
        self._recognizer = None
        self._available = False
        self._error: Optional[str] = None
        self._owner_embedding: Optional[np.ndarray] = None
        self._owner_label: str = "Owner"
        self._enrolled_at: Optional[str] = None

        # Live verification cache (checked every ~0.6s to keep hand tracking ~30 FPS)
        self._last_check_time: float = 0.0
        self._check_interval_s: float = 0.6
        self._verified: bool = False
        self._face_present: bool = False
        self._last_score: float = 0.0
        self._last_bbox: Optional[Tuple[int, int, int, int]] = None
        self._state_label: str = "not_enrolled"

        if owner_embedding:
            self.set_owner_embedding(owner_embedding)
        self._init_models()

    def _init_models(self) -> None:
        if not YUNET_MODEL_PATH.exists() or not SFACE_MODEL_PATH.exists():
            self._available = False
            self._error = "YuNet or SFace ONNX model missing in backend/models/."
            return
        try:
            self._detector = cv2.FaceDetectorYN.create(
                str(YUNET_MODEL_PATH),
                "",
                (320, 320),
                score_threshold=0.75,
                nms_threshold=0.3,
                top_k=5,
            )
            self._recognizer = cv2.FaceRecognizerSF.create(
                str(SFACE_MODEL_PATH),
                "",
            )
            self._available = True
            self._error = None
            logger.info("FaceLockService initialized (OpenCV YuNet + SFace).")
        except Exception as exc:
            self._available = False
            self._error = f"FaceLock init failed: {exc}"
            logger.warning(self._error)

    @property
    def available(self) -> bool:
        return self._available

    @property
    def enrolled(self) -> bool:
        return self._owner_embedding is not None

    @property
    def verified(self) -> bool:
        return self._verified

    @property
    def last_bbox(self) -> Optional[Tuple[int, int, int, int]]:
        return self._last_bbox

    def set_owner_embedding(
        self,
        embedding: Optional[List[float]],
        label: str = "Owner",
        updated_at: Optional[str] = None,
    ) -> None:
        if embedding and len(embedding) > 0:
            self._owner_embedding = np.array(embedding, dtype=np.float32).reshape(1, -1)
            self._owner_label = label
            self._enrolled_at = updated_at
            self._state_label = "checking"
            self._last_check_time = 0.0
        else:
            self._owner_embedding = None
            self._enrolled_at = None
            self._verified = False
            self._face_present = False
            self._last_score = 0.0
            self._last_bbox = None
            self._state_label = "not_enrolled"

    def _extract_primary_face(
        self, frame_bgr: np.ndarray
    ) -> Tuple[Optional[np.ndarray], Optional[Tuple[int, int, int, int]], Optional[np.ndarray]]:
        if not self._available or self._detector is None or self._recognizer is None:
            return None, None, None
        h, w = frame_bgr.shape[:2]
        self._detector.setInputSize((w, h))
        _, faces = self._detector.detect(frame_bgr)
        if faces is None or len(faces) == 0:
            return None, None, None

        # Choose largest face (closest to webcam)
        best = max(faces, key=lambda f: float(f[2]) * float(f[3]))
        x, y, bw, bh = int(best[0]), int(best[1]), int(best[2]), int(best[3])
        bbox = (max(0, x), max(0, y), max(1, bw), max(1, bh))
        aligned = self._recognizer.alignCrop(frame_bgr, best)
        feature = self._recognizer.feature(aligned)
        return feature, bbox, best

    def enroll_from_frame(self, frame_bgr: np.ndarray) -> Tuple[Optional[List[float]], str]:
        """Extract owner's 128-D face embedding from a single clear webcam frame."""
        if not self._available:
            return None, self._error or "Face recognition models not available."
        feature, _, _ = self._extract_primary_face(frame_bgr)
        if feature is None:
            return None, "No face detected. Look directly at the webcam in good lighting and try again."
        vec = [float(v) for v in feature.flatten().tolist()]
        return vec, "Owner face registered successfully."

    def check_frame(
        self,
        frame_bgr: np.ndarray,
        enabled: bool,
        threshold: float = 0.363,
        now: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Verify whether the current frame contains the enrolled owner face.

        Uses cached result between intervals (~0.6s) to keep hand tracking fast.
        """
        if not enabled:
            self._state_label = "disabled"
            self._verified = True
            self._last_bbox = None
            return self.get_status(enabled=False)

        if self._owner_embedding is None:
            self._state_label = "not_enrolled"
            self._verified = False
            self._last_bbox = None
            return self.get_status(enabled=True)

        if not self._available:
            self._state_label = "unavailable"
            self._verified = False
            return self.get_status(enabled=True)

        current_time = time.monotonic() if now is None else now
        if (current_time - self._last_check_time) < self._check_interval_s:
            return self.get_status(enabled=True)

        self._last_check_time = current_time
        try:
            feature, bbox, _ = self._extract_primary_face(frame_bgr)
            if feature is None:
                self._face_present = False
                self._verified = False
                self._last_score = 0.0
                self._last_bbox = None
                self._state_label = "no_face"
            else:
                self._face_present = True
                self._last_bbox = bbox
                # Cosine similarity (SFace standard threshold >= 0.363)
                score = float(
                    self._recognizer.match(
                        self._owner_embedding,
                        feature,
                        cv2.FaceRecognizerSF_FR_COSINE,
                    )
                )
                self._last_score = score
                if score >= threshold:
                    self._verified = True
                    self._state_label = "verified"
                else:
                    self._verified = False
                    self._state_label = "unknown_face"
        except Exception as exc:
            logger.debug("FaceLock check error: %s", exc)
            self._verified = False
            self._state_label = "error"

        return self.get_status(enabled=True)

    def get_status(self, enabled: bool = False) -> Dict[str, Any]:
        return {
            "enabled": enabled,
            "available": self._available,
            "enrolled": self.enrolled,
            "label": self._owner_label,
            "enrolled_at": self._enrolled_at,
            "verified": self._verified if (enabled and self.enrolled) else (not enabled),
            "face_present": self._face_present,
            "score": round(self._last_score, 3),
            "state": self._state_label,
            "error": self._error,
        }
