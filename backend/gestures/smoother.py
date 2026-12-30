"""Butter-smooth adaptive cursor smoothing (multi-frame filter + deadzone + speed-adaptive EMA)."""

from collections import deque
from typing import Deque, Tuple


class CursorSmoother:
    """Eliminates MediaPipe landmark vibration while staying responsive for fast moves."""

    def __init__(self, screen_width: int = 1920, screen_height: int = 1080) -> None:
        self.screen_width = max(1, screen_width)
        self.screen_height = max(1, screen_height)
        self._smooth_x: float = screen_width / 2.0
        self._smooth_y: float = screen_height / 2.0
        self._initialized: bool = False
        self._raw_window: Deque[Tuple[float, float]] = deque(maxlen=4)

    def reset(self) -> None:
        self._initialized = False
        self._raw_window.clear()

    def map_and_smooth(
        self,
        norm_x: float,
        norm_y: float,
        region_left: float = 0.14,
        region_right: float = 0.86,
        region_top: float = 0.14,
        region_bottom: float = 0.84,
        sensitivity: float = 1.35,
        smoothing: float = 0.72,
    ) -> Tuple[int, int]:
        # Stage 1: short rolling average kills raw webcam landmark jitter
        self._raw_window.append((norm_x, norm_y))
        avg_x = sum(p[0] for p in self._raw_window) / len(self._raw_window)
        avg_y = sum(p[1] for p in self._raw_window) / len(self._raw_window)

        # Clamp region bounds safely
        span_x = max(0.05, region_right - region_left)
        span_y = max(0.05, region_bottom - region_top)

        rx = (avg_x - region_left) / span_x
        ry = (avg_y - region_top) / span_y

        # Apply sensitivity centered at 0.5
        rx = 0.5 + (rx - 0.5) * sensitivity
        ry = 0.5 + (ry - 0.5) * sensitivity

        rx = max(0.0, min(1.0, rx))
        ry = max(0.0, min(1.0, ry))

        target_x = rx * (self.screen_width - 1)
        target_y = ry * (self.screen_height - 1)

        if not self._initialized:
            self._smooth_x = target_x
            self._smooth_y = target_y
            self._initialized = True
        else:
            dx = target_x - self._smooth_x
            dy = target_y - self._smooth_y
            dist = (dx * dx + dy * dy) ** 0.5

            # Stage 2: Strong deadzone eliminates vibration when aiming steadily
            if dist < 6.5:
                return int(round(self._smooth_x)), int(round(self._smooth_y))

            # Speed-adaptive alpha (One-Euro-style):
            # Very smooth for tiny aiming adjustments, responsive for big sweeps
            base_alpha = max(0.06, min(0.55, 1.0 - smoothing))
            if dist < 28:
                alpha = base_alpha * 0.55
            elif dist < 90:
                t = (dist - 28.0) / 62.0
                alpha = base_alpha * (0.55 + t * 0.75)
            else:
                alpha = min(0.75, base_alpha * 1.55)

            self._smooth_x += dx * alpha
            self._smooth_y += dy * alpha

        return (
            int(max(0, min(self.screen_width - 1, round(self._smooth_x)))),
            int(max(0, min(self.screen_height - 1, round(self._smooth_y)))),
        )
