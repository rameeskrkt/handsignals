"""Unit tests for GestureRecognizer and CursorSmoother using synthetic 21-point hands."""

from typing import List, Tuple

from backend.gestures.recognizer import (
    GestureRecognizer,
    INDEX_DIP, INDEX_MCP, INDEX_PIP, INDEX_TIP,
    MIDDLE_DIP, MIDDLE_MCP, MIDDLE_PIP, MIDDLE_TIP,
    PINKY_DIP, PINKY_MCP, PINKY_PIP, PINKY_TIP,
    RING_DIP, RING_MCP, RING_PIP, RING_TIP,
    THUMB_CMC, THUMB_IP, THUMB_MCP, THUMB_TIP,
    WRIST,
)
from backend.gestures.smoother import CursorSmoother

Landmark = Tuple[float, float, float]


def make_hand(
    thumb_ext: bool = False,
    index_ext: bool = False,
    middle_ext: bool = False,
    ring_ext: bool = False,
    pinky_ext: bool = False,
    wrist_x: float = 0.5,
    wrist_y: float = 0.72,
    thumb_dir: str = "side",  # "side", "up", "down"
) -> List[Landmark]:
    """Generate a realistic synthetic 21-landmark hand."""
    lm: List[Landmark] = [(wrist_x, wrist_y, 0.0)] * 21
    lm[WRIST] = (wrist_x, wrist_y, 0.0)

    # MCP row
    lm[INDEX_MCP] = (wrist_x - 0.06, wrist_y - 0.16, 0.0)
    lm[MIDDLE_MCP] = (wrist_x - 0.01, wrist_y - 0.17, 0.0)
    lm[RING_MCP] = (wrist_x + 0.04, wrist_y - 0.16, 0.0)
    lm[PINKY_MCP] = (wrist_x + 0.09, wrist_y - 0.14, 0.0)

    # Thumb
    lm[THUMB_CMC] = (wrist_x - 0.06, wrist_y - 0.05, 0.0)
    lm[THUMB_MCP] = (wrist_x - 0.11, wrist_y - 0.10, 0.0)
    if thumb_dir == "up" and thumb_ext:
        lm[THUMB_IP] = (wrist_x - 0.11, wrist_y - 0.18, 0.0)
        lm[THUMB_TIP] = (wrist_x - 0.11, wrist_y - 0.28, 0.0)
    elif thumb_dir == "down" and thumb_ext:
        lm[THUMB_IP] = (wrist_x - 0.11, wrist_y - 0.02, 0.0)
        lm[THUMB_TIP] = (wrist_x - 0.11, wrist_y + 0.08, 0.0)
    elif thumb_ext:
        lm[THUMB_IP] = (wrist_x - 0.16, wrist_y - 0.13, 0.0)
        lm[THUMB_TIP] = (wrist_x - 0.23, wrist_y - 0.17, 0.0)
    else:
        lm[THUMB_IP] = (wrist_x - 0.04, wrist_y - 0.12, 0.0)
        lm[THUMB_TIP] = (wrist_x + 0.01, wrist_y - 0.13, 0.0)

    def _set_finger(mcp: int, pip: int, dip: int, tip: int, extended: bool) -> None:
        mx, my, _ = lm[mcp]
        if extended:
            lm[pip] = (mx, my - 0.08, 0.0)
            lm[dip] = (mx, my - 0.14, 0.0)
            lm[tip] = (mx, my - 0.20, 0.0)
        else:
            lm[pip] = (mx, my - 0.04, 0.0)
            lm[dip] = (mx, my + 0.01, 0.0)
            lm[tip] = (mx, my + 0.04, 0.0)

    _set_finger(INDEX_MCP, INDEX_PIP, INDEX_DIP, INDEX_TIP, index_ext)
    _set_finger(MIDDLE_MCP, MIDDLE_PIP, MIDDLE_DIP, MIDDLE_TIP, middle_ext)
    _set_finger(RING_MCP, RING_PIP, RING_DIP, RING_TIP, ring_ext)
    _set_finger(PINKY_MCP, PINKY_PIP, PINKY_DIP, PINKY_TIP, pinky_ext)
    return lm


def test_open_palm_hold_triggers_after_one_second():
    rec = GestureRecognizer()
    palm = make_hand(True, True, True, True, True)

    r1 = rec.process(palm, confidence=0.9, mode="media", hold_duration_ms=1000, now=1.0)
    assert r1.gesture == "open_palm"
    assert r1.event is None

    r2 = rec.process(palm, confidence=0.9, mode="media", hold_duration_ms=1000, now=1.5)
    assert r2.event is None
    assert r2.hold_progress >= 0.45

    r3 = rec.process(palm, confidence=0.9, mode="media", hold_duration_ms=1000, now=2.05)
    assert r3.gesture == "open_palm"
    assert r3.event == "open_palm"

    # Holding longer should NOT spam repeated events
    r4 = rec.process(palm, confidence=0.9, mode="media", hold_duration_ms=1000, now=2.4)
    assert r4.event is None


def test_closed_fist_and_thumbs():
    rec = GestureRecognizer()
    fist = make_hand(False, False, False, False, False)
    rec.process(fist, confidence=0.9, mode="media", hold_duration_ms=1000, now=1.0)
    r_fist = rec.process(fist, confidence=0.9, mode="media", hold_duration_ms=1000, now=2.1)
    assert r_fist.event == "closed_fist"

    up = make_hand(True, False, False, False, False, thumb_dir="up")
    rec.process(up, confidence=0.9, mode="media", cooldown_ms=300, now=3.00)
    rec.process(up, confidence=0.9, mode="media", cooldown_ms=300, now=3.05)
    r_up = rec.process(up, confidence=0.9, mode="media", cooldown_ms=300, now=3.10)
    assert r_up.gesture == "thumbs_up"
    assert r_up.event == "thumbs_up"

    down = make_hand(True, False, False, False, False, thumb_dir="down")
    rec.process(down, confidence=0.9, mode="media", cooldown_ms=300, now=4.00)
    rec.process(down, confidence=0.9, mode="media", cooldown_ms=300, now=4.05)
    r_down = rec.process(down, confidence=0.9, mode="media", cooldown_ms=300, now=4.10)
    assert r_down.gesture == "thumbs_down"
    assert r_down.event == "thumbs_down"


def test_index_pinch_click_and_double_click():
    rec = GestureRecognizer()
    open_idx = make_hand(False, True, False, False, False)
    pinched = list(open_idx)
    pinched[THUMB_TIP] = (pinched[INDEX_TIP][0] + 0.01, pinched[INDEX_TIP][1] + 0.01, 0.0)

    # First pinch tap -> left click
    rec.process(pinched, confidence=0.9, mode="mouse", now=1.0)
    r_click = rec.process(open_idx, confidence=0.9, mode="mouse", now=1.12)
    assert r_click.event == "left_click"

    # Quick second pinch tap -> double click
    rec.process(pinched, confidence=0.9, mode="mouse", now=1.28)
    r_dbl = rec.process(open_idx, confidence=0.9, mode="mouse", now=1.38)
    assert r_dbl.event == "double_click"


def test_pinch_hold_drag_and_release_on_tracking_loss():
    rec = GestureRecognizer()
    open_idx = make_hand(False, True, False, False, False)
    pinched = list(open_idx)
    pinched[THUMB_TIP] = (pinched[INDEX_TIP][0] + 0.01, pinched[INDEX_TIP][1] + 0.01, 0.0)

    rec.process(pinched, confidence=0.9, mode="mouse", now=1.0)
    r_drag = rec.process(pinched, confidence=0.9, mode="mouse", now=1.75)
    assert r_drag.event == "start_drag"
    assert r_drag.is_dragging is True

    # Hand disappears -> must emit release_drag
    r_lost = rec.process(None, confidence=0.0, mode="mouse", now=1.7)
    assert r_lost.hand_present is False
    assert r_lost.is_dragging is False
    assert r_lost.event == "release_drag"


def test_middle_pinch_right_click():
    rec = GestureRecognizer()
    hand = make_hand(False, True, True, False, False)
    hand[THUMB_TIP] = (hand[MIDDLE_TIP][0] + 0.01, hand[MIDDLE_TIP][1] + 0.01, 0.0)
    r = rec.process(hand, confidence=0.9, mode="mouse", now=1.0)
    assert r.event == "right_click"


def test_two_fingers_scroll_up_and_down():
    rec = GestureRecognizer()
    h1 = make_hand(False, True, True, False, False, wrist_y=0.72)
    h2 = make_hand(False, True, True, False, False, wrist_y=0.60)
    h3 = make_hand(False, True, True, False, False, wrist_y=0.72)

    rec.process(h1, confidence=0.9, mode="mouse", now=1.0)
    r_up = rec.process(h2, confidence=0.9, mode="mouse", now=1.1)
    assert r_up.event == "scroll_up"
    assert r_up.scroll_delta > 0

    r_down = rec.process(h3, confidence=0.9, mode="mouse", now=1.2)
    assert r_down.event == "scroll_down"
    assert r_down.scroll_delta < 0


def test_swipe_right_detection():
    rec = GestureRecognizer()
    xs = [0.25, 0.30, 0.38, 0.46, 0.54]
    ev = None
    for i, x in enumerate(xs):
        palm = make_hand(True, True, True, True, True, wrist_x=x)
        r = rec.process(palm, confidence=0.9, mode="presentation", now=1.0 + i * 0.05)
        if r.event in ("swipe_right", "swipe_left"):
            ev = r.event
    assert ev == "swipe_right"


def test_cursor_smoother_clamps_and_smooths():
    smoother = CursorSmoother(1920, 1080)
    x1, y1 = smoother.map_and_smooth(0.5, 0.5, smoothing=0.5)
    assert 0 <= x1 < 1920
    assert 0 <= y1 < 1080

    x2, y2 = smoother.map_and_smooth(0.8, 0.2, smoothing=0.7)
    # Should move toward right-top without snapping immediately
    assert x2 > x1
    assert y2 < y1
    assert x2 < 1800
