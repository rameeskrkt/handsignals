import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, "..");

const venvPython = path.join(rootDir, "backend", ".venv", "Scripts", "python.exe");
const pythonCmd = fs.existsSync(venvPython) ? venvPython : "python";
const npmCmd = process.platform === "win32" ? "npm.cmd" : "npm";

console.log("\n===================================================");
console.log("  AirPilot - Real-Time Hand Gesture Control");
console.log("  Frontend: http://localhost:5173");
console.log("  Backend:  http://127.0.0.1:8000");
console.log("  Emergency Stop: Ctrl + Alt + Q");
console.log("===================================================\n");

const backend = spawn(
  pythonCmd,
  ["-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000"],
  {
    cwd: rootDir,
    stdio: "inherit",
    shell: false,
  }
);

const frontend = spawn(
  npmCmd,
  ["--prefix", "frontend", "run", "dev"],
  {
    cwd: rootDir,
    stdio: "inherit",
    shell: process.platform === "win32",
  }
);

function shutdown() {
  console.log("\n[AirPilot] Shutting down backend and frontend...");
  if (!backend.killed) backend.kill("SIGTERM");
  if (!frontend.killed) frontend.kill("SIGTERM");
  setTimeout(() => process.exit(0), 500);
}

process.on("SIGINT", shutdown);
process.on("SIGTERM", shutdown);

backend.on("exit", (code) => {
  if (code !== null && code !== 0) {
    console.error(`[AirPilot] Backend exited with code ${code}`);
  }
});

frontend.on("exit", (code) => {
  if (code !== null && code !== 0) {
    console.error(`[AirPilot] Frontend exited with code ${code}`);
  }
});
