import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Camera,
  CameraOff,
  Hand,
  Loader2,
  RefreshCw,
  Sun,
} from "lucide-react";
import { VIDEO_STREAM_URL } from "../services/api";
import {
  classifyBrowserHand,
  drawBrowserOverlay,
  getBrowserHandLandmarker,
} from "../utils/browserHandTracker";

export default function CameraFeed({
  status,
  settings = null,
  large = false,
  cameraMode = "backend",
  onBrowserTelemetry,
  onEnableBrowserCamera,
}) {
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const probeCanvasRef = useRef(null);
  const streamRef = useRef(null);
  const rafRef = useRef(null);
  const lastVideoTimeRef = useRef(-1);
  const fpsCounterRef = useRef({ frames: 0, start: performance.now(), fps: 0 });
  const settingsRef = useRef(settings);
  const telemetryCbRef = useRef(onBrowserTelemetry);

  const [browserCamState, setBrowserCamState] = useState("idle"); // idle | starting | active | error
  const [browserCamError, setBrowserCamError] = useState(null);
  const [modelState, setModelState] = useState("idle"); // idle | loading | ready | error

  useEffect(() => {
    settingsRef.current = settings;
  }, [settings]);

  useEffect(() => {
    telemetryCbRef.current = onBrowserTelemetry;
  }, [onBrowserTelemetry]);

  const stopBrowserCamera = useCallback(() => {
    if (rafRef.current) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setBrowserCamState("idle");
    if (telemetryCbRef.current) {
      telemetryCbRef.current({
        camera_connected: false,
        camera_error: null,
        hand_detected: false,
        gesture: "none",
        confidence: 0,
        fps: 0,
        landmarks: [],
        handedness: "Unknown",
        finger_states: [false, false, false, false, false],
        pinch_distance: 1,
        low_light: false,
        brightness: 0,
      });
    }
  }, []);

  const startBrowserCamera = useCallback(async () => {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      const msg =
        "Webcam API is unavailable in this browser. Open on HTTPS or localhost.";
      setBrowserCamError(msg);
      setBrowserCamState("error");
      telemetryCbRef.current?.({
        camera_connected: false,
        camera_error: msg,
        tracker_ready: false,
        tracker_mode: "unavailable",
      });
      return;
    }

    stopBrowserCamera();
    setBrowserCamState("starting");
    setBrowserCamError(null);

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          width: { ideal: 1280 },
          height: { ideal: 720 },
          facingMode: "user",
        },
        audio: false,
      });
      streamRef.current = stream;

      const video = videoRef.current;
      if (!video) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      video.srcObject = stream;
      await video.play();
      setBrowserCamState("active");
      telemetryCbRef.current?.({
        camera_connected: true,
        camera_error: null,
      });

      // Load MediaPipe HandLandmarker in the background so webcam video appears instantly
      setModelState("loading");
      let landmarker = null;
      try {
        landmarker = await getBrowserHandLandmarker();
        if (!streamRef.current) return;
        setModelState("ready");
        telemetryCbRef.current?.({
          tracker_ready: true,
          tracker_mode: "browser-wasm",
          tracker_error: null,
        });
      } catch (modelErr) {
        if (!streamRef.current) return;
        setModelState("error");
        telemetryCbRef.current?.({
          tracker_ready: false,
          tracker_mode: "unavailable",
          tracker_error: `Hand model failed to load: ${modelErr.message}`,
        });
      }

      if (!probeCanvasRef.current) {
        probeCanvasRef.current = document.createElement("canvas");
        probeCanvasRef.current.width = 64;
        probeCanvasRef.current.height = 48;
      }

      let lastEmit = 0;
      let lastBrightnessCheck = 0;
      let cachedBrightness = 128;

      const renderLoop = () => {
        if (!streamRef.current || !videoRef.current || !canvasRef.current) {
          return;
        }
        const vid = videoRef.current;
        const canvas = canvasRef.current;
        const cfg = settingsRef.current || {};
        const mirror = cfg.mirror_camera ?? true;
        const showLandmarks = cfg.show_landmarks ?? true;
        const showActiveRegion = cfg.show_active_region ?? true;
        const pinchThreshold = cfg.pinch_threshold ?? 0.36;
        const confThreshold = cfg.confidence_threshold ?? 0.65;
        const lowLightThreshold = cfg.low_light_threshold ?? 52;
        const region = [
          cfg.active_region_left ?? 0.14,
          cfg.active_region_right ?? 0.86,
          cfg.active_region_top ?? 0.14,
          cfg.active_region_bottom ?? 0.84,
        ];

        if (vid.readyState >= 2 && vid.videoWidth > 0) {
          if (
            canvas.width !== vid.videoWidth ||
            canvas.height !== vid.videoHeight
          ) {
            canvas.width = vid.videoWidth;
            canvas.height = vid.videoHeight;
          }

          const now = performance.now();
          let detectedHands = [];

          if (landmarker && vid.currentTime !== lastVideoTimeRef.current) {
            lastVideoTimeRef.current = vid.currentTime;
            try {
              const res = landmarker.detectForVideo(vid, now);
              if (res.landmarks && res.landmarks.length > 0) {
                detectedHands = res.landmarks
                  .map((lm, i) => {
                    const cat = res.handednesses?.[i]?.[0];
                    const score = cat?.score ?? 0.85;
                    // Unmirrored <video> passed to MediaPipe matches user's real handedness directly
                    const handedness = cat?.categoryName || "Unknown";
                    return { landmarks: lm, confidence: score, handedness };
                  })
                  .filter((h) => h.confidence >= confThreshold);
              }
            } catch {
              // ignore transient inference frame error
            }
          }

          // Sample average brightness roughly twice per second for low-light warnings
          if (now - lastBrightnessCheck > 500 && probeCanvasRef.current) {
            lastBrightnessCheck = now;
            const pctx = probeCanvasRef.current.getContext("2d", {
              willReadFrequently: true,
            });
            if (pctx) {
              pctx.drawImage(vid, 0, 0, 64, 48);
              const data = pctx.getImageData(0, 0, 64, 48).data;
              let sum = 0;
              for (let i = 0; i < data.length; i += 16) {
                sum += (data[i] + data[i + 1] + data[i + 2]) / 3;
              }
              cachedBrightness = sum / (data.length / 16);
            }
          }

          const primary = detectedHands[0] || null;
          const classified = primary
            ? classifyBrowserHand(primary.landmarks, pinchThreshold)
            : {
                gesture: "none",
                fingerStates: [false, false, false, false, false],
                pinchDistance: 1,
                pointer: null,
              };

          const ctx = canvas.getContext("2d");
          if (ctx) {
            drawBrowserOverlay(ctx, canvas.width, canvas.height, {
              hands: detectedHands,
              showLandmarks,
              showActiveRegion,
              region,
              mirror,
              primaryGesture: classified.gesture,
            });
          }

          const counter = fpsCounterRef.current;
          counter.frames += 1;
          if (now - counter.start >= 500) {
            counter.fps = (counter.frames * 1000) / (now - counter.start);
            counter.frames = 0;
            counter.start = now;
          }

          if (now - lastEmit >= 75 && telemetryCbRef.current) {
            lastEmit = now;
            const screenW = window.screen.width || 1920;
            const screenH = window.screen.height || 1080;
            const px = classified.pointer
              ? mirror
                ? 1 - classified.pointer.x
                : classified.pointer.x
              : 0.5;
            const py = classified.pointer ? classified.pointer.y : 0.5;

            telemetryCbRef.current({
              camera_connected: true,
              camera_error: null,
              hand_detected: Boolean(primary),
              handedness: primary ? primary.handedness : "Unknown",
              confidence: primary ? Number(primary.confidence.toFixed(3)) : 0,
              gesture: classified.gesture,
              finger_states: classified.fingerStates,
              pinch_distance: classified.pinchDistance,
              fps: Number(counter.fps.toFixed(1)),
              brightness: Number(cachedBrightness.toFixed(1)),
              low_light: cachedBrightness < lowLightThreshold,
              cursor: [
                Math.max(0, Math.min(screenW - 1, Math.round(px * screenW))),
                Math.max(0, Math.min(screenH - 1, Math.round(py * screenH))),
              ],
              landmarks: primary
                ? primary.landmarks.map((p) => ({
                    x: Number((mirror ? 1 - p.x : p.x).toFixed(4)),
                    y: Number(p.y.toFixed(4)),
                    z: Number((p.z || 0).toFixed(4)),
                  }))
                : [],
            });
          }
        }

        rafRef.current = requestAnimationFrame(renderLoop);
      };

      rafRef.current = requestAnimationFrame(renderLoop);
    } catch (err) {
      let msg = err?.message || "Could not access webcam.";
      if (err?.name === "NotAllowedError") {
        msg =
          "Camera permission denied. Allow webcam access in your browser address bar and click Retry.";
      } else if (err?.name === "NotFoundError") {
        msg = "No webcam detected on this device.";
      } else if (err?.name === "NotReadableError") {
        msg =
          "Webcam is currently in use by another app. Close it and click Retry.";
      }
      setBrowserCamError(msg);
      setBrowserCamState("error");
      telemetryCbRef.current?.({
        camera_connected: false,
        camera_error: msg,
        hand_detected: false,
        gesture: "none",
        fps: 0,
      });
    }
  }, [stopBrowserCamera]);

  // Auto-start browser camera when running in browser mode; always release when leaving
  useEffect(() => {
    if (cameraMode === "browser") {
      startBrowserCamera();
    } else {
      stopBrowserCamera();
    }
    return () => {
      stopBrowserCamera();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cameraMode]);

  const mirror = settings?.mirror_camera ?? true;

  return (
    <div
      className={`relative overflow-hidden rounded-2xl border border-slate-800/90 bg-void ${
        large ? "aspect-video min-h-[420px]" : "aspect-video min-h-[320px]"
      }`}
    >
      {cameraMode === "browser" ? (
        <>
          <video
            ref={videoRef}
            playsInline
            muted
            autoPlay
            className={`h-full w-full object-cover ${
              mirror ? "-scale-x-100" : ""
            }`}
          />
          <canvas
            ref={canvasRef}
            className="pointer-events-none absolute inset-0 h-full w-full object-cover"
          />

          {/* Overlay when browser camera is idle, loading, or blocked */}
          {browserCamState !== "active" && (
            <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-void/90 px-6 text-center">
              {browserCamState === "starting" ? (
                <>
                  <Loader2 className="h-9 w-9 animate-spin text-cyan-400" />
                  <div className="text-sm font-medium text-slate-200">
                    Starting webcam...
                  </div>
                  <div className="text-xs text-slate-400">
                    Please click &ldquo;Allow&rdquo; if your browser asks for
                    camera permission.
                  </div>
                </>
              ) : (
                <>
                  <div className="flex h-14 w-14 items-center justify-center rounded-2xl border border-cyan-400/30 bg-cyan-500/10">
                    {browserCamState === "error" ? (
                      <CameraOff className="h-7 w-7 text-rose-400" />
                    ) : (
                      <Camera className="h-7 w-7 text-cyan-400" />
                    )}
                  </div>
                  <div className="text-sm font-semibold text-white">
                    {browserCamState === "error"
                      ? "Camera Could Not Start"
                      : "Browser Camera Ready"}
                  </div>
                  <p className="max-w-md text-xs text-slate-400">
                    {browserCamError ||
                      "Turn on your webcam to preview live 21-point hand tracking directly inside your browser."}
                  </p>
                  <button
                    onClick={startBrowserCamera}
                    className="mt-1 inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-violet-500 px-4 py-2 text-xs font-semibold text-void shadow-cyan transition hover:brightness-110"
                  >
                    {browserCamState === "error" ? (
                      <>
                        <RefreshCw className="h-3.5 w-3.5" />
                        Retry Camera
                      </>
                    ) : (
                      <>
                        <Camera className="h-3.5 w-3.5" />
                        Turn On Camera
                      </>
                    )}
                  </button>
                </>
              )}
            </div>
          )}
        </>
      ) : (
        <>
          <img
            src={VIDEO_STREAM_URL}
            alt="AirPilot live webcam stream with hand skeleton overlay"
            className="h-full w-full object-cover"
          />
          {!status.camera_connected && onEnableBrowserCamera && (
            <div className="absolute inset-x-0 bottom-4 flex justify-center px-4">
              <button
                onClick={onEnableBrowserCamera}
                className="inline-flex items-center gap-2 rounded-xl border border-cyan-400/40 bg-void/85 px-4 py-2 text-xs font-semibold text-cyan-200 backdrop-blur-md transition hover:bg-cyan-500/20"
              >
                <Camera className="h-3.5 w-3.5 text-cyan-400" />
                Turn On Browser Camera
              </button>
            </div>
          )}
        </>
      )}

      {/* Top status HUD */}
      <div className="pointer-events-none absolute inset-x-3 top-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium backdrop-blur-md border ${
              status.camera_connected
                ? "bg-emerald-500/15 text-emerald-300 border-emerald-400/30"
                : "bg-rose-500/15 text-rose-300 border-rose-400/30"
            }`}
          >
            {status.camera_connected ? (
              <>
                <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
                {cameraMode === "browser" ? "Browser Camera" : "Live Feed"}
              </>
            ) : (
              <>
                <CameraOff className="h-3.5 w-3.5" />
                Camera Offline
              </>
            )}
          </span>

          <span className="inline-flex items-center gap-1.5 rounded-full bg-void/75 px-3 py-1 text-xs font-medium text-cyan-300 border border-cyan-400/30 backdrop-blur-md">
            <Hand className="h-3.5 w-3.5" />
            {status.hand_detected
              ? `${status.handedness} Hand (${Math.round(
                  status.confidence * 100
                )}%)`
              : "No Hand"}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <span className="rounded-full bg-void/75 px-2.5 py-1 text-xs font-mono text-slate-200 border border-slate-700/80 backdrop-blur-md">
            {status.fps.toFixed(1)} FPS
          </span>
          {cameraMode === "browser" && browserCamState === "active" && (
            <button
              onClick={stopBrowserCamera}
              className="pointer-events-auto rounded-full bg-void/80 px-2.5 py-1 text-xs font-medium text-slate-300 border border-slate-700/80 backdrop-blur-md hover:border-rose-400/50 hover:text-rose-300"
            >
              Stop
            </button>
          )}
          {status.control_active && (
            <span className="rounded-full bg-cyan-500/20 px-2.5 py-1 text-xs font-semibold text-cyan-300 border border-cyan-400/40 backdrop-blur-md">
              CONTROL LIVE
            </span>
          )}
        </div>
      </div>

      {/* Browser model loading badge */}
      {cameraMode === "browser" &&
        browserCamState === "active" &&
        modelState === "loading" && (
          <div className="pointer-events-none absolute bottom-3 right-3 inline-flex items-center gap-2 rounded-xl bg-void/85 px-3 py-1.5 text-xs font-medium text-cyan-200 border border-cyan-400/30 backdrop-blur-md">
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
            Loading hand tracker...
          </div>
        )}

      {/* Low light warning */}
      {status.low_light && status.camera_connected && (
        <div className="pointer-events-none absolute bottom-3 left-3 inline-flex items-center gap-2 rounded-xl bg-amber-500/20 px-3 py-1.5 text-xs font-medium text-amber-200 border border-amber-400/40 backdrop-blur-md">
          <Sun className="h-3.5 w-3.5" />
          Low light detected — improve lighting for better tracking accuracy
        </div>
      )}

      {/* Tracker missing warning */}
      {!status.tracker_ready && modelState !== "loading" && (
        <div className="pointer-events-none absolute bottom-3 right-3 inline-flex items-center gap-2 rounded-xl bg-rose-500/20 px-3 py-1.5 text-xs font-medium text-rose-200 border border-rose-400/40 backdrop-blur-md">
          <AlertTriangle className="h-3.5 w-3.5" />
          Hand model unavailable
        </div>
      )}
    </div>
  );
}
