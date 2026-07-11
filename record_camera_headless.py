#!/usr/bin/env python3
"""
Headless Camera Recorder

概要:
    USBカメラのMJPEG映像をOpenCVでAVIファイルへ録画します。
    Raspberry Pi等のGUIがない(headless)環境での利用を想定しています。
    OpenCV処理の切り分け用に、平均read/write時間を表示します。

使用例:

    # 1280×720で録画（Ctrl+Cで終了）
    python3 record_camera_headless.py \
        --width 1280 \
        --height 720

    # 名前を付けて録画
    python3 record_camera_headless.py \
        --width 1280 \
        --height 720 \
        --name resolution1280x720

    # 640×480・60fpsで録画
    python3 record_camera_headless.py \
        --width 640 \
        --height 480 \
        --fps 60 \
        --name resolution640x480

    # 10秒だけ録画
    python3 record_camera_headless.py \
        --width 1920 \
        --height 1080 \
        --duration 10 \
        --name resolution1920x1080

主なオプション:
    --width      撮影解像度(幅)
    --height     撮影解像度(高さ)
    --fps        録画FPS (デフォルト:30)
    --camera     カメラインデックス (デフォルト:0)
    --name       保存ファイル名の先頭 (デフォルト:record)
    --duration   録画時間[秒] (0=Ctrl+Cまで録画)
    --outdir     保存先ディレクトリ (デフォルト:videos)
    --backend    録画バックエンド opencv/ffmpeg (デフォルト:opencv)

保存例:
    videos/
    ├── record_1280x720_30fps_20260618_103015.avi
    ├── resolution640x480_640x480_60fps_20260618_103220.avi
    └── resolution1920x1080_1920x1080_30fps_20260618_103515.avi
"""
import argparse
import shutil
import signal
import subprocess
import time
from pathlib import Path
from datetime import datetime

import cv2


def build_output_path(args, width, height, fps):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = (
        f"{args.name}_"
        f"{width}x{height}_"
        f"{fps:g}fps_"
        f"{timestamp}.avi"
    )
    return Path(args.outdir) / filename


def run_ffmpeg_recorder(args):
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("ffmpeg is not installed or not found in PATH.")

    filepath = build_output_path(args, args.width, args.height, args.fps)
    device = f"/dev/video{args.camera}"

    command = [
        "ffmpeg",
        "-hide_banner",
        "-f", "v4l2",
        "-input_format", "mjpeg",
        "-video_size", f"{args.width}x{args.height}",
        "-framerate", str(args.fps),
    ]

    if args.duration > 0:
        command.extend(["-t", str(args.duration)])

    command.extend([
        "-i", device,
        "-c:v", "copy",
        str(filepath),
    ])

    print("=" * 50)
    print(" Recording Started")
    print("=" * 50)
    print(f"Backend       : ffmpeg")
    print(f"Input         : {device}")
    print(f"Input format  : MJPG")
    print(f"Output        : {filepath}")
    print(f"Requested     : {args.width}x{args.height}")
    print(f"Requested FPS : {args.fps}")
    print("Codec         : copy")
    print("Stop          : Ctrl+C")
    print("=" * 50)

    start_time = time.perf_counter()
    process = subprocess.Popen(command)

    try:
        return_code = process.wait()
    except KeyboardInterrupt:
        print("\nRecording interrupted.")
        process.send_signal(signal.SIGINT)
        return_code = process.wait()

    elapsed = time.perf_counter() - start_time

    if return_code != 0 and return_code != 255:
        raise RuntimeError(f"ffmpeg failed with exit code {return_code}.")

    print("\n" + "=" * 50)
    print(" Recording Finished")
    print("=" * 50)
    print(f"Saved         : {filepath}")
    print(f"Elapsed       : {elapsed:.2f} sec")
    print("=" * 50)


def run_opencv_recorder(args):
    cap = cv2.VideoCapture(args.camera, cv2.CAP_V4L2)

    if not cap.isOpened():
        raise RuntimeError("Failed to open camera.")

    # Request settings. Set camera input format before size/FPS so V4L2
    # chooses the MJPG mode instead of falling back to slower YUYV modes.
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)
    cap.set(cv2.CAP_PROP_FPS, args.fps)

    # Actual settings
    actual_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    actual_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    actual_fps = cap.get(cv2.CAP_PROP_FPS)
    writer_fps = actual_fps if actual_fps > 0 else args.fps
    actual_fourcc_value = int(cap.get(cv2.CAP_PROP_FOURCC))
    actual_fourcc = "".join(
        chr((actual_fourcc_value >> (8 * i)) & 0xFF)
        for i in range(4)
    )

    filepath = build_output_path(args, actual_width, actual_height, writer_fps)

    fourcc = cv2.VideoWriter_fourcc(*"MJPG")

    writer = cv2.VideoWriter(
        str(filepath),
        fourcc,
        writer_fps,
        (actual_width, actual_height)
    )

    if not writer.isOpened():
        cap.release()
        raise RuntimeError("Failed to create video writer.")

    print("=" * 50)
    print(" Recording Started")
    print("=" * 50)
    print(f"Backend       : OpenCV")
    print(f"Name          : {args.name}")
    print(f"Output        : {filepath}")
    print(f"Requested     : {args.width}x{args.height}")
    print(f"Actual        : {actual_width}x{actual_height}")
    print(f"Requested FPS : {args.fps}")
    print(f"Actual FPS    : {actual_fps:.2f}")
    print(f"Writer FPS    : {writer_fps:g}")
    print(f"Input FOURCC  : {actual_fourcc}")
    print("Stop          : Ctrl+C")
    print("=" * 50)

    if actual_fourcc.strip() != "MJPG":
        print(
            "Warning       : Camera input is not MJPG. "
            f"Try v4l2-ctl -d /dev/video{args.camera} "
            f"--set-fmt-video=width={args.width},height={args.height},pixelformat=MJPG "
            f"--set-parm={args.fps}"
        )

    frame_count = 0
    read_time_total = 0.0
    write_time_total = 0.0
    start_time = time.perf_counter()

    try:
        while True:
            read_start = time.perf_counter()
            ret, frame = cap.read()
            read_time_total += time.perf_counter() - read_start

            if not ret:
                print("Camera read failed.")
                break

            write_start = time.perf_counter()
            writer.write(frame)
            write_time_total += time.perf_counter() - write_start
            frame_count += 1

            if args.duration > 0:
                if (time.perf_counter() - start_time) >= args.duration:
                    break

    except KeyboardInterrupt:
        print("\nRecording interrupted.")

    finally:
        elapsed = time.perf_counter() - start_time

        cap.release()
        writer.release()

        print("\n" + "=" * 50)
        print(" Recording Finished")
        print("=" * 50)
        print(f"Saved         : {filepath}")
        print(f"Frames        : {frame_count}")
        print(f"Elapsed       : {elapsed:.2f} sec")

        if elapsed > 0:
            print(f"Actual FPS    : {frame_count / elapsed:.2f}")

        if frame_count > 0:
            print(f"Average read  : {read_time_total / frame_count * 1000:.2f} ms")
            print(f"Average write : {write_time_total / frame_count * 1000:.2f} ms")

        print("=" * 50)


def main():
    parser = argparse.ArgumentParser(
        description="Headless Camera Recorder"
    )

    parser.add_argument("--width", type=int, required=True,
                        help="Requested camera width")
    parser.add_argument("--height", type=int, required=True,
                        help="Requested camera height")
    parser.add_argument("--fps", type=int, default=30,
                        help="Recording FPS")
    parser.add_argument("--camera", type=int, default=0,
                        help="Camera index")
    parser.add_argument("--name", type=str, default="record",
                        help="Experiment name")
    parser.add_argument("--duration", type=float, default=0,
                        help="Recording duration (sec). 0 = until Ctrl+C")
    parser.add_argument("--outdir", type=str, default="videos",
                        help="Output directory")
    parser.add_argument("--backend", choices=("opencv", "ffmpeg"),
                        default="opencv",
                        help="Recording backend")

    args = parser.parse_args()

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    if args.backend == "ffmpeg":
        run_ffmpeg_recorder(args)
    else:
        run_opencv_recorder(args)


if __name__ == "__main__":
    main()
