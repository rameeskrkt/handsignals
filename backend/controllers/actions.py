"""Allowlisted safe system action dispatcher (no arbitrary shell execution)."""

import os
import shutil
import subprocess
import sys

from backend.controllers.keyboard import KeyboardController
from backend.controllers.media import MediaController
from backend.controllers.mouse import MouseController
from backend.utils.logging_utils import get_logger

logger = get_logger("airpilot.actions")


class ActionDispatcher:
    """Executes only predefined safe actions mapped from gestures or voice."""

    def __init__(
        self,
        mouse: MouseController,
        keyboard: KeyboardController,
        media: MediaController,
    ) -> None:
        self.mouse = mouse
        self.keyboard = keyboard
        self.media = media

    def _open_calculator(self) -> bool:
        try:
            if sys.platform == "win32":
                subprocess.Popen(["calc.exe"], close_fds=True)
                return True
            return False
        except Exception as exc:
            logger.warning("open_calculator failed: %s", exc)
            return False

    def _open_notepad(self) -> bool:
        try:
            if sys.platform == "win32":
                subprocess.Popen(["notepad.exe"], close_fds=True)
                return True
            return False
        except Exception as exc:
            logger.warning("open_notepad failed: %s", exc)
            return False

    def _open_chrome(self) -> bool:
        try:
            candidates = [
                shutil.which("chrome"),
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            ]
            for exe in candidates:
                if exe and os.path.exists(exe):
                    subprocess.Popen([exe], close_fds=True)
                    return True
            if sys.platform == "win32":
                os.startfile("https://www.google.com")
                return True
            return False
        except Exception as exc:
            logger.warning("open_chrome failed: %s", exc)
            return False

    def execute(self, action_id: str) -> bool:
        if not action_id or action_id == "none":
            return False

        dispatch_table = {
            "play_pause": self.media.play_pause,
            "mute_toggle": self.media.mute_toggle,
            "volume_up": self.media.volume_up,
            "volume_down": self.media.volume_down,
            "next_track": self.media.next_track,
            "prev_track": self.media.prev_track,
            "next_slide": self.keyboard.next_slide,
            "prev_slide": self.keyboard.prev_slide,
            "start_presentation": self.keyboard.start_presentation,
            "exit_presentation": self.keyboard.exit_presentation,
            "open_calculator": self._open_calculator,
            "open_notepad": self._open_notepad,
            "open_chrome": self._open_chrome,
            "left_click": self.mouse.left_click,
            "right_click": self.mouse.right_click,
            "double_click": self.mouse.double_click,
        }

        fn = dispatch_table.get(action_id)
        if fn is None:
            logger.warning("Rejected unknown action_id: %s", action_id)
            return False

        try:
            return bool(fn())
        except Exception as exc:
            logger.warning("Action '%s' failed: %s", action_id, exc)
            return False
