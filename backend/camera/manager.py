"""Single shared thread-safe OpenCV camera capture service."""

import threading
import time
from typing import Optional, Tuple

import cv2
import numpy as np

from backend.utils.logging_utils import get_logger

logger = get_logger("airpilot.camera")


class CameraManager:
    """Owns the single webcam handle and provides latest frames safely."""

    def __init__(self, camera_index: int = 0, width: int = 640, height: int = 480) -> None:
        self.camera_index = camera_index
        self.width = width
        self.height = height
        self._cap: Optional[cv2.VideoCapture] = None
        self._lock = threading.Lock()
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._latest_frame: Optional[np.ndarray] = None
        self._latest_jpeg: Optional[bytes] = None
        self._connected = False
        self._error: Optional[str] = None
        self._brightness: float = 0.0
        self._low_light: bool = False
        self._fps: float = 0.0
        self._frame_count: int = 0
        self._fps_timer: float = time.monotonic()

    @property
    def connected(self) -> bool:
        return self._connected

    @property
    def error(self) -> Optional[str]:
        return self._error

    @property
    def brightness(self) -> float:
        return round(self._brightness, 1)

    @property
    def low_light(self) -> bool:
        return self._low_light

    @property
    def fps(self) -> float:
        return round(self._fps, 1)

    def start(self) -> bool:
        with self._lock:
            if self._running:
                return self._connected
            self._running = True
            self._error = None
            self._thread = threading.Thread(target=self._capture_loop, daemon=True)
            self._thread.start()
        return True

    def stop(self) -> None:
        with self._lock:
            self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._release_capture()
        self._connected = False

    def switch_camera(self, new_index: int) -> None:
        if new_index == self.camera_index and self._connected:
            return
        self.camera_index = new_index
        self.stop()
        self.start()

    def _open_capture(self) -> Optional[cv2.VideoCapture]:
        try:
            # Prefer DirectShow on Windows for faster camera open/release
            cap = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW)
            if not cap or not cap.isOpened():
                if cap:
                    cap.release()
                cap = cv2.VideoCapture(self.camera_index)
            if not cap or not cap.isOpened():
                self._error = (
                    f"Unable to open webcam index {self.camera_index}. "
                    "Check camera permissions or close other apps using the camera."
                )
                return None
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            cap.set(cv2.CAP_PROP_FPS, 30)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            self._error = None
            return cap
        except Exception as exc:
            self._error = f"Camera initialization failed: {exc}"
            logger.warning(self._error)
            return None

    def _release_capture(self) -> None:
        if self._cap is not None:
            try:
                self._cap.release()
            except Exception:
                pass
            self._cap = None

    def _capture_loop(self) -> None:
        retry_delay = 1.5
        while self._running:
            if self._cap is None or not self._cap.isOpened():
                self._connected = False
                self._cap = self._open_capture()
                if self._cap is None:
                    time.sleep(retry_delay)
                    continue
                self._connected = True
                logger.info("Webcam %d connected (%dx%d)", self.camera_index, self.width, self.height)

            ret, frame = self._cap.read()
            if not ret or frame is None:
                self._connected = False
                self._error = "Lost frame from webcam. Reconnecting..."
                self._release_capture()
                time.sleep(0.5)
                continue

            # Measure ambient brightness for low-light warnings
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            mean_val = float(np.mean(gray))
            self._brightness = mean_val
            self._low_light = mean_val < 52.0

            with self._lock:
                self._latest_frame = frame

            self._frame_count += 1
            now = time.monotonic()
            elapsed = now - self._fps_timer
            if elapsed >= 0.5:
                self._fps = self._frame_count / elapsed
                self._frame_count = 0
                self._fps_timer = now

            time.sleep(0.005)

        self._release_capture()
        self._connected = False

    def get_frame(self) -> Tuple[Optional[np.ndarray], bool]:
        with self._lock:
            if self._latest_frame is None:
                return None, self._connected
            return self._latest_frame.copy(), self._connected

    def set_processed_jpeg(self, jpeg_bytes: bytes) -> None:
        with self._lock:
            self._latest_jpeg = jpeg_bytes

    def get_processed_jpeg(self) -> Optional[bytes]:
        with self._lock:
            return self._latest_jpeg

    def build_status_frame(self, message: str = "Camera Disconnected") -> bytes:
        """Render a clean diagnostic frame when no physical webcam is available."""
        canvas = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        canvas[:] = (16, 14, 24)
        # Subtle grid
        for x in range(0, self.width, 40):
            cv2.line(canvas, (x, 0), (x, self.height), (28, 26, 40), 1)
        for y in range(0, self.height, 40):
            cv2.line(canvas, (0, y), (self.width, y), (28, 26, 40), 1)

        cv2.circle(canvas, (self.width // 2, self.height // 2 - 28), 34, (60, 50, 90), 2)
        cv2.putText(
            canvas,
            message,
            (self.width // 2 - 125, self.height // 2 + 34),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (220, 225, 240),
            2,
            cv2.LINE_AA,
        )
        sub = self._error or "Connect a webcam and check Windows Camera Privacy settings."
        cv2.putText(
            canvas,
            sub[:66],
            (max(20, self.width // 2 - 245), self.height // 2 + 68),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.46,
            (130, 140, 165),
            1,
            cv2.LINE_AA,
        )
        ok, encoded = cv2.imencode(".jpg", canvas, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
        return encoded.tobytes() if ok else b""
