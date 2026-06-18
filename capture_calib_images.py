#!/usr/bin/env python3
"""
Headless ChArUco Calibration Image Capture

概要:
    カメラキャリブレーション用の画像を1枚ずつ撮影・保存します。
    GUIは使用せず、ターミナルから操作します。

インストール:
    pip install opencv-python

使用例:

    # デフォルト設定 (1280x720, 30fps)
    python3 capture_calib_images.py

    # 1920×1080で撮影
    python3 capture_calib_images.py \
        --width 1920 \
        --height 1080

    # 保存先とファイル名を指定
    python3 capture_calib_images.py \
        --outdir calib_images/1920x1080 \
        --name charuco

    # カメラ番号を変更
    python3 capture_calib_images.py \
        --camera 1

操作方法:
    Enter : 画像を1枚保存
    q     : 終了
    Ctrl+C: 強制終了

保存例:
    calib_images/
    ├── charuco_1280x720_000_20260618_120101.png
    ├── charuco_1280x720_001_20260618_120108.png
    └── ...

キャリブレーション画像の撮影方法:
    - ChArUcoボード全体が写るように撮影する
    - ボードを画面の中央だけでなく四隅にも配置する
    - 正面だけでなく上下左右に傾けて撮影する
    - ボードとの距離を変えて撮影する
    - 20〜30枚以上撮影することを推奨

オプション:
    --width     撮影解像度(幅)
    --height    撮影解像度(高さ)
    --fps       カメラFPS (デフォルト:30)
    --camera    カメラインデックス (デフォルト:0)
    --outdir    保存先ディレクトリ (デフォルト:calib_images)
    --name      保存ファイル名の先頭 (デフォルト:calib)
    --warmup    撮影前に読み捨てるフレーム数 (デフォルト:10)
"""

import cv2
import argparse
import time
from pathlib import Path
from datetime import datetime


def main():
    parser = argparse.ArgumentParser(
        description="Headless calibration image capture"
    )

    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--outdir", type=str, default="calib_images")
    parser.add_argument("--name", type=str, default="calib")
    parser.add_argument("--warmup", type=int, default=10)

    args = parser.parse_args()

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(args.camera, cv2.CAP_V4L2)

    if not cap.isOpened():
        raise RuntimeError("camera open failed")

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)
    cap.set(cv2.CAP_PROP_FPS, args.fps)

    actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    actual_fps = cap.get(cv2.CAP_PROP_FPS)

    print("=" * 50)
    print("Calibration Image Capture")
    print("=" * 50)
    print(f"Output dir : {outdir}")
    print(f"Requested  : {args.width}x{args.height} {args.fps}fps")
    print(f"Actual     : {actual_w}x{actual_h} {actual_fps}fps")
    print("Enter      : capture image")
    print("q          : quit")
    print("=" * 50)

    for _ in range(args.warmup):
        cap.read()
        time.sleep(0.03)

    count = 0

    try:
        while True:
            cmd = input("capture? [Enter/q] > ").strip().lower()

            if cmd == "q":
                break

            ret, frame = cap.read()
            if not ret:
                print("camera read failed")
                continue

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]

            filename = (
                f"{args.name}_"
                f"{actual_w}x{actual_h}_"
                f"{count:03d}_"
                f"{timestamp}.png"
            )

            filepath = outdir / filename

            ok = cv2.imwrite(str(filepath), frame)
            if ok:
                print(f"saved: {filepath}")
                count += 1
            else:
                print("save failed")

    except KeyboardInterrupt:
        print("\nstop")

    finally:
        cap.release()
        print("finished")


if __name__ == "__main__":
    main()