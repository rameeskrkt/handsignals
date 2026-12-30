import { FilesetResolver, HandLandmarker } from "@mediapipe/tasks-vision";

const WASM_CDN =
  "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.5.0/wasm";
const HAND_MODEL_URL =
  "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task";

// Standard MediaPipe 21-landmark indices
const WRIST = 0;
const THUMB_IP = 3;
const THUMB_TIP = 4;
const THUMB_MCP = 2;
const INDEX_MCP = 5;
const INDEX_PIP = 6;
const INDEX_TIP = 8;
const MIDDLE_MCP = 9;
const MIDDLE_PIP = 10;
const MIDDLE_TIP = 12;
const RING_MCP = 13;
const RING_PIP = 14;
const RING_TIP = 16;
const PINKY_MCP = 17;
const PINKY_PIP = 18;
const PINKY_TIP = 20;

export const HAND_CONNECTIONS = [
  [0, 1], [1, 2], [2, 3], [3, 4],
  [0, 5], [5, 6], [6, 7], [7, 8],
  [5, 9], [9, 10], [10, 11], [11, 12],
  [9, 13], [13, 14], [14, 15], [15, 16],
  [13, 17], [0, 17], [17, 18], [18, 19], [19, 20],
];

export const FINGERTIP_IDS = new Set([4, 8, 12, 16, 20]);

function dist2d(a, b) {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

function dist3d(a, b) {
  return Math.hypot(a.x - b.x, a.y - b.y, ((a.z || 0) - (b.z || 0)) * 0.6);
}

let cachedPromise = null;

export async function getBrowserHandLandmarker() {
  if (cachedPromise) return cachedPromise;
  cachedPromise = (async () => {
    const vision = await FilesetResolver.forVisionTasks(WASM_CDN);
    try {
      return await HandLandmarker.createFromOptions(vision, {
        baseOptions: {
          modelAssetPath: HAND_MODEL_URL,
          delegate: "GPU",
        },
        runningMode: "VIDEO",
        numHands: 2,
        minHandDetectionConfidence: 0.5,
        minHandPresenceConfidence: 0.5,
        minTrackingConfidence: 0.5,
      });
    } catch {
      return await HandLandmarker.createFromOptions(vision, {
        baseOptions: {
          modelAssetPath: HAND_MODEL_URL,
          delegate: "CPU",
        },
        runningMode: "VIDEO",
        numHands: 2,
        minHandDetectionConfidence: 0.5,
        minHandPresenceConfidence: 0.5,
        minTrackingConfidence: 0.5,
      });
    }
  })().catch((err) => {
    cachedPromise = null;
    throw err;
  });
  return cachedPromise;
}

export function classifyBrowserHand(landmarks, pinchThreshold = 0.36) {
  if (!landmarks || landmarks.length < 21) {
    return {
      gesture: "none",
      fingerStates: [false, false, false, false, false],
      pinchDistance: 1,
      pointer: null,
    };
  }

  const palmLen = dist2d(landmarks[WRIST], landmarks[MIDDLE_MCP]);
  const palmW = dist2d(landmarks[INDEX_MCP], landmarks[PINKY_MCP]);
  const handScale = Math.max(0.06, (palmLen + palmW) * 0.5);

  const thumbExt =
    dist2d(landmarks[THUMB_TIP], landmarks[PINKY_MCP]) >
    dist2d(landmarks[THUMB_IP], landmarks[PINKY_MCP]) + 0.16 * handScale;

  const isExt = (tip, pip, mcp) => {
    const tipWrist = dist2d(landmarks[tip], landmarks[WRIST]);
    const pipWrist = dist2d(landmarks[pip], landmarks[WRIST]);
    return (
      landmarks[tip].y < landmarks[pip].y - 0.06 * handScale ||
      (tipWrist > pipWrist + 0.25 * handScale &&
        tipWrist > dist2d(landmarks[mcp], landmarks[WRIST]) + 0.3 * handScale)
    );
  };

  const fingers = [
    thumbExt,
    isExt(INDEX_TIP, INDEX_PIP, INDEX_MCP),
    isExt(MIDDLE_TIP, MIDDLE_PIP, MIDDLE_MCP),
    isExt(RING_TIP, RING_PIP, RING_MCP),
    isExt(PINKY_TIP, PINKY_PIP, PINKY_MCP),
  ];

  const [thumb, index, middle, ring, pinky] = fingers;
  const countNonThumb = [index, middle, ring, pinky].filter(Boolean).length;

  const pinchIdx = dist3d(landmarks[THUMB_TIP], landmarks[INDEX_TIP]) / handScale;
  const pinchMid = dist3d(landmarks[THUMB_TIP], landmarks[MIDDLE_TIP]) / handScale;

  let gesture = "none";

  // Check pinches first when fingers aren't forming a tight closed fist
  if (countNonThumb >= 1 || pinchIdx < 0.34) {
    if (pinchIdx < pinchThreshold && pinchIdx <= pinchMid) {
      gesture = "pinch_index";
    } else if (pinchMid < pinchThreshold && pinchMid < pinchIdx) {
      gesture = "pinch_middle";
    }
  }

  if (gesture === "none") {
    if (thumb && countNonThumb === 0) {
      const dy = landmarks[THUMB_TIP].y - landmarks[THUMB_MCP].y;
      if (dy < -0.38 * handScale) gesture = "thumbs_up";
      else if (dy > 0.38 * handScale) gesture = "thumbs_down";
      else gesture = "closed_fist";
    } else if (countNonThumb === 0) {
      gesture = "closed_fist";
    } else if (thumb && countNonThumb === 4) {
      gesture = "open_palm";
    } else if (!thumb && countNonThumb === 4) {
      gesture = "four_fingers";
    } else if (index && middle && ring && !pinky) {
      gesture = "three_fingers";
    } else if (index && middle && !ring && !pinky) {
      gesture = "two_fingers";
    } else if (index && !middle && !ring && !pinky) {
      gesture = "index_move";
    }
  }

  return {
    gesture,
    fingerStates: fingers,
    pinchDistance: Number(pinchIdx.toFixed(3)),
    pointer: { x: landmarks[INDEX_TIP].x, y: landmarks[INDEX_TIP].y },
  };
}

export function drawBrowserOverlay(ctx, width, height, options) {
  const {
    hands = [],
    showLandmarks = true,
    showActiveRegion = true,
    region = [0.14, 0.86, 0.14, 0.84],
    mirror = true,
    primaryGesture = "none",
  } = options;

  ctx.clearRect(0, 0, width, height);

  // Active tracking region box
  if (showActiveRegion) {
    const [left, right, top, bottom] = region;
    const x1 = left * width;
    const y1 = top * height;
    const x2 = right * width;
    const y2 = bottom * height;
    const corner = 18;

    ctx.strokeStyle = "rgba(34, 211, 238, 0.38)";
    ctx.lineWidth = 1.5;
    ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);

    ctx.strokeStyle = "#22d3ee";
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    // Top-left
    ctx.moveTo(x1, y1 + corner);
    ctx.lineTo(x1, y1);
    ctx.lineTo(x1 + corner, y1);
    // Top-right
    ctx.moveTo(x2 - corner, y1);
    ctx.lineTo(x2, y1);
    ctx.lineTo(x2, y1 + corner);
    // Bottom-left
    ctx.moveTo(x1, y2 - corner);
    ctx.lineTo(x1, y2);
    ctx.lineTo(x1 + corner, y2);
    // Bottom-right
    ctx.moveTo(x2 - corner, y2);
    ctx.lineTo(x2, y2);
    ctx.lineTo(x2, y2 - corner);
    ctx.stroke();
  }

  if (showLandmarks && hands.length > 0) {
    hands.forEach((hand) => {
      const lm = hand.landmarks;
      if (!lm || lm.length < 21) return;
      const isRight = hand.handedness === "Right";
      const lineColor = isRight
        ? "rgba(34, 211, 238, 0.85)"
        : "rgba(167, 139, 250, 0.85)";
      const tipColor = isRight ? "#22d3ee" : "#c084fc";

      const pts = lm.map((p) => ({
        x: (mirror ? 1 - p.x : p.x) * width,
        y: p.y * height,
      }));

      ctx.strokeStyle = lineColor;
      ctx.lineWidth = 2.4;
      ctx.beginPath();
      for (const [a, b] of HAND_CONNECTIONS) {
        ctx.moveTo(pts[a].x, pts[a].y);
        ctx.lineTo(pts[b].x, pts[b].y);
      }
      ctx.stroke();

      pts.forEach((pt, idx) => {
        if (FINGERTIP_IDS.has(idx)) {
          ctx.fillStyle = tipColor;
          ctx.beginPath();
          ctx.arc(pt.x, pt.y, 5.5, 0, Math.PI * 2);
          ctx.fill();
          ctx.strokeStyle = tipColor;
          ctx.lineWidth = 1.5;
          ctx.beginPath();
          ctx.arc(pt.x, pt.y, 9, 0, Math.PI * 2);
          ctx.stroke();
        } else {
          ctx.fillStyle = "#e2e8f0";
          ctx.beginPath();
          ctx.arc(pt.x, pt.y, 3, 0, Math.PI * 2);
          ctx.fill();
        }
      });
    });
  }

  if (primaryGesture && primaryGesture !== "none") {
    const label = primaryGesture.replace(/_/g, " ").toUpperCase();
    ctx.font = "600 12px Inter, Segoe UI, sans-serif";
    const textW = ctx.measureText(label).width;
    ctx.fillStyle = "rgba(10, 12, 22, 0.82)";
    ctx.fillRect(14, height - 42, textW + 22, 28);
    ctx.strokeStyle = "rgba(34, 211, 238, 0.45)";
    ctx.lineWidth = 1;
    ctx.strokeRect(14, height - 42, textW + 22, 28);
    ctx.fillStyle = "#22d3ee";
    ctx.fillText(label, 25, height - 23);
  }
}
