"""Pydantic request and response models."""

from typing import Optional, Literal
from pydantic import BaseModel, Field


ControlMode = Literal["mouse", "media", "presentation", "custom", "practice"]


class ModeUpdateRequest(BaseModel):
    mode: ControlMode


class SettingsUpdateRequest(BaseModel):
    sensitivity: Optional[float] = Field(default=None, ge=0.2, le=4.0)
    smoothing: Optional[float] = Field(default=None, ge=0.05, le=0.95)
    confidence_threshold: Optional[float] = Field(default=None, ge=0.2, le=0.99)
    pinch_threshold: Optional[float] = Field(default=None, ge=0.15, le=0.65)
    cooldown_ms: Optional[int] = Field(default=None, ge=150, le=2000)
    hold_duration_ms: Optional[int] = Field(default=None, ge=300, le=2500)
    click_method: Optional[
        Literal["pinch_freeze", "dwell", "thumbs_up_click", "eye_double_blink", "dual_hand"]
    ] = None
    dwell_ms: Optional[int] = Field(default=None, ge=400, le=2500)
    camera_index: Optional[int] = Field(default=None, ge=0, le=5)
    mirror_camera: Optional[bool] = None
    active_region_left: Optional[float] = Field(default=None, ge=0.02, le=0.45)
    active_region_right: Optional[float] = Field(default=None, ge=0.55, le=0.98)
    active_region_top: Optional[float] = Field(default=None, ge=0.02, le=0.45)
    active_region_bottom: Optional[float] = Field(default=None, ge=0.55, le=0.98)
    scroll_speed: Optional[int] = Field(default=None, ge=10, le=120)
    natural_scroll: Optional[bool] = None
    low_light_threshold: Optional[int] = Field(default=None, ge=10, le=150)
    show_landmarks: Optional[bool] = None
    show_active_region: Optional[bool] = None
    eye_tracking_enabled: Optional[bool] = None
    eye_sensitivity: Optional[float] = Field(default=None, ge=0.3, le=3.0)
    eye_blink_ms: Optional[int] = Field(default=None, ge=300, le=2000)
    voice_control_enabled: Optional[bool] = None
    face_lock_enabled: Optional[bool] = None
    face_lock_threshold: Optional[float] = Field(default=None, ge=0.20, le=0.70)


class MappingCreateRequest(BaseModel):
    gesture_id: str
    action_id: str
    enabled: bool = True
    description: str = ""


class MappingUpdateRequest(BaseModel):
    gesture_id: Optional[str] = None
    action_id: Optional[str] = None
    enabled: Optional[bool] = None
    description: Optional[str] = None


class CalibrationUpdateRequest(BaseModel):
    min_x: Optional[float] = Field(default=None, ge=0.02, le=0.48)
    max_x: Optional[float] = Field(default=None, ge=0.52, le=0.98)
    min_y: Optional[float] = Field(default=None, ge=0.02, le=0.48)
    max_y: Optional[float] = Field(default=None, ge=0.52, le=0.98)
    pinch_baseline: Optional[float] = Field(default=None, ge=0.15, le=0.65)
    hand_scale: Optional[float] = Field(default=None, ge=0.3, le=3.0)


class OptionalModuleToggleRequest(BaseModel):
    enabled: bool
