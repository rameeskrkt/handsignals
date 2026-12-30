"""Safe PyAutoGUI mouse controller with automatic button release."""

import threading
from typing import Tuple

from backend.utils.logging_utils import get_logger

logger = get_logger("airpilot.mouse")


class MouseController:
    """Executes mouse actions safely with PyAutoGUI fail-safe enabled."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._dragging = False
        self._pyautogui = None
        self.screen_width = 1920
        self.screen_height = 1080
        self._init_pyautogui()

    def _init_pyautogui(self) -> None:
        try:
            import pyautogui
            pyautogui.FAILSAFE = True
            pyautogui.PAUSE = 0.0
            size = pyautogui.size()
            self.screen_width = int(size.width)
            self.screen_height = int(size.height)
            self._pyautogui = pyautogui
            logger.info("Mouse controller ready (%dx%d, failsafe=True)", self.screen_width, self.screen_height)
        except Exception as exc:
            logger.warning("PyAutoGUI unavailable: %s", exc)
            self._pyautogui = None

    @property
    def available(self) -> bool:
        return self._pyautogui is not None

    @property
    def screen_size(self) -> Tuple[int, int]:
        return self.screen_width, self.screen_height

    @property
    def is_dragging(self) -> bool:
        return self._dragging

    def move_to(self, x: int, y: int) -> bool:
        if not self._pyautogui:
            return False
        cx = max(1, min(self.screen_width - 2, int(x)))
        cy = max(1, min(self.screen_height - 2, int(y)))
        with self._lock:
            try:
                self._pyautogui.moveTo(cx, cy, duration=0.0)
                return True
            except Exception as exc:
                logger.debug("move_to error: %s", exc)
                return False

    def left_click(self) -> bool:
        if not self._pyautogui:
            return False
        with self._lock:
            try:
                self._pyautogui.click(button="left")
                return True
            except Exception as exc:
                logger.debug("left_click error: %s", exc)
                return False

    def double_click(self) -> bool:
        if not self._pyautogui:
            return False
        with self._lock:
            try:
                self._pyautogui.doubleClick(button="left")
                return True
            except Exception as exc:
                logger.debug("double_click error: %s", exc)
                return False

    def right_click(self) -> bool:
        if not self._pyautogui:
            return False
        with self._lock:
            try:
                self._pyautogui.click(button="right")
                return True
            except Exception as exc:
                logger.debug("right_click error: %s", exc)
                return False

    def start_drag(self) -> bool:
        if not self._pyautogui:
            return False
        with self._lock:
            if self._dragging:
                return True
            try:
                self._pyautogui.mouseDown(button="left")
                self._dragging = True
                return True
            except Exception as exc:
                logger.debug("start_drag error: %s", exc)
                return False

    def release_drag(self) -> bool:
        if not self._pyautogui:
            self._dragging = False
            return False
        with self._lock:
            if not self._dragging:
                return True
            try:
                self._pyautogui.mouseUp(button="left")
                return True
            except Exception as exc:
                logger.debug("release_drag error: %s", exc)
                return False
            finally:
                self._dragging = False

    def scroll(self, clicks: int) -> bool:
        if not self._pyautogui or clicks == 0:
            return False
        with self._lock:
            try:
                self._pyautogui.scroll(int(clicks))
                return True
            except Exception as exc:
                logger.debug("scroll error: %s", exc)
                return False

    def release_all(self) -> None:
        """Always release any held mouse buttons safely."""
        if not self._pyautogui:
            self._dragging = False
            return
        with self._lock:
            for btn in ("left", "right", "middle"):
                try:
                    self._pyautogui.mouseUp(button=btn)
                except Exception:
                    pass
            self._dragging = False
