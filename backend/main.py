"""FastAPI entry point for AirPilot (localhost-only, WebSocket + MJPEG + REST)."""

import asyncio
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import Depends, FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from backend.config import (
    ALLOWED_ORIGINS,
    CONTROL_MODES,
    MODE_LABELS,
    SAFE_ACTIONS,
    SUPPORTED_GESTURES,
)
from backend.database.db import DatabaseManager
from backend.models.schemas import (
    CalibrationUpdateRequest,
    MappingCreateRequest,
    MappingUpdateRequest,
    ModeUpdateRequest,
    OptionalModuleToggleRequest,
    SettingsUpdateRequest,
)
from backend.services.pipeline import AirPilotPipeline
from backend.services.session import require_session_token, session_auth
from backend.utils.logging_utils import get_logger

logger = get_logger("airpilot.api")

db = DatabaseManager()
pipeline = AirPilotPipeline(db=db)


@asynccontextmanager
async def lifespan(app: FastAPI):
    pipeline.start(open_camera=True)
    yield
    pipeline.stop()


app = FastAPI(
    title="AirPilot API",
    version="1.0.0",
    description="Real-time AI-powered hand gesture laptop control backend",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-AirPilot-Token"],
)


# ------------------------------------------------------------------
# Health & Local Session Bootstrap
# ------------------------------------------------------------------

@app.get("/api/health")
def health():
    status = pipeline.get_status()
    return {
        "status": "ok",
        "app": "AirPilot",
        "camera_connected": status["camera_connected"],
        "tracker_ready": status["tracker_ready"],
        "control_active": status["control_active"],
        "mode": status["mode"],
    }


@app.get("/api/session")
def get_session():
    """Provide the ephemeral local session token to the local frontend."""
    return {
        "token": session_auth.token,
        "modes": [{"id": m, "label": MODE_LABELS[m]} for m in CONTROL_MODES],
        "gestures": SUPPORTED_GESTURES,
        "actions": SAFE_ACTIONS,
    }


@app.get("/api/status")
def get_status():
    return pipeline.get_status()


# ------------------------------------------------------------------
# Protected OS Control Endpoints
# ------------------------------------------------------------------

@app.post("/api/control/start", dependencies=[Depends(require_session_token)])
def start_control():
    return pipeline.start_control()


@app.post("/api/control/stop", dependencies=[Depends(require_session_token)])
def stop_control():
    return pipeline.stop_control(reason="manual")


@app.post("/api/control/emergency-stop", dependencies=[Depends(require_session_token)])
def emergency_stop():
    return pipeline.emergency_stop()


@app.post("/api/mode", dependencies=[Depends(require_session_token)])
def set_mode(payload: ModeUpdateRequest):
    try:
        return pipeline.set_mode(payload.mode)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ------------------------------------------------------------------
# Settings & Calibration
# ------------------------------------------------------------------

@app.get("/api/settings")
def get_settings():
    return db.get_settings()


@app.patch("/api/settings", dependencies=[Depends(require_session_token)])
def update_settings(payload: SettingsUpdateRequest):
    updates = payload.model_dump(exclude_none=True)
    db.update_settings(updates)
    return pipeline.refresh_settings()


@app.post("/api/settings/reset", dependencies=[Depends(require_session_token)])
def reset_settings():
    db.reset_settings()
    return pipeline.refresh_settings()


@app.get("/api/calibration")
def get_calibration():
    return db.get_calibration()


@app.patch("/api/calibration", dependencies=[Depends(require_session_token)])
def update_calibration(payload: CalibrationUpdateRequest):
    updates = payload.model_dump(exclude_none=True)
    saved = db.update_calibration(updates)
    sync = {}
    if "min_x" in updates:
        sync["active_region_left"] = updates["min_x"]
    if "max_x" in updates:
        sync["active_region_right"] = updates["max_x"]
    if "min_y" in updates:
        sync["active_region_top"] = updates["min_y"]
    if "max_y" in updates:
        sync["active_region_bottom"] = updates["max_y"]
    if "pinch_baseline" in updates:
        sync["pinch_threshold"] = updates["pinch_baseline"]
    if sync:
        db.update_settings(sync)
        pipeline.refresh_settings()
    pipeline.refresh_calibration()
    return saved


@app.post("/api/calibration/sample/{corner}", dependencies=[Depends(require_session_token)])
def sample_calibration(corner: str):
    if corner not in ("top_left", "bottom_right", "pinch"):
        raise HTTPException(status_code=400, detail="corner must be top_left, bottom_right, or pinch")
    return pipeline.capture_calibration_sample(corner)


# ------------------------------------------------------------------
# Custom Gesture Mappings (SQLite)
# ------------------------------------------------------------------

VALID_GESTURE_IDS = {g["id"] for g in SUPPORTED_GESTURES}
VALID_ACTION_IDS = {a["id"] for a in SAFE_ACTIONS}


@app.get("/api/mappings")
def list_mappings():
    return {
        "mappings": db.get_mappings(),
        "gestures": SUPPORTED_GESTURES,
        "actions": SAFE_ACTIONS,
    }


@app.post("/api/mappings", dependencies=[Depends(require_session_token)])
def create_mapping(payload: MappingCreateRequest):
    if payload.gesture_id not in VALID_GESTURE_IDS:
        raise HTTPException(status_code=400, detail=f"Unsupported gesture_id: {payload.gesture_id}")
    if payload.action_id not in VALID_ACTION_IDS:
        raise HTTPException(status_code=400, detail=f"Unsupported action_id: {payload.action_id}")
    created = db.create_mapping(
        gesture_id=payload.gesture_id,
        action_id=payload.action_id,
        enabled=payload.enabled,
        description=payload.description,
    )
    pipeline.refresh_mappings()
    return created


@app.patch("/api/mappings/{mapping_id}", dependencies=[Depends(require_session_token)])
def update_mapping(mapping_id: int, payload: MappingUpdateRequest):
    updates = payload.model_dump(exclude_none=True)
    if "gesture_id" in updates and updates["gesture_id"] not in VALID_GESTURE_IDS:
        raise HTTPException(status_code=400, detail=f"Unsupported gesture_id: {updates['gesture_id']}")
    if "action_id" in updates and updates["action_id"] not in VALID_ACTION_IDS:
        raise HTTPException(status_code=400, detail=f"Unsupported action_id: {updates['action_id']}")
    updated = db.update_mapping(mapping_id, updates)
    if not updated:
        raise HTTPException(status_code=404, detail="Mapping not found")
    pipeline.refresh_mappings()
    return updated


@app.delete("/api/mappings/{mapping_id}", dependencies=[Depends(require_session_token)])
def delete_mapping(mapping_id: int):
    deleted = db.delete_mapping(mapping_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Mapping not found")
    pipeline.refresh_mappings()
    return {"deleted": True, "id": mapping_id}


@app.post("/api/mappings/reset", dependencies=[Depends(require_session_token)])
def reset_mappings():
    mappings = db.reset_mappings()
    pipeline.refresh_mappings()
    return {"mappings": mappings}


# ------------------------------------------------------------------
# Activity History
# ------------------------------------------------------------------

@app.get("/api/history")
def get_history(limit: int = 100):
    return {"logs": db.get_activity_logs(limit=limit)}


@app.delete("/api/history", dependencies=[Depends(require_session_token)])
def clear_history():
    db.clear_activity_logs()
    return {"cleared": True}


# ------------------------------------------------------------------
# Optional Modules (Eye Tracking & Voice Control - disabled by default)
# ------------------------------------------------------------------

@app.post("/api/modules/eye-tracking", dependencies=[Depends(require_session_token)])
def toggle_eye_tracking(payload: OptionalModuleToggleRequest):
    result = pipeline.eye_tracking.set_enabled(payload.enabled)
    db.update_settings({"eye_tracking_enabled": bool(result["enabled"])})
    pipeline.refresh_settings()
    return result


@app.post("/api/modules/voice-control", dependencies=[Depends(require_session_token)])
def toggle_voice_control(payload: OptionalModuleToggleRequest):
    result = pipeline.voice_control.set_enabled(payload.enabled)
    db.update_settings({"voice_control_enabled": bool(result["enabled"])})
    pipeline.refresh_settings()
    return result


# ------------------------------------------------------------------
# Owner Face Lock (Local Face Recognition - YuNet + SFace)
# ------------------------------------------------------------------

@app.get("/api/face-lock")
def get_face_lock_status():
    enabled = bool(db.get_settings().get("face_lock_enabled", False))
    return pipeline.face_lock.get_status(enabled=enabled)


@app.post("/api/face-lock/enroll", dependencies=[Depends(require_session_token)])
def enroll_owner_face():
    result = pipeline.enroll_owner_face(label="Owner")
    if not result["ok"]:
        raise HTTPException(status_code=400, detail=result["message"])
    return result


@app.post("/api/face-lock/toggle", dependencies=[Depends(require_session_token)])
def toggle_face_lock(payload: OptionalModuleToggleRequest):
    db.update_settings({"face_lock_enabled": payload.enabled})
    pipeline.refresh_settings()
    return pipeline.face_lock.get_status(enabled=payload.enabled)


@app.delete("/api/face-lock", dependencies=[Depends(require_session_token)])
def clear_owner_face():
    return pipeline.clear_owner_face()


# ------------------------------------------------------------------
# Shared Camera MJPEG Stream
# ------------------------------------------------------------------

async def _mjpeg_generator() -> AsyncGenerator[bytes, None]:
    while True:
        jpeg = pipeline.camera.get_processed_jpeg()
        if not jpeg:
            jpeg = pipeline.camera.build_status_frame("Initializing Camera...")
        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n"
        )
        await asyncio.sleep(0.035)


@app.get("/api/video/stream")
async def video_stream():
    return StreamingResponse(
        _mjpeg_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


# ------------------------------------------------------------------
# Real-time WebSocket Telemetry (with origin validation & auto-stop)
# ------------------------------------------------------------------

active_clients: set[WebSocket] = set()


@app.websocket("/ws/status")
async def websocket_status(ws: WebSocket):
    origin = ws.headers.get("origin")
    if not session_auth.verify_origin(origin):
        await ws.close(code=1008)
        return

    await ws.accept()
    active_clients.add(ws)
    try:
        while True:
            await ws.send_json(pipeline.get_status())
            await asyncio.sleep(0.06)
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.debug("WebSocket error: %s", exc)
    finally:
        active_clients.discard(ws)
        # Safety: stop OS actions if all frontend windows disconnect
        if not active_clients and pipeline.get_status()["control_active"]:
            logger.info("All frontend clients disconnected; stopping OS control for safety.")
            pipeline.stop_control(reason="frontend_disconnect")
