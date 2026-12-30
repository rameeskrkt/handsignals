"""Windows audio volume control via Pycaw with keyboard fallback."""

import sys
from typing import Optional

from backend.utils.logging_utils import get_logger

logger = get_logger("airpilot.volume")


class VolumeController:
    """Adjusts Windows master audio volume using Pycaw."""

    def __init__(self) -> None:
        self._endpoint = None
        self._use_pycaw = False
        if sys.platform == "win32":
            self._init_pycaw()

    def _init_pycaw(self) -> None:
        try:
            from ctypes import cast, POINTER
            from comtypes import CLSCTX_ALL
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

            devices = AudioUtilities.GetSpeakers()
            if hasattr(devices, "EndpointVolume"):
                self._endpoint = devices.EndpointVolume
            else:
                interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                self._endpoint = cast(interface, POINTER(IAudioEndpointVolume))
            self._use_pycaw = True
            logger.info("Pycaw Windows volume control initialized.")
        except Exception as exc:
            logger.info("Pycaw unavailable, falling back to media keys: %s", exc)
            self._use_pycaw = False

    def get_level(self) -> Optional[float]:
        if not self._use_pycaw or not self._endpoint:
            return None
        try:
            return round(float(self._endpoint.GetMasterVolumeLevelScalar()), 2)
        except Exception:
            return None

    def change_volume(self, delta: float = 0.20) -> bool:
        if self._use_pycaw and self._endpoint:
            try:
                current = float(self._endpoint.GetMasterVolumeLevelScalar())
                updated = max(0.0, min(1.0, current + delta))
                self._endpoint.SetMasterVolumeLevelScalar(updated, None)
                return True
            except Exception as exc:
                logger.debug("Pycaw change_volume failed: %s", exc)
        # Fallback: press Windows volume key multiple times for fast 2x response
        try:
            import pyautogui
            key = "volumeup" if delta > 0 else "volumedown"
            for _ in range(6):
                pyautogui.press(key)
            return True
        except Exception:
            return False

    def volume_up(self) -> bool:
        return self.change_volume(+0.20)

    def volume_down(self) -> bool:
        return self.change_volume(-0.20)

    def toggle_mute(self) -> bool:
        if self._use_pycaw and self._endpoint:
            try:
                is_muted = bool(self._endpoint.GetMute())
                self._endpoint.SetMute(0 if is_muted else 1, None)
                return True
            except Exception as exc:
                logger.debug("Pycaw toggle_mute failed: %s", exc)
        try:
            import pyautogui
            pyautogui.press("volumemute")
            return True
        except Exception:
            return False
