"""Real-time vision + gesture + OS control pipeline orchestrator."""

import threading
import time
from typing import Any, Dict, List, Optional

import cv2

from backend.camera.manager import CameraManager
from backend.config import CONTROL_MODES, MODE_LABELS
from backend.controllers.actions import ActionDispatcher
from backend.controllers.keyboard import KeyboardController
from backend.controllers.media import MediaController
from backend.controllers.mouse import MouseController
from backend.controllers.volume import VolumeController
from backend.database.db import DatabaseManager
from backend.gestures.landmarks import HandTracker, ensure_hand_model
from backend.gestures.recognizer import GestureRecognizer
from backend.gestures.smoother import CursorSmoother
from backend.services.eye_tracking import EyeTrackingModule
from backend.services.face_lock import FaceLockService
from backend.services.hotkey import EmergencyHotkeyListener
from backend.services.voice_control import VoiceControlModule
from backend.utils.logging_utils import get_logger

logger = get_logger("airpilot.pipeline")


class AirPilotPipeline:
    """Runs the shared capture, landmark tracking, gesture state machine, and safe OS control."""

    def __init__(self, db: Optional[DatabaseManager] = None) -> None:
        self.db = db or DatabaseManager()
        self.settings = self.db.get_settings()
        self.calibration = self.db.get_calibration()
        self.mappings = self.db.get_mappings()

        self.camera = CameraManager(
            camera_index=int(self.settings.get("camera_index", 0)),
            width=int(self.settings.get("camera_width", 640)),
            height=int(self.settings.get("camera_height", 480)),
        )
        self.mouse = MouseController()
        self.keyboard = KeyboardController()
        self.volume = VolumeController()
        self.media = MediaController(self.keyboard, self.volume)
        self.actions = ActionDispatcher(self.mouse, self.keyboard, self.media)
        self.smoother = CursorSmoother(*self.mouse.screen_size)
        self.recognizer = GestureRecognizer()
        self.left_recognizer = GestureRecognizer()
        self.tracker: Optional[HandTracker] = None
        self.eye_tracking = EyeTrackingModule()
        self.voice_control = VoiceControlModule(on_command=self._on_voice_command)
        saved_face = self.db.get_owner_face()
        self.face_lock = FaceLockService(
            owner_embedding=saved_face["embedding"] if saved_face else None
        )
        if saved_face:
            self.face_lock.set_owner_embedding(
                saved_face["embedding"],
                label=saved_face.get("label", "Owner"),
                updated_at=saved_face.get("updated_at"),
            )
        self.hotkey = EmergencyHotkeyListener(on_trigger=self.emergency_stop)

        self._lock = threading.RLock()
        self._running = False
        self._thread: Optional[threading.Thread] = None

        # Safety invariant: NEVER enable OS control automatically on startup
        self._control_active = False
        self._mode = "mouse"
        self._emergency_triggered = False

        # Live telemetry state
        self._state: Dict[str, Any] = {
            "control_active": False,
            "mode": "mouse",
            "mode_label": MODE_LABELS["mouse"],
            "gesture": "none",
            "last_action": "none",
            "confidence": 0.0,
            "hand_detected": False,
            "handedness": "Unknown",
            "is_dragging": False,
            "pinch_distance": 1.0,
            "hold_progress": 0.0,
            "finger_states": [False, False, False, False, False],
            "fps": 0.0,
            "camera_connected": False,
            "camera_error": None,
            "tracker_ready": False,
            "tracker_mode": "unavailable",
            "tracker_error": None,
            "low_light": False,
            "brightness": 0.0,
            "screen_size": list(self.mouse.screen_size),
            "cursor": [self.mouse.screen_size[0] // 2, self.mouse.screen_size[1] // 2],
            "hotkey_active": False,
            "emergency_triggered": False,
            "eye_tracking": self.eye_tracking.status,
            "voice_control": self.voice_control.status,
            "face_lock": self.face_lock.get_status(
                enabled=bool(self.settings.get("face_lock_enabled", False))
            ),
            "landmarks": [],
        }

        self._last_logged_event: str = ""
        self._last_logged_time: float = 0.0
        self._dwell_anchor: Optional[tuple[int, int]] = None
        self._dwell_start: float = 0.0
        self._dwell_fired: bool = False
        self._proc_frames: int = 0
        self._proc_timer: float = time.monotonic()
        self._proc_fps: float = 0.0

    def start(self, open_camera: bool = True) -> None:
        """Start background vision processing (control stays OFF until explicitly enabled)."""
        with self._lock:
            if self._running:
                return
            self._running = True

        # Ensure official MediaPipe Hand Landmarker model is downloaded
        ensure_hand_model()
        self.tracker = HandTracker(max_hands=2)

        if open_camera:
            self.camera.start()

        hotkey_ok = self.hotkey.start()
        with self._lock:
            self._state["hotkey_active"] = hotkey_ok
            self._state["tracker_ready"] = self.tracker.ready
            self._state["tracker_mode"] = self.tracker.mode
            self._state["tracker_error"] = self.tracker.error

        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        logger.info("AirPilot pipeline started (control_active=False by default).")

    def stop(self) -> None:
        """Gracefully shut down pipeline and release all OS buttons & camera."""
        self.stop_control(reason="shutdown")
        with self._lock:
            self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self.camera.stop()
        if self.tracker is not None:
            self.tracker.close()
            self.tracker = None
        self.eye_tracking.close()
        self.voice_control.stop()
        self.hotkey.stop()
        logger.info("AirPilot pipeline stopped cleanly.")

    def start_control(self) -> Dict[str, Any]:
        with self._lock:
            self._control_active = True
            self._emergency_triggered = False
            self._state["control_active"] = True
            self._state["emergency_triggered"] = False
            mode = self._mode
        self.smoother.reset()
        self.db.log_activity("system", "start_control", mode, 1.0, True, "User enabled laptop control")
        return self.get_status()

    def stop_control(self, reason: str = "manual") -> Dict[str, Any]:
        self.mouse.release_all()
        self.keyboard.release_all()
        self.recognizer.reset()
        with self._lock:
            was_active = self._control_active
            self._control_active = False
            self._state["control_active"] = False
            self._state["is_dragging"] = False
            mode = self._mode
        if was_active and reason != "shutdown":
            self.db.log_activity("system", "stop_control", mode, 1.0, True, f"Stopped ({reason})")
        return self.get_status()

    def emergency_stop(self) -> Dict[str, Any]:
        self.mouse.release_all()
        self.keyboard.release_all()
        self.recognizer.reset()
        with self._lock:
            self._control_active = False
            self._emergency_triggered = True
            self._state["control_active"] = False
            self._state["emergency_triggered"] = True
            self._state["is_dragging"] = False
            mode = self._mode
        self.db.log_activity("system", "emergency_stop", mode, 1.0, True, "Emergency stop activated")
        return self.get_status()

    def set_mode(self, mode: str) -> Dict[str, Any]:
        if mode not in CONTROL_MODES:
            raise ValueError(f"Unsupported mode: {mode}")
        self.mouse.release_all()
        self.recognizer.reset()
        with self._lock:
            self._mode = mode
            self._state["mode"] = mode
            self._state["mode_label"] = MODE_LABELS[mode]
            self._state["is_dragging"] = False
        self.db.log_activity("system", f"mode:{mode}", mode, 1.0, True, f"Switched to {MODE_LABELS[mode]}")
        return self.get_status()

    def refresh_settings(self) -> Dict[str, Any]:
        new_settings = self.db.get_settings()
        old_cam = int(self.settings.get("camera_index", 0))
        new_cam = int(new_settings.get("camera_index", 0))
        with self._lock:
            self.settings = new_settings
        if old_cam != new_cam and self._running:
            self.camera.switch_camera(new_cam)
        return new_settings

    def refresh_mappings(self) -> List[Dict[str, Any]]:
        mappings = self.db.get_mappings()
        with self._lock:
            self.mappings = mappings
        return mappings

    def refresh_calibration(self) -> Dict[str, Any]:
        cal = self.db.get_calibration()
        with self._lock:
            self.calibration = cal
        return cal

    def capture_calibration_sample(self, corner: str) -> Dict[str, Any]:
        """Update active tracking bounds or pinch baseline from the current hand."""
        with self._lock:
            lm = self._state.get("landmarks") or []
            pinch_d = float(self._state.get("pinch_distance", 0.36))
        updates: Dict[str, Any] = {}
        if lm and len(lm) >= 9:
            ix, iy = float(lm[8]["x"]), float(lm[8]["y"])
            if corner == "top_left":
                updates["min_x"] = round(max(0.02, min(0.45, ix)), 3)
                updates["min_y"] = round(max(0.02, min(0.45, iy)), 3)
            elif corner == "bottom_right":
                updates["max_x"] = round(max(0.55, min(0.98, ix)), 3)
                updates["max_y"] = round(max(0.55, min(0.98, iy)), 3)
            elif corner == "pinch":
                updates["pinch_baseline"] = round(max(0.18, min(0.55, pinch_d + 0.08)), 3)
        if not updates:
            return self.calibration
        saved = self.db.update_calibration(updates)
        # Keep active region settings synced with calibration
        setting_sync = {}
        if "min_x" in saved:
            setting_sync["active_region_left"] = saved["min_x"]
        if "max_x" in saved:
            setting_sync["active_region_right"] = saved["max_x"]
        if "min_y" in saved:
            setting_sync["active_region_top"] = saved["min_y"]
        if "max_y" in saved:
            setting_sync["active_region_bottom"] = saved["max_y"]
        if "pinch_baseline" in saved:
            setting_sync["pinch_threshold"] = saved["pinch_baseline"]
        if setting_sync:
            self.db.update_settings(setting_sync)
            self.refresh_settings()
        with self._lock:
            self.calibration = saved
        return saved

    def _on_voice_command(self, action_id: str) -> None:
        if action_id == "stop_control":
            self.stop_control(reason="voice_command")
            return
        executed = self.actions.execute(action_id)
        self.db.log_activity("voice", action_id, self._mode, 1.0, executed, "Voice command")

    def get_status(self) -> Dict[str, Any]:
        with self._lock:
            snap = dict(self._state)
            snap["eye_tracking"] = self.eye_tracking.status
            snap["voice_control"] = self.voice_control.status
            snap["face_lock"] = self.face_lock.get_status(
                enabled=bool(self.settings.get("face_lock_enabled", False))
            )
            return snap

    def enroll_owner_face(self, label: str = "Owner") -> Dict[str, Any]:
        """Capture and save only the owner's numerical face embedding from the live webcam."""
        frame, connected = self.camera.get_frame()
        if frame is None or not connected:
            return {"ok": False, "message": "Camera is not connected."}
        if bool(self.settings.get("mirror_camera", True)):
            frame = cv2.flip(frame, 1)
        emb, msg = self.face_lock.enroll_from_frame(frame)
        if emb is None:
            return {"ok": False, "message": msg}
        saved = self.db.save_owner_face(emb, label=label)
        self.face_lock.set_owner_embedding(emb, label=label, updated_at=saved["updated_at"])
        self.db.update_settings({"face_lock_enabled": True})
        self.refresh_settings()
        self.db.log_activity("face_lock", "owner_enrolled", self._mode, 1.0, True, "Owner face registered locally")
        return {
            "ok": True,
            "message": msg,
            "face_lock": self.face_lock.get_status(enabled=True),
        }

    def clear_owner_face(self) -> Dict[str, Any]:
        """Delete the stored face embedding and disable Owner Face Lock."""
        self.db.clear_owner_face()
        self.face_lock.set_owner_embedding(None)
        self.db.update_settings({"face_lock_enabled": False})
        self.refresh_settings()
        self.db.log_activity("face_lock", "owner_cleared", self._mode, 1.0, True, "Owner face removed")
        return {
            "ok": True,
            "message": "Owner face removed.",
            "face_lock": self.face_lock.get_status(enabled=False),
        }

    def _log_event_throttled(
        self, gesture: str, action: str, mode: str, confidence: float, executed: bool, details: str = ""
    ) -> None:
        now = time.monotonic()
        if action == self._last_logged_event and (now - self._last_logged_time) < 0.7:
            return
        self._last_logged_event = action
        self._last_logged_time = now
        self.db.log_activity(gesture, action, mode, confidence, executed, details)

    def _dispatch_for_mode(self, mode: str, res, control_active: bool) -> str:
        """Route gesture events according to the single active control mode."""
        action_label = "none"
        executed = False

        # Practice mode NEVER executes OS actions
        if mode == "practice":
            if res.event and res.event != "move":
                action_label = f"practice:{res.event}"
                self._log_event_throttled(res.gesture, action_label, mode, res.confidence, False, "Practice mode (simulated)")
            return action_label

        if not control_active:
            return "standby"

        # 1. Mouse Control Mode
        if mode == "mouse":
            click_method = str(self.settings.get("click_method", "pinch_freeze"))
            dwell_ms = int(self.settings.get("dwell_ms", 1000))

            # Freeze cursor during initial pinch so clicking NEVER shakes off target!
            should_move = res.pointer is not None and res.gesture in ("index_move", "drag_hold")
            if should_move:
                cx, cy = self.smoother.map_and_smooth(
                    res.pointer[0],
                    res.pointer[1],
                    region_left=float(self.settings.get("active_region_left", 0.14)),
                    region_right=float(self.settings.get("active_region_right", 0.86)),
                    region_top=float(self.settings.get("active_region_top", 0.14)),
                    region_bottom=float(self.settings.get("active_region_bottom", 0.84)),
                    sensitivity=float(self.settings.get("sensitivity", 1.35)),
                    smoothing=float(self.settings.get("smoothing", 0.45)),
                )
                self.mouse.move_to(cx, cy)
                with self._lock:
                    self._state["cursor"] = [cx, cy]

                # Optional Dwell Click (zero-shake hold still to click)
                if click_method == "dwell" and res.gesture == "index_move":
                    now_t = time.monotonic()
                    if self._dwell_anchor is None:
                        self._dwell_anchor = (cx, cy)
                        self._dwell_start = now_t
                        self._dwell_fired = False
                    else:
                        dist = ((cx - self._dwell_anchor[0]) ** 2 + (cy - self._dwell_anchor[1]) ** 2) ** 0.5
                        if dist > 22:
                            self._dwell_anchor = (cx, cy)
                            self._dwell_start = now_t
                            self._dwell_fired = False
                            res.hold_progress = 0.0
                        else:
                            elapsed_ms = (now_t - self._dwell_start) * 1000.0
                            res.hold_progress = min(1.0, elapsed_ms / max(300, dwell_ms))
                            if elapsed_ms >= dwell_ms and not self._dwell_fired:
                                executed = self.mouse.left_click()
                                action_label = "dwell_click"
                                self._dwell_fired = True
                                self._dwell_start = now_t
                else:
                    self._dwell_anchor = None
                    self._dwell_fired = False
            elif res.gesture != "pinch_index":
                self._dwell_anchor = None
                self._dwell_fired = False

            # Alternative Click: Thumbs Up to click (no pinch movement!)
            if click_method == "thumbs_up_click" and res.event == "thumbs_up":
                executed = self.mouse.left_click()
                action_label = "thumbs_up_click"

            if res.event == "left_click" and click_method not in ("dwell", "eye_double_blink"):
                executed = self.mouse.left_click()
                action_label = "left_click"
            elif res.event == "double_click" and click_method not in ("dwell", "eye_double_blink"):
                executed = self.mouse.double_click()
                action_label = "double_click"
            elif res.event == "right_click":
                executed = self.mouse.right_click()
                action_label = "right_click"
            elif res.event == "start_drag":
                executed = self.mouse.start_drag()
                action_label = "start_drag"
            elif res.event == "release_drag":
                executed = self.mouse.release_drag()
                action_label = "release_drag"
            elif res.event in ("scroll_up", "scroll_down"):
                delta = res.scroll_delta
                if bool(self.settings.get("natural_scroll", True)):
                    delta = -delta
                executed = self.mouse.scroll(delta)
                action_label = res.event

        # 2. Media Control Mode
        elif mode == "media":
            media_map = {
                "open_palm": "play_pause",
                "closed_fist": "mute_toggle",
                "thumbs_up": "volume_up",
                "thumbs_down": "volume_down",
                "swipe_right": "next_track",
                "swipe_left": "prev_track",
            }
            if res.event in media_map:
                action_label = media_map[res.event]
                executed = self.actions.execute(action_label)

        # 3. Presentation Mode
        elif mode == "presentation":
            pres_map = {
                "swipe_right": "next_slide",
                "swipe_left": "prev_slide",
                "three_fingers": "start_presentation",
                "closed_fist": "exit_presentation",
            }
            if res.event in pres_map:
                action_label = pres_map[res.event]
                executed = self.actions.execute(action_label)

        # 4. Custom Gesture Mode (SQLite mappings)
        elif mode == "custom":
            if res.event:
                with self._lock:
                    matching = [
                        m for m in self.mappings
                        if m["enabled"] and m["gesture_id"] == res.event
                    ]
                if matching:
                    action_label = matching[0]["action_id"]
                    executed = self.actions.execute(action_label)

        if action_label != "none":
            self._log_event_throttled(res.gesture, action_label, mode, res.confidence, executed)

        return action_label

    def _loop(self) -> None:
        while self._running:
            frame, connected = self.camera.get_frame()
            if frame is None or not connected:
                # Tracking lost: ALWAYS release held mouse buttons
                if self.mouse.is_dragging:
                    self.mouse.release_all()
                self.recognizer.reset()
                status_jpeg = self.camera.build_status_frame(
                    "Camera Disconnected" if not connected else "Waiting for Frame..."
                )
                self.camera.set_processed_jpeg(status_jpeg)
                with self._lock:
                    self._state["camera_connected"] = False
                    self._state["camera_error"] = self.camera.error
                    self._state["hand_detected"] = False
                    self._state["gesture"] = "none"
                    self._state["confidence"] = 0.0
                    self._state["is_dragging"] = False
                    self._state["landmarks"] = []
                    self._state["fps"] = 0.0
                time.sleep(0.08)
                continue

            with self._lock:
                settings = dict(self.settings)
                mode = self._mode
                control_active = self._control_active

            if settings.get("mirror_camera", True):
                frame = cv2.flip(frame, 1)

            low_light = self.camera.brightness < float(settings.get("low_light_threshold", 52))

            # Owner Face Lock gate: only allow OS actions if owner face matches
            face_lock_enabled = bool(settings.get("face_lock_enabled", False))
            face_status = self.face_lock.check_frame(
                frame,
                enabled=face_lock_enabled,
                threshold=float(settings.get("face_lock_threshold", 0.363)),
            )
            effective_control_active = control_active and (
                not face_lock_enabled or bool(face_status["verified"])
            )
            if face_lock_enabled and control_active and not face_status["verified"]:
                if self.mouse.is_dragging:
                    self.mouse.release_all()

            click_method = str(settings.get("click_method", "pinch_freeze"))
            landmarks = None
            confidence = 0.0
            handedness = "Unknown"
            all_hands = []
            left_badge = ""

            if self.tracker is not None and self.tracker.ready:
                all_hands = self.tracker.detect_all(frame)

            # ----------------------------------------------------------
            # DUAL-HAND MODE: Right Hand = Move/Scroll | Left Hand = ALL Clicks
            # ----------------------------------------------------------
            if mode == "mouse" and click_method == "dual_hand":
                right_hand = None
                left_hand = None
                is_mirrored = bool(settings.get("mirror_camera", True))
                for h_lm, h_conf, h_name in all_hands:
                    if h_conf < float(settings.get("confidence_threshold", 0.65)):
                        continue
                    # MediaPipe labels are flipped relative to the user when cv2.flip(frame, 1) is enabled:
                    # Mirrored camera: MediaPipe "Left" == user's REAL Right Hand; "Right" == user's REAL Left Hand
                    raw_label = h_name.lower()
                    if is_mirrored:
                        is_user_right = raw_label == "left"
                        is_user_left = raw_label == "right"
                    else:
                        is_user_right = raw_label == "right"
                        is_user_left = raw_label == "left"

                    if is_user_right and right_hand is None:
                        right_hand = (h_lm, h_conf, "Right")
                    elif is_user_left and left_hand is None:
                        left_hand = (h_lm, h_conf, "Left")
                    elif right_hand is None:
                        right_hand = (h_lm, h_conf, "Right")
                    elif left_hand is None:
                        left_hand = (h_lm, h_conf, "Left")

                # Right Hand: Cursor movement + Scrolling ONLY (zero click shake!)
                r_lm, r_conf, r_name = right_hand if right_hand else (None, 0.0, "Unknown")
                r_res = self.recognizer.process(
                    landmarks=r_lm,
                    confidence=r_conf,
                    handedness=r_name,
                    mode="mouse",
                    pinch_threshold=float(settings.get("pinch_threshold", 0.36)),
                    cooldown_ms=int(settings.get("cooldown_ms", 550)),
                    hold_duration_ms=int(settings.get("hold_duration_ms", 1000)),
                    scroll_speed=int(settings.get("scroll_speed", 40)),
                    confidence_threshold=float(settings.get("confidence_threshold", 0.65)),
                )

                # Left Hand: ALL CLICK & MEDIA ACTIONS
                # Slightly more forgiving pinch threshold so every thumb+index tap registers cleanly
                l_lm, l_conf, l_name = left_hand if left_hand else (None, 0.0, "Unknown")
                l_pinch_thresh = max(0.42, float(settings.get("pinch_threshold", 0.36)))
                l_res = self.left_recognizer.process(
                    landmarks=l_lm,
                    confidence=l_conf,
                    handedness=l_name,
                    mode="mouse",
                    pinch_threshold=l_pinch_thresh,
                    cooldown_ms=int(settings.get("cooldown_ms", 550)),
                    hold_duration_ms=int(settings.get("hold_duration_ms", 1000)),
                    scroll_speed=int(settings.get("scroll_speed", 40)),
                    confidence_threshold=float(settings.get("confidence_threshold", 0.65)),
                )

                # Safety: if Left hand disappears while dragging, release mouse button
                if not l_res.hand_present and (self.mouse.is_dragging or l_res.event == "release_drag"):
                    self.mouse.release_all()

                last_action = "none"
                if effective_control_active:
                    # 1. Right Hand moves cursor & scrolls
                    if r_res.hand_present and r_res.pointer is not None and r_res.gesture in ("index_move", "open_palm", "pinch_index", "drag_hold"):
                        cx, cy = self.smoother.map_and_smooth(
                            r_res.pointer[0],
                            r_res.pointer[1],
                            region_left=float(settings.get("active_region_left", 0.14)),
                            region_right=float(settings.get("active_region_right", 0.86)),
                            region_top=float(settings.get("active_region_top", 0.14)),
                            region_bottom=float(settings.get("active_region_bottom", 0.84)),
                            sensitivity=float(settings.get("sensitivity", 1.35)),
                            smoothing=float(settings.get("smoothing", 0.45)),
                        )
                        self.mouse.move_to(cx, cy)
                        with self._lock:
                            self._state["cursor"] = [cx, cy]

                    if r_res.event in ("scroll_up", "scroll_down"):
                        delta = r_res.scroll_delta
                        if bool(settings.get("natural_scroll", True)):
                            delta = -delta
                        exec_s = self.mouse.scroll(delta)
                        last_action = r_res.event
                        self._log_event_throttled(r_res.gesture, last_action, mode, r_res.confidence, exec_s, "Right hand scroll")

                    # 2. Left Hand triggers ALL clicks & quick media actions
                    if l_res.event == "left_click":
                        exec_c = self.mouse.left_click()
                        last_action = "left_click"
                        left_badge = "L: LEFT CLICK"
                        self._log_event_throttled("left_pinch", last_action, mode, l_res.confidence, exec_c, "Left hand click")
                    elif l_res.event == "double_click":
                        exec_c = self.mouse.double_click()
                        last_action = "double_click"
                        left_badge = "L: DOUBLE CLICK"
                        self._log_event_throttled("left_double_pinch", last_action, mode, l_res.confidence, exec_c, "Left hand double click")
                    elif l_res.event == "right_click":
                        exec_c = self.mouse.right_click()
                        last_action = "right_click"
                        left_badge = "L: RIGHT CLICK"
                        self._log_event_throttled("left_mid_pinch", last_action, mode, l_res.confidence, exec_c, "Left hand right click")
                    elif l_res.event == "start_drag":
                        exec_c = self.mouse.start_drag()
                        last_action = "start_drag"
                        left_badge = "L: DRAGGING"
                        self._log_event_throttled("left_drag_hold", last_action, mode, l_res.confidence, exec_c, "Left hand drag start")
                    elif l_res.event == "release_drag":
                        exec_c = self.mouse.release_drag()
                        last_action = "release_drag"
                        left_badge = "L: DROP"
                        self._log_event_throttled("left_drag_release", last_action, mode, l_res.confidence, exec_c, "Left hand drop")
                    elif l_res.event == "open_palm":
                        exec_c = self.actions.execute("play_pause")
                        last_action = "play_pause"
                        left_badge = "L: PLAY/PAUSE"
                        self._log_event_throttled("left_palm", last_action, mode, l_res.confidence, exec_c, "Left hand play/pause")
                    elif l_res.event == "closed_fist":
                        exec_c = self.actions.execute("mute_toggle")
                        last_action = "mute_toggle"
                        left_badge = "L: MUTE"
                        self._log_event_throttled("left_fist", last_action, mode, l_res.confidence, exec_c, "Left hand mute")

                if not left_badge:
                    l_state = l_res.gesture.replace("_", " ").upper() if l_res.hand_present else "NONE"
                    left_badge = f"L(CLICK): {l_state}"

                # Merge telemetry (prefer Right hand for pointer, show Left status too)
                res = r_res if r_res.hand_present else l_res
                landmarks = r_lm if r_lm else l_lm
                confidence = r_conf if r_lm else l_conf
                handedness = "Dual (R+L)" if (r_lm and l_lm) else (r_name if r_lm else l_name)

                # Draw BOTH hand skeletons on the frame
                region = (
                    float(settings.get("active_region_left", 0.14)),
                    float(settings.get("active_region_right", 0.86)),
                    float(settings.get("active_region_top", 0.14)),
                    float(settings.get("active_region_bottom", 0.84)),
                )
                annotated = HandTracker.draw_overlay(
                    frame=frame,
                    landmarks=r_lm if r_res.hand_present else None,
                    show_landmarks=bool(settings.get("show_landmarks", True)),
                    show_active_region=bool(settings.get("show_active_region", True)),
                    region=region,
                    gesture=f"R(MOVE): {r_res.gesture}" if r_res.hand_present else "R(MOVE): none",
                    hold_progress=l_res.hold_progress,
                    low_light=low_light,
                )
                if l_res.hand_present and bool(settings.get("show_landmarks", True)):
                    HandTracker.draw_overlay(
                        frame=annotated,
                        landmarks=l_lm,
                        show_landmarks=True,
                        show_active_region=False,
                        gesture="",
                        hold_progress=l_res.hold_progress,
                        low_light=False,
                    )
                # Left-hand status pill
                cv2.rectangle(annotated, (10, 44), (18 + len(left_badge) * 10, 72), (24, 16, 40), -1)
                cv2.putText(
                    annotated,
                    left_badge,
                    (16, 63),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (230, 140, 255),
                    1,
                    cv2.LINE_AA,
                )
                eye_blink_badge = ""
            else:
                if all_hands:
                    landmarks, confidence, handedness = all_hands[0]

                res = self.recognizer.process(
                    landmarks=landmarks,
                    confidence=confidence,
                    handedness=handedness,
                    mode=mode,
                    pinch_threshold=float(settings.get("pinch_threshold", 0.36)),
                    cooldown_ms=int(settings.get("cooldown_ms", 550)),
                    hold_duration_ms=int(settings.get("hold_duration_ms", 1000)),
                    scroll_speed=int(settings.get("scroll_speed", 40)),
                    confidence_threshold=float(settings.get("confidence_threshold", 0.65)),
                )

                # Safety guarantee: release mouse buttons if hand disappears
                if not res.hand_present and (self.mouse.is_dragging or res.event == "release_drag"):
                    self.mouse.release_all()

                last_action = self._dispatch_for_mode(mode, res, effective_control_active)

                # Eye Double-Blink (2x) Click: move with index finger, click with 2x blink!
                eye_blink_badge = ""
                if mode == "mouse" and click_method == "eye_double_blink":
                    eyes_closed, dbl_blink, ear_val = self.eye_tracking.detect_double_blink(frame)
                    if dbl_blink:
                        if effective_control_active:
                            clicked = self.mouse.left_click()
                            last_action = "eye_double_blink_click"
                            self._log_event_throttled(
                                "eye_double_blink",
                                "eye_double_blink_click",
                                mode,
                                1.0,
                                clicked,
                                f"2x blink click (EAR={ear_val:.2f})",
                            )
                        eye_blink_badge = "2x BLINK CLICK!"
                    elif eyes_closed:
                        eye_blink_badge = "BLINK..."
                    else:
                        eye_blink_badge = f"EYE 2x READY ({ear_val:.2f})"

                region = (
                    float(settings.get("active_region_left", 0.14)),
                    float(settings.get("active_region_right", 0.86)),
                    float(settings.get("active_region_top", 0.14)),
                    float(settings.get("active_region_bottom", 0.84)),
                )
                annotated = HandTracker.draw_overlay(
                    frame=frame,
                    landmarks=landmarks if res.hand_present else None,
                    show_landmarks=bool(settings.get("show_landmarks", True)),
                    show_active_region=bool(settings.get("show_active_region", True)),
                    region=region,
                    gesture=res.gesture,
                    hold_progress=res.hold_progress,
                    low_light=low_light,
                )

                if eye_blink_badge:
                    badge_color = (80, 255, 160) if "CLICK" in eye_blink_badge else (255, 220, 80)
                    cv2.rectangle(annotated, (10, 44), (245, 72), (18, 16, 28), -1)
                    cv2.putText(
                        annotated,
                        eye_blink_badge,
                        (16, 63),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.5,
                        badge_color,
                        1,
                        cv2.LINE_AA,
                    )

            # Owner Face Lock visual box + status badge
            if face_lock_enabled:
                fb = self.face_lock.last_bbox
                verified = bool(face_status["verified"])
                color = (80, 235, 140) if verified else (70, 90, 255)
                if fb is not None:
                    fx, fy, fw, fh = fb
                    cv2.rectangle(annotated, (fx, fy), (fx + fw, fy + fh), color, 2)
                state_text = {
                    "verified": f"OWNER VERIFIED ({face_status['score']:.2f})",
                    "unknown_face": f"LOCKED: UNKNOWN FACE ({face_status['score']:.2f})",
                    "no_face": "LOCKED: NO FACE",
                    "not_enrolled": "FACE LOCK: ENROLL FACE",
                }.get(face_status["state"], "FACE LOCK: CHECKING")
                h_img = annotated.shape[0]
                cv2.rectangle(annotated, (10, h_img - 38), (22 + len(state_text) * 9, h_img - 10), (16, 14, 26), -1)
                cv2.putText(
                    annotated,
                    state_text,
                    (18, h_img - 19),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.48,
                    color,
                    1,
                    cv2.LINE_AA,
                )

            ok, encoded = cv2.imencode(".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 72])
            if ok:
                self.camera.set_processed_jpeg(encoded.tobytes())

            self._proc_frames += 1
            now = time.monotonic()
            elapsed = now - self._proc_timer
            if elapsed >= 0.5:
                self._proc_fps = self._proc_frames / elapsed
                self._proc_frames = 0
                self._proc_timer = now

            lm_payload = (
                [{"x": round(p[0], 4), "y": round(p[1], 4), "z": round(p[2], 4)} for p in landmarks]
                if (landmarks and res.hand_present)
                else []
            )

            with self._lock:
                self._state.update(
                    {
                        "control_active": control_active,
                        "mode": mode,
                        "mode_label": MODE_LABELS[mode],
                        "gesture": res.gesture,
                        "last_action": last_action if last_action not in ("none", "standby") else self._state["last_action"],
                        "confidence": round(res.confidence, 3),
                        "hand_detected": res.hand_present,
                        "handedness": res.handedness,
                        "is_dragging": res.is_dragging,
                        "pinch_distance": res.pinch_distance,
                        "hold_progress": round(res.hold_progress, 2),
                        "finger_states": res.finger_states,
                        "fps": round(self._proc_fps, 1),
                        "camera_connected": True,
                        "camera_error": None,
                        "low_light": low_light,
                        "brightness": self.camera.brightness,
                        "landmarks": lm_payload,
                    }
                )

            time.sleep(0.01)
