"""Safe keyboard shortcuts controller for presentation & media navigation."""

from backend.utils.logging_utils import get_logger

logger = get_logger("airpilot.keyboard")


class KeyboardController:
    """Sends allowlisted keyboard shortcuts safely via PyAutoGUI."""

    def __init__(self) -> None:
        self._pyautogui = None
        try:
            import pyautogui
            pyautogui.FAILSAFE = True
            self._pyautogui = pyautogui
        except Exception as exc:
            logger.warning("KeyboardController: PyAutoGUI unavailable (%s)", exc)

    def press_key(self, key: str) -> bool:
        if not self._pyautogui:
            return False
        allowed_keys = {
            "right",
            "left",
            "up",
            "down",
            "f5",
            "esc",
            "space",
            "playpause",
            "nexttrack",
            "prevtrack",
            "volumemute",
            "volumeup",
            "volumedown",
        }
        if key not in allowed_keys:
            logger.warning("Blocked non-allowlisted key: %s", key)
            return False
        try:
            self._pyautogui.press(key)
            return True
        except Exception as exc:
            logger.debug("press_key(%s) error: %s", key, exc)
            return False

    def next_slide(self) -> bool:
        return self.press_key("right")

    def prev_slide(self) -> bool:
        return self.press_key("left")

    def start_presentation(self) -> bool:
        return self.press_key("f5")

    def exit_presentation(self) -> bool:
        return self.press_key("esc")

    def release_all(self) -> None:
        if not self._pyautogui:
            return
        for key in ("ctrl", "alt", "shift"):
            try:
                self._pyautogui.keyUp(key)
            except Exception:
                pass
