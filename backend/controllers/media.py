"""Media playback controller (play/pause, next/prev track, volume, mute)."""

from backend.controllers.keyboard import KeyboardController
from backend.controllers.volume import VolumeController


class MediaController:
    """Dispatches safe media playback and volume commands."""

    def __init__(self, keyboard: KeyboardController, volume: VolumeController) -> None:
        self.keyboard = keyboard
        self.volume = volume

    def play_pause(self) -> bool:
        return self.keyboard.press_key("playpause")

    def next_track(self) -> bool:
        return self.keyboard.press_key("nexttrack")

    def prev_track(self) -> bool:
        return self.keyboard.press_key("prevtrack")

    def mute_toggle(self) -> bool:
        return self.volume.toggle_mute()

    def volume_up(self) -> bool:
        return self.volume.volume_up()

    def volume_down(self) -> bool:
        return self.volume.volume_down()
