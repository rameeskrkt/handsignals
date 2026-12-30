"""Cursor smoothing and camera-to-screen coordinate mapping."""

from typing import Tuple


class CursorSmoother:
    """Applies active-region mapping, sensitivity scaling, and adaptive EMA smoothing."""

    def __init__(self, screen_width: int = 1920, screen_height: int = 1080) -> None:
        self.screen_width = max(1, screen_width)
        self.screen_height = max(1, screen_height)
        self._smooth_x: float = screen_width / 2.0
        self._smooth_y: float = screen_height / 2.0
        self._initialized: bool = False

    def reset(self) -> None:
        self._initialized = False

    def map_and_smooth(
        self,
        norm_x: float,
        norm_y: float,
        region_left: float = 0.14,
        region_right: float = 0.86,
        region_top: float = 0.14,
        region_bottom: float = 0.84,
        sensitivity: float = 1.35,
        smoothing: float = 0.45,
    ) -> Tuple[int, int]:
        # Clamp region bounds safely
        span_x = max(0.05, region_right - region_left)
        span_y = max(0.05, region_bottom - region_top)

        rx = (norm_x - region_left) / span_x
        ry = (norm_y - region_top) / span_y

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
            # Higher smoothing => smoother (slower) cursor; lower => snappier
            alpha = max(0.06, min(0.95, 1.0 - smoothing))
            # Subtle deadzone reduces micro-jitter when hand is steady
            dx = target_x - self._smooth_x
            dy = target_y - self._smooth_y
            dist = (dx * dx + dy * dy) ** 0.5
            if dist < 2.2:
                return int(round(self._smooth_x)), int(round(self._smooth_y))
            # Adaptive boost for fast flicks
            if dist > 120:
                alpha = min(0.92, alpha * 1.45)
            self._smooth_x += dx * alpha
            self._smooth_y += dy * alpha

        return (
            int(max(0, min(self.screen_width - 1, round(self._smooth_x)))),
            int(max(0, min(self.screen_height - 1, round(self._smooth_y)))),
        )
