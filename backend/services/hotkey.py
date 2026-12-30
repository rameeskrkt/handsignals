"""Global Ctrl + Alt + Q emergency stop hotkey listener."""

from typing import Callable, Optional

from backend.utils.logging_utils import get_logger

logger = get_logger("airpilot.hotkey")


class EmergencyHotkeyListener:
    """Listens globally for Ctrl+Alt+Q and triggers the emergency stop callback."""

    def __init__(self, on_trigger: Callable[[], None]) -> None:
        self._on_trigger = on_trigger
        self._listener: Optional[object] = None
        self._active = False

    @property
    def active(self) -> bool:
        return self._active

    def start(self) -> bool:
        if self._active:
            return True
        try:
            from pynput import keyboard

            hotkeys = keyboard.GlobalHotKeys(
                {"<ctrl>+<alt>+q": self._handle_trigger}
            )
            hotkeys.daemon = True
            hotkeys.start()
            self._listener = hotkeys
            self._active = True
            logger.info("Global emergency stop hotkey registered: Ctrl+Alt+Q")
            return True
        except Exception as exc:
            logger.warning("Could not register global hotkey Ctrl+Alt+Q: %s", exc)
            self._active = False
            return False

    def _handle_trigger(self) -> None:
        logger.warning("EMERGENCY STOP triggered via Ctrl+Alt+Q!")
        try:
            self._on_trigger()
        except Exception as exc:
            logger.error("Emergency stop callback failed: %s", exc)

    def stop(self) -> None:
        if self._listener is not None:
            try:
                self._listener.stop()  # type: ignore[attr-defined]
            except Exception:
                pass
            self._listener = None
        self._active = False
