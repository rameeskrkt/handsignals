# AirPilot — AI-Powered Hand Gesture Laptop Control

AirPilot is a real-time, local-first Windows application that lets you control your laptop using hand gestures through your built-in webcam — no cloud APIs, no paid services, and no footage ever recorded or uploaded.

## Quick Start

### Option 1: Single Command
```bash
npm run dev
```

### Option 2: Double-click Launcher (Windows)
Double-click `start.bat`.

**URLs:**
- **Frontend Dashboard:** http://localhost:5173
- **Backend API:** http://127.0.0.1:8000
- **Emergency Stop Hotkey:** `Ctrl + Alt + Q`

## Architecture

- **Frontend:** React 18, Vite, Tailwind CSS, Framer Motion, Lucide React
- **Backend:** Python 3.14, FastAPI, WebSocket (live telemetry), MJPEG (shared camera feed), SQLite (persistent settings, mappings, calibration, history)
- **Vision & Automation:** OpenCV, MediaPipe Hand Landmarker (`backend/models/hand_landmarker.task`), PyAutoGUI (`FAILSAFE=True`), Pycaw (Windows audio volume/mute), Pynput (global `Ctrl+Alt+Q` emergency stop)

## Project Structure

```
frontend/           React + Vite + Tailwind dark glassmorphic dashboard
backend/
  main.py           FastAPI app, REST routes, WebSocket & MJPEG streaming
  config.py         Defaults, modes, safe actions, localhost CORS allowlist
  camera/           Single shared thread-safe OpenCV camera capture service
  gestures/         MediaPipe 21-landmark detector, smoother & state machine
  controllers/      Mouse, keyboard, volume (Pycaw), media, allowlisted actions
  database/         SQLite persistence (settings, mappings, calibration, logs)
  models/           Pydantic schemas & MediaPipe hand_landmarker.task model
  services/         Pipeline orchestrator, session token, hotkey, optional eye/voice
  tests/            Automated pytest suite (synthetic 21-landmark hands + API)
scripts/dev.mjs     Starts both FastAPI backend and Vite frontend together
start.bat           One-click Windows launcher
```

## Gesture Usage Guide

Only one control mode is active at a time to prevent accidental conflicts. **Laptop control is always OFF on startup** — click **Start Control** when ready.

### Mouse Control Mode
- **Index finger move:** Move cursor smoothly
- **Thumb + index pinch:** Left click
- **Double pinch (quick tap):** Double click
- **Thumb + middle pinch:** Right click
- **Hold pinch & move:** Drag and drop (release pinch to drop; auto-releases if hand disappears)
- **Two fingers raised + move up/down:** Scroll up / down

### Media Control Mode
- **Open palm (hold 1s):** Play / Pause
- **Closed fist (hold 1s):** Mute / Unmute
- **Thumbs up / down:** Volume up / down
- **Swipe right / left:** Next / Previous track

### Presentation Mode
- **Swipe right / left:** Next / Previous slide
- **Three fingers raised:** Start slideshow (`F5`)
- **Closed fist (hold 1s):** Exit slideshow (`Esc`)

### Custom Gesture Mode & Gesture Practice Mode
- **Custom Mode:** Executes your SQLite-saved gesture-to-action mappings (only allowlisted safe actions such as Calculator, Notepad, Chrome, media keys, and clicks).
- **Practice Mode:** Detects gestures live without executing any OS actions.

## Security & Safety

- Backend binds to `127.0.0.1` only.
- CORS and WebSocket origins restricted to `http://localhost:5173` and `http://127.0.0.1:5173`.
- Protected control endpoints require the ephemeral `X-AirPilot-Token` session header.
- `PyAutoGUI.FAILSAFE = True` (slamming cursor to a screen corner aborts PyAutoGUI).
- Automatic OS control stop when all frontend tabs disconnect.
- Automatic mouse button release whenever hand tracking is lost.
- Global `Ctrl + Alt + Q` emergency stop.
- Never records, stores, or uploads webcam images.

## Optional Modules (Disabled by Default)

- **Eye Tracking:** Requires placing the official MediaPipe `face_landmarker.task` in `backend/models/`.
- **Offline Voice Control:** Requires installing `vosk` and downloading a local Vosk acoustic model.

## Running Automated Tests

```bash
npm test
```

## Troubleshooting

- **Camera Offline:** Ensure no other app (Zoom, Teams, Camera app) is holding the webcam, and enable **Windows Settings → Privacy & security → Camera → Let desktop apps access your camera**. You can also switch the webcam device index under **Settings → Camera Configuration**.
- **MediaPipe model missing:** Run `backend\.venv\Scripts\python.exe -c "from backend.gestures.landmarks import ensure_hand_model; ensure_hand_model()"`.
- **Reinstalling Python dependencies:** `backend\.venv\Scripts\pip install -r backend\requirements.txt`.
