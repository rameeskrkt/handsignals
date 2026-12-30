"""Optional offline voice control module using Vosk (disabled by default)."""

from typing import Callable, Dict, Optional

from backend.utils.logging_utils import get_logger

logger = get_logger("airpilot.voice_control")

VOICE_COMMAND_MAP: Dict[str, str] = {
    "open calculator": "open_calculator",
    "open notepad": "open_notepad",
    "open chrome": "open_chrome",
    "increase volume": "volume_up",
    "volume up": "volume_up",
    "decrease volume": "volume_down",
    "volume down": "volume_down",
    "play music": "play_pause",
    "pause music": "play_pause",
    "mute": "mute_toggle",
    "stop gesture control": "stop_control",
}


class VoiceControlModule:
    """Offline voice control powered by Vosk when installed and configured.

    Disabled by default and fails gracefully if optional dependencies are missing.
    """

    def __init__(self, on_command: Optional[Callable[[str], None]] = None) -> None:
        self.enabled = False
        self._available = False
        self._status_message = "Disabled (optional module)"
        self._on_command = on_command
        self._check_availability()

    def _check_availability(self) -> None:
        try:
            import vosk  # noqa: F401
            self._available = True
        except ImportError:
            self._available = False

    @property
    def status(self) -> dict:
        return {
            "enabled": self.enabled,
            "available": self._available,
            "message": self._status_message,
            "supported_commands": list(VOICE_COMMAND_MAP.keys()),
        }

    def set_enabled(self, enabled: bool) -> dict:
        if not enabled:
            self.enabled = False
            self._status_message = "Disabled (optional module)"
            return self.status

        if not self._available:
            self.enabled = False
            self._status_message = (
                "Vosk offline speech library is not installed. "
                "Install 'vosk' and 'sounddevice' plus a Vosk English model to enable."
            )
            logger.info(self._status_message)
            return self.status

        self.enabled = True
        self._status_message = "Ready (requires local Vosk acoustic model directory)"
        return self.status

    def stop(self) -> None:
        self.enabled = False
