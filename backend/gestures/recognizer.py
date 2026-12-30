"""Pure-math 21-landmark hand gesture recognizer with state machine & cooldowns."""

from collections import deque
from dataclasses import dataclass, field
import math
import time
from typing import Deque, List, Optional, Tuple


# MediaPipe hand landmark indices
WRIST = 0
THUMB_CMC, THUMB_MCP, THUMB_IP, THUMB_TIP = 1, 2, 3, 4
INDEX_MCP, INDEX_PIP, INDEX_DIP, INDEX_TIP = 5, 6, 7, 8
MIDDLE_MCP, MIDDLE_PIP, MIDDLE_DIP, MIDDLE_TIP = 9, 10, 11, 12
RING_MCP, RING_PIP, RING_DIP, RING_TIP = 13, 14, 15, 16
PINKY_MCP, PINKY_PIP, PINKY_DIP, PINKY_TIP = 17, 18, 19, 20

Landmark = Tuple[float, float, float]


def _dist(a: Landmark, b: Landmark) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


@dataclass
class GestureResult:
    """Structured output of a single recognition tick."""

    gesture: str = "none"
    event: Optional[str] = None  # One-shot event: click, double_click, swipe_left, etc.
    confidence: float = 0.0
    hand_present: bool = False
    handedness: str = "Unknown"
    pointer: Optional[Tuple[float, float]] = None
    is_dragging: bool = False
    scroll_delta: int = 0
    pinch_distance: float = 1.0
    hold_progress: float = 0.0
    finger_states: List[bool] = field(default_factory=lambda: [False] * 5)


class GestureRecognizer:
    """Recognizes hand gestures from 21 normalized landmarks using a state machine."""

    def __init__(self) -> None:
        self._pinch_index_active = False
        self._pinch_middle_active = False
        self._pinch_start_time = 0.0
        self._last_pinch_release_time = 0.0
        self._dragging = False
        self._drag_origin: Optional[Tuple[float, float]] = None

        self._last_action_times: dict[str, float] = {}
        self._hold_gesture: Optional[str] = None
        self._hold_start_time: float = 0.0
        self._hold_fired: bool = False

        self._scroll_prev_y: Optional[float] = None
        self._wrist_history: Deque[Tuple[float, float]] = deque(maxlen=14)
        self._last_swipe_time: float = 0.0
        self._last_pinch_activity_time: float = 0.0
        self._thumb_streak: int = 0
        self._thumb_dir: Optional[str] = None

        self._state = "IDLE"

    def reset(self) -> GestureResult:
        """Reset transient state when tracking is lost so buttons are never stuck."""
        was_dragging = self._dragging
        self._pinch_index_active = False
        self._pinch_middle_active = False
        self._dragging = False
        self._drag_origin = None
        self._scroll_prev_y = None
        self._wrist_history.clear()
        self._hold_gesture = None
        self._hold_start_time = 0.0
        self._hold_fired = False
        self._thumb_streak = 0
        self._thumb_dir = None
        self._state = "IDLE"
        return GestureResult(
            gesture="none",
            event="release_drag" if was_dragging else None,
            hand_present=False,
            is_dragging=False,
        )

    def _cooldown_ok(self, key: str, now: float, cooldown_s: float) -> bool:
        last = self._last_action_times.get(key, 0.0)
        if now - last >= cooldown_s:
            self._last_action_times[key] = now
            return True
        return False

    @staticmethod
    def compute_hand_scale(lm: List[Landmark]) -> float:
        """Reference length from wrist to middle MCP for distance normalization."""
        scale = _dist(lm[WRIST], lm[MIDDLE_MCP])
        palm_w = _dist(lm[INDEX_MCP], lm[PINKY_MCP])
        return max(0.06, (scale + palm_w) * 0.5)

    @staticmethod
    def get_finger_states(lm: List[Landmark], hand_scale: float) -> List[bool]:
        """Return [thumb, index, middle, ring, pinky] extended booleans."""
        # Thumb: tip farther from pinky MCP than IP joint by a small margin
        thumb_ext = _dist(lm[THUMB_TIP], lm[PINKY_MCP]) > _dist(lm[THUMB_IP], lm[PINKY_MCP]) + 0.16 * hand_scale
        # Other fingers: tip noticeably above PIP joint (lower y) AND farther from wrist
        def _is_ext(tip: int, pip: int, mcp: int) -> bool:
            tip_wrist = _dist(lm[tip], lm[WRIST])
            pip_wrist = _dist(lm[pip], lm[WRIST])
            return (lm[tip][1] < lm[pip][1] - 0.06 * hand_scale) or (
                tip_wrist > pip_wrist + 0.25 * hand_scale and tip_wrist > _dist(lm[mcp], lm[WRIST]) + 0.3 * hand_scale
            )

        return [
            thumb_ext,
            _is_ext(INDEX_TIP, INDEX_PIP, INDEX_MCP),
            _is_ext(MIDDLE_TIP, MIDDLE_PIP, MIDDLE_MCP),
            _is_ext(RING_TIP, RING_PIP, RING_MCP),
            _is_ext(PINKY_TIP, PINKY_PIP, PINKY_MCP),
        ]

    def _classify_static(
        self, lm: List[Landmark], fingers: List[bool], hand_scale: float
    ) -> str:
        thumb, index, middle, ring, pinky = fingers
        count_non_thumb = sum([index, middle, ring, pinky])

        # Thumbs up / down: only thumb extended and clearly vertical
        if thumb and count_non_thumb == 0:
            dy = lm[THUMB_TIP][1] - lm[THUMB_MCP][1]
            if dy < -0.38 * hand_scale:
                return "thumbs_up"
            if dy > 0.38 * hand_scale:
                return "thumbs_down"

        # Closed fist: no fingers extended
        if count_non_thumb == 0 and not thumb:
            return "closed_fist"

        # Open palm: all 5 fingers extended
        if thumb and count_non_thumb == 4:
            return "open_palm"

        # Four fingers raised (thumb tucked)
        if not thumb and count_non_thumb == 4:
            return "four_fingers"

        # Three fingers raised (index, middle, ring)
        if index and middle and ring and not pinky:
            return "three_fingers"

        # Two fingers raised (index + middle)
        if index and middle and not ring and not pinky:
            return "two_fingers"

        # Index pointing
        if index and not middle and not ring and not pinky:
            return "index_move"

        if count_non_thumb == 0:
            return "closed_fist"

        return "none"

    def _detect_swipe(self, wrist_x: float, now: float, cooldown_s: float) -> Optional[str]:
        self._wrist_history.append((now, wrist_x))
        if len(self._wrist_history) < 5:
            return None
        if now - self._last_swipe_time < max(cooldown_s, 0.75):
            return None

        t0, x0 = self._wrist_history[0]
        t1, x1 = self._wrist_history[-1]
        dt = t1 - t0
        if dt < 0.08 or dt > 0.65:
            return None

        dx = x1 - x0
        if abs(dx) >= 0.22:
            self._last_swipe_time = now
            self._wrist_history.clear()
            return "swipe_right" if dx > 0 else "swipe_left"
        return None

    def process(
        self,
        landmarks: Optional[List[Landmark]],
        confidence: float = 0.0,
        handedness: str = "Unknown",
        mode: str = "mouse",
        pinch_threshold: float = 0.36,
        cooldown_ms: int = 550,
        hold_duration_ms: int = 1000,
        scroll_speed: int = 40,
        confidence_threshold: float = 0.65,
        now: Optional[float] = None,
    ) -> GestureResult:
        current_time = time.monotonic() if now is None else now

        if not landmarks or len(landmarks) < 21 or confidence < confidence_threshold:
            return self.reset()

        hand_scale = self.compute_hand_scale(landmarks)
        fingers = self.get_finger_states(landmarks, hand_scale)
        pinch_idx_dist = _dist(landmarks[THUMB_TIP], landmarks[INDEX_TIP]) / hand_scale
        pinch_mid_dist = _dist(landmarks[THUMB_TIP], landmarks[MIDDLE_TIP]) / hand_scale
        pointer = (landmarks[INDEX_TIP][0], landmarks[INDEX_TIP][1])

        cooldown_s = max(0.15, cooldown_ms / 1000.0)
        hold_s = max(0.3, hold_duration_ms / 1000.0)
        hysteresis_release = pinch_threshold + 0.11

        result = GestureResult(
            gesture="none",
            event=None,
            confidence=confidence,
            hand_present=True,
            handedness=handedness,
            pointer=pointer,
            is_dragging=self._dragging,
            pinch_distance=round(pinch_idx_dist, 3),
            finger_states=fingers,
        )

        # 1. Detect pinch gestures (index = left/double/drag, middle = right)
        # In Dual-Hand / Mouse mode, thumb+index touching MUST trigger pinch from ANY hand angle.
        # Compute 3D-aware distance so turning the hand sideways stays accurate.
        def _dist3(a: Landmark, b: Landmark) -> float:
            return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + ((a[2] - b[2]) * 0.6) ** 2)

        pinch_idx_3d = _dist3(landmarks[THUMB_TIP], landmarks[INDEX_TIP]) / hand_scale
        pinch_mid_3d = _dist3(landmarks[THUMB_TIP], landmarks[MIDDLE_TIP]) / hand_scale

        # Prevent a tight closed fist in Media/Presentation modes from triggering right click
        is_media_like = mode in ("media", "presentation")
        allow_pinch = (not is_media_like) and (
            any(fingers[1:]) or pinch_idx_3d < 0.36 or self._pinch_index_active or self._pinch_middle_active
        )
        is_idx_raw = allow_pinch and (
            pinch_idx_3d < pinch_threshold
            if not self._pinch_index_active
            else pinch_idx_3d < hysteresis_release
        )
        is_mid_raw = allow_pinch and (
            pinch_mid_3d < pinch_threshold
            if not self._pinch_middle_active
            else pinch_mid_3d < hysteresis_release
        )

        # Resolve tie when middle finger curls close during an index pinch:
        # pick whichever fingertip is actually closer to the thumb tip!
        if is_idx_raw and is_mid_raw:
            is_idx_pinch = pinch_idx_3d <= pinch_mid_3d
            is_mid_pinch = not is_idx_pinch
        else:
            is_idx_pinch = is_idx_raw
            is_mid_pinch = is_mid_raw

        # Handle ongoing / starting index pinch state machine
        if is_idx_pinch:
            self._last_pinch_activity_time = current_time
            self._thumb_streak = 0
            self._thumb_dir = None
            if not self._pinch_index_active:
                self._pinch_index_active = True
                self._pinch_start_time = current_time
                self._drag_origin = pointer
                self._state = "PINCHING"
                result.gesture = "pinch_index"
            else:
                held = current_time - self._pinch_start_time
                moved = (
                    _dist((*pointer, 0.0), (*self._drag_origin, 0.0))
                    if self._drag_origin
                    else 0.0
                )
                if not self._dragging and (held >= 0.65 or moved >= 0.08):
                    self._dragging = True
                    result.event = "start_drag"
                    result.gesture = "drag_hold"
                    result.is_dragging = True
                    self._state = "DRAGGING"
                elif self._dragging:
                    result.gesture = "drag_hold"
                    result.is_dragging = True
                else:
                    result.gesture = "pinch_index"
            self._scroll_prev_y = None
            return result

        # Index pinch just released
        if self._pinch_index_active and not is_idx_pinch:
            self._pinch_index_active = False
            if self._dragging:
                self._dragging = False
                self._drag_origin = None
                self._state = "IDLE"
                result.event = "release_drag"
                result.gesture = "drag_release"
                result.is_dragging = False
                return result
            else:
                # Quick tap: double pinch vs single left click
                if (current_time - self._last_pinch_release_time) <= 0.45:
                    self._last_pinch_release_time = 0.0
                    result.gesture = "double_pinch"
                    result.event = "double_click"
                else:
                    self._last_pinch_release_time = current_time
                    result.gesture = "pinch_index"
                    result.event = "left_click"
                self._state = "IDLE"
                return result

        # Handle middle-finger pinch -> right click
        if is_mid_pinch and not is_idx_pinch:
            if not self._pinch_middle_active:
                self._pinch_middle_active = True
                if self._cooldown_ok("right_click", current_time, cooldown_s):
                    result.gesture = "pinch_middle"
                    result.event = "right_click"
                    return result
            result.gesture = "pinch_middle"
            return result
        else:
            self._pinch_middle_active = False

        # 2. Classify static posture
        static = self._classify_static(landmarks, fingers, hand_scale)

        # 3. Scrolling with two fingers raised:
        #    - Moving fingers up/down anywhere scrolls immediately in that direction
        #    - Holding 2 fingers in upper zone (y < 0.36) -> continuous auto-scroll UP
        #    - Holding 2 fingers in lower zone (y > 0.64) -> continuous auto-scroll DOWN
        if static == "two_fingers":
            mid_y = (landmarks[INDEX_TIP][1] + landmarks[MIDDLE_TIP][1]) * 0.5
            if self._scroll_prev_y is not None:
                dy = mid_y - self._scroll_prev_y
                if abs(dy) > 0.012:
                    magnitude = int(max(18, abs(dy) * scroll_speed * 32))
                    if dy < 0:
                        result.gesture = "two_fingers_up"
                        result.event = "scroll_up"
                        result.scroll_delta = magnitude
                    else:
                        result.gesture = "two_fingers_down"
                        result.event = "scroll_down"
                        result.scroll_delta = -magnitude
                    self._scroll_prev_y = mid_y
                    return result

            # Continuous auto-scroll when held steady in top or bottom zone
            if mid_y < 0.36:
                strength = min(1.0, (0.36 - mid_y) / 0.25)
                mag = int(max(35, scroll_speed * (1.2 + strength * 2.8)))
                result.gesture = "two_fingers_up"
                result.event = "scroll_up"
                result.scroll_delta = mag
            elif mid_y > 0.64:
                strength = min(1.0, (mid_y - 0.64) / 0.25)
                mag = int(max(35, scroll_speed * (1.2 + strength * 2.8)))
                result.gesture = "two_fingers_down"
                result.event = "scroll_down"
                result.scroll_delta = -mag
            else:
                result.gesture = "two_fingers"

            self._scroll_prev_y = mid_y
            return result
        else:
            self._scroll_prev_y = None

        # 4. Swipe detection (used in media, presentation, custom, practice modes)
        if mode in ("media", "presentation", "custom", "practice") and static in (
            "open_palm",
            "four_fingers",
            "three_fingers",
            "index_move",
        ):
            swipe = self._detect_swipe(landmarks[WRIST][0], current_time, cooldown_s)
            if swipe:
                result.gesture = swipe
                result.event = swipe
                self._hold_gesture = None
                self._hold_fired = False
                return result
        else:
            self._wrist_history.append((current_time, landmarks[WRIST][0]))

        # 5. Hold-to-confirm gestures (open_palm, closed_fist -> 1 second hold)
        if static in ("open_palm", "closed_fist"):
            if self._hold_gesture != static:
                self._hold_gesture = static
                self._hold_start_time = current_time
                self._hold_fired = False
                result.gesture = static
                result.hold_progress = 0.0
            else:
                elapsed = current_time - self._hold_start_time
                result.gesture = static
                result.hold_progress = min(1.0, elapsed / hold_s)
                if elapsed >= hold_s and not self._hold_fired:
                    if self._cooldown_ok(static, current_time, cooldown_s):
                        self._hold_fired = True
                        result.event = static
            return result
        else:
            self._hold_gesture = None
            self._hold_start_time = 0.0
            self._hold_fired = False

        # 6. Instant discrete gestures with cooldown
        # Anti-clash rule: NEVER fire thumbs_up/down (volume) when thumb is close to index/middle
        # OR right after a pinch, and require 3 consecutive steady frames!
        result.gesture = static
        if static in ("thumbs_up", "thumbs_down"):
            thumb_clear_of_fingers = pinch_idx_dist > 0.65 and pinch_mid_dist > 0.65
            past_pinch_guard = (current_time - self._last_pinch_activity_time) > 0.35
            if thumb_clear_of_fingers and past_pinch_guard:
                if self._thumb_dir == static:
                    self._thumb_streak += 1
                else:
                    self._thumb_dir = static
                    self._thumb_streak = 1
                if self._thumb_streak >= 3:
                    vol_cd = min(cooldown_s, 0.11)
                    if self._cooldown_ok(static, current_time, vol_cd):
                        result.event = static
            else:
                self._thumb_streak = 0
                self._thumb_dir = None
        elif static in ("three_fingers", "four_fingers"):
            self._thumb_streak = 0
            self._thumb_dir = None
            if self._cooldown_ok(static, current_time, cooldown_s):
                result.event = static
        elif static == "index_move":
            self._thumb_streak = 0
            self._thumb_dir = None
            result.event = "move"
        else:
            self._thumb_streak = 0
            self._thumb_dir = None

        return result
