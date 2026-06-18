#!/usr/bin/env python3
"""
Remote Camera Preview and Capture

概要:
    GUIのない環境でUSBカメラ映像をHTTP配信し、ローカルPCのブラウザから
    プレビューとキャリブレーション画像の保存を行います。

使用例:
    python3 remote_camera_preview.py \
        --width 1280 \
        --height 720 \
        --fps 30 \
        --host 0.0.0.0 \
        --port 8080

ブラウザ:
    http://<device-ip>:8080
"""

import argparse
import signal
import threading
import time
from datetime import datetime
from pathlib import Path

import cv2
from flask import Flask, Response, jsonify, render_template_string, request


PAGE_TEMPLATE = """
<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Camera Preview</title>
  <style>
    :root {
      color-scheme: dark;
      --bg: #111417;
      --panel: #1b2025;
      --text: #eef3f6;
      --muted: #9daab3;
      --accent: #30b47b;
      --danger: #e15f5f;
      --border: #323a42;
    }

    * {
      box-sizing: border-box;
    }

    body {
      margin: 0;
      min-height: 100vh;
      background: var(--bg);
      color: var(--text);
      font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }

    header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      padding: 14px 18px;
      border-bottom: 1px solid var(--border);
      background: #15191d;
    }

    h1 {
      margin: 0;
      font-size: 18px;
      font-weight: 650;
      letter-spacing: 0;
    }

    .meta {
      color: var(--muted);
      font-size: 13px;
      text-align: right;
    }

    main {
      display: grid;
      grid-template-columns: minmax(0, 1fr) 300px;
      gap: 16px;
      padding: 16px;
      min-height: calc(100vh - 58px);
    }

    .preview {
      display: grid;
      place-items: center;
      min-width: 0;
      background: #07090a;
      border: 1px solid var(--border);
      border-radius: 8px;
      overflow: hidden;
    }

    .preview img {
      display: block;
      width: 100%;
      height: 100%;
      max-height: calc(100vh - 92px);
      object-fit: contain;
    }

    aside {
      display: flex;
      flex-direction: column;
      gap: 12px;
    }

    .panel {
      padding: 14px;
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 8px;
    }

    .row {
      display: flex;
      justify-content: space-between;
      gap: 12px;
      padding: 7px 0;
      border-bottom: 1px solid rgba(255,255,255,0.06);
      font-size: 14px;
    }

    .row:last-child {
      border-bottom: 0;
    }

    .label {
      color: var(--muted);
    }

    button {
      width: 100%;
      min-height: 44px;
      border: 0;
      border-radius: 8px;
      background: var(--accent);
      color: #06120c;
      font-size: 15px;
      font-weight: 700;
      cursor: pointer;
    }

    button:disabled {
      cursor: progress;
      opacity: 0.7;
    }

    .status {
      min-height: 44px;
      color: var(--muted);
      font-size: 14px;
      line-height: 1.45;
      overflow-wrap: anywhere;
    }

    .error {
      color: var(--danger);
    }

    @media (max-width: 820px) {
      header {
        align-items: flex-start;
        flex-direction: column;
      }

      .meta {
        text-align: left;
      }

      main {
        grid-template-columns: 1fr;
      }

      .preview img {
        height: auto;
        max-height: 70vh;
      }
    }
  </style>
</head>
<body>
  <header>
    <h1>Camera Preview</h1>
    <div class="meta">{{ actual_width }}x{{ actual_height }} / {{ fps }}fps / camera {{ camera_index }}</div>
  </header>
  <main>
    <section class="preview">
      <img src="/video_feed" alt="camera preview">
    </section>
    <aside>
      <section class="panel">
        <div class="row"><span class="label">Output</span><span>{{ outdir }}</span></div>
        <div class="row"><span class="label">Name</span><span>{{ name }}</span></div>
        <div class="row"><span class="label">Actual FPS</span><span id="fps">--</span></div>
      </section>
      <section class="panel">
        <button id="capture" type="button">Capture</button>
        <p id="status" class="status">Ready</p>
      </section>
    </aside>
  </main>
  <script>
    const button = document.getElementById("capture");
    const statusText = document.getElementById("status");
    const fpsText = document.getElementById("fps");

    button.addEventListener("click", async () => {
      button.disabled = true;
      statusText.className = "status";
      statusText.textContent = "Saving...";

      try {
        const response = await fetch("/capture", { method: "POST" });
        const result = await response.json();

        if (!response.ok || !result.ok) {
          throw new Error(result.error || "capture failed");
        }

        statusText.textContent = `Saved: ${result.path}`;
      } catch (error) {
        statusText.className = "status error";
        statusText.textContent = error.message;
      } finally {
        button.disabled = false;
      }
    });

    async function refreshStatus() {
      try {
        const response = await fetch("/status");
        const result = await response.json();
        fpsText.textContent = result.actual_fps.toFixed(2);
      } catch (_) {
        fpsText.textContent = "--";
      }
    }

    setInterval(refreshStatus, 1000);
    refreshStatus();
  </script>
</body>
</html>
"""


class Camera:
    def __init__(self, camera_index, width, height, fps):
        self.camera_index = camera_index
        self.requested_width = width
        self.requested_height = height
        self.requested_fps = fps
        self.lock = threading.Lock()
        self.running = False
        self.frame = None
        self.frame_count = 0
        self.started_at = None
        self.thread = None

        self.cap = cv2.VideoCapture(camera_index, cv2.CAP_V4L2)
        if not self.cap.isOpened():
            self.cap = cv2.VideoCapture(camera_index)

        if not self.cap.isOpened():
            raise RuntimeError("Failed to open camera.")

        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self.cap.set(cv2.CAP_PROP_FPS, fps)

        self.actual_width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.actual_height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        self.actual_camera_fps = self.cap.get(cv2.CAP_PROP_FPS)

    def start(self):
        self.running = True
        self.started_at = time.time()
        self.thread = threading.Thread(target=self._update, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join(timeout=2)
        self.cap.release()

    def _update(self):
        while self.running:
            ret, frame = self.cap.read()
            if not ret:
                time.sleep(0.05)
                continue

            with self.lock:
                self.frame = frame.copy()
                self.frame_count += 1

    def get_frame(self):
        with self.lock:
            if self.frame is None:
                return None
            return self.frame.copy()

    def actual_stream_fps(self):
        if not self.started_at:
            return 0.0

        elapsed = time.time() - self.started_at
        if elapsed <= 0:
            return 0.0

        with self.lock:
            return self.frame_count / elapsed


def create_app(camera, outdir, name, jpeg_quality):
    app = Flask(__name__)
    outdir.mkdir(parents=True, exist_ok=True)

    @app.get("/")
    def index():
        return render_template_string(
            PAGE_TEMPLATE,
            actual_width=camera.actual_width,
            actual_height=camera.actual_height,
            fps=camera.requested_fps,
            camera_index=camera.camera_index,
            outdir=str(outdir),
            name=name,
        )

    @app.get("/video_feed")
    def video_feed():
        return Response(
            mjpeg_frames(camera, jpeg_quality),
            mimetype="multipart/x-mixed-replace; boundary=frame",
        )

    @app.post("/capture")
    def capture():
        frame = camera.get_frame()
        if frame is None:
            return jsonify(ok=False, error="No frame available yet."), 503

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
        filename = (
            f"{name}_"
            f"{camera.actual_width}x{camera.actual_height}_"
            f"{timestamp}.png"
        )
        path = outdir / filename

        ok = cv2.imwrite(str(path), frame)
        if not ok:
            return jsonify(ok=False, error="Failed to save image."), 500

        return jsonify(ok=True, path=str(path))

    @app.get("/status")
    def status():
        return jsonify(
            ok=True,
            actual_fps=camera.actual_stream_fps(),
            width=camera.actual_width,
            height=camera.actual_height,
        )

    @app.post("/shutdown")
    def shutdown():
        shutdown_func = request.environ.get("werkzeug.server.shutdown")
        if shutdown_func:
            shutdown_func()
        return jsonify(ok=True)

    return app


def mjpeg_frames(camera, jpeg_quality):
    encode_params = [int(cv2.IMWRITE_JPEG_QUALITY), jpeg_quality]

    while True:
        frame = camera.get_frame()
        if frame is None:
            time.sleep(0.05)
            continue

        ok, encoded = cv2.imencode(".jpg", frame, encode_params)
        if not ok:
            time.sleep(0.05)
            continue

        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n" +
            encoded.tobytes() +
            b"\r\n"
        )


def main():
    parser = argparse.ArgumentParser(
        description="Remote camera preview and capture server"
    )

    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--host", type=str, default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--outdir", type=str, default="calib_images")
    parser.add_argument("--name", type=str, default="remote_calib")
    parser.add_argument("--jpeg-quality", type=int, default=85)

    args = parser.parse_args()

    if not 1 <= args.jpeg_quality <= 100:
        raise RuntimeError("--jpeg-quality must be between 1 and 100.")

    camera = Camera(args.camera, args.width, args.height, args.fps)
    app = create_app(
        camera=camera,
        outdir=Path(args.outdir),
        name=args.name,
        jpeg_quality=args.jpeg_quality,
    )

    def stop_camera(signum, frame):
        camera.stop()
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, stop_camera)
    signal.signal(signal.SIGINT, stop_camera)

    camera.start()

    print("=" * 60)
    print(" Remote Camera Preview")
    print("=" * 60)
    print(f"URL           : http://{args.host}:{args.port}")
    print(f"Camera        : {args.camera}")
    print(f"Requested     : {args.width}x{args.height} {args.fps}fps")
    print(f"Actual        : {camera.actual_width}x{camera.actual_height}")
    print(f"Camera FPS    : {camera.actual_camera_fps}")
    print(f"Output dir    : {args.outdir}")
    print("Stop          : Ctrl+C")
    print("=" * 60)

    try:
        app.run(
            host=args.host,
            port=args.port,
            threaded=True,
            use_reloader=False,
        )
    finally:
        camera.stop()


if __name__ == "__main__":
    main()
