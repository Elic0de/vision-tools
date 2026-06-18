#!/usr/bin/env python3
"""
ChArUco Camera Calibration

概要:
    ChArUcoボードを撮影した画像群から、カメラキャリブレーションを行います。
    camera_matrix と dist_coeffs を yml ファイルに保存します。

インストール:
    pip install opencv-contrib-python numpy

注意:
    opencv-python ではなく opencv-contrib-python が必要です。
    cv2.aruco が使えない場合は、以下を実行してください。

    pip uninstall opencv-python opencv-contrib-python
    pip install opencv-contrib-python numpy

デフォルトのChArUcoボード:
    squares_x        : 7
    squares_y        : 10
    square_length_mm : 30.0
    marker_length_mm : 22.0
    dictionary       : DICT_5X5_50

使用例:
    python3 calibrate_charuco.py \
        --image-dir calib_images \
        --out calib.yml

別のボードを使う場合:
    python3 calibrate_charuco.py \
        --image-dir calib_images \
        --squares-x 7 \
        --squares-y 10 \
        --square-length-mm 30 \
        --marker-length-mm 22 \
        --dictionary DICT_5X5_50 \
        --out calib.yml

出力:
    calib.yml に以下を保存します。
        - rms
        - camera_matrix
        - dist_coeffs
        - image_width
        - image_height
        - squares_x
        - squares_y
        - square_length_mm
        - marker_length_mm
        - dictionary
        - used_images
"""

import cv2
import argparse
import numpy as np
from pathlib import Path


DICT_MAP = {
    "DICT_4X4_50": cv2.aruco.DICT_4X4_50,
    "DICT_4X4_100": cv2.aruco.DICT_4X4_100,
    "DICT_5X5_50": cv2.aruco.DICT_5X5_50,
    "DICT_5X5_100": cv2.aruco.DICT_5X5_100,
    "DICT_6X6_50": cv2.aruco.DICT_6X6_50,
    "DICT_6X6_100": cv2.aruco.DICT_6X6_100,
    "DICT_7X7_50": cv2.aruco.DICT_7X7_50,
    "DICT_7X7_100": cv2.aruco.DICT_7X7_100,
}


def create_charuco_board(
    squares_x,
    squares_y,
    square_length_mm,
    marker_length_mm,
    dictionary,
):
    """
    OpenCVのバージョン差を吸収してChArUcoBoardを作成する。
    """
    if hasattr(cv2.aruco, "CharucoBoard"):
        return cv2.aruco.CharucoBoard(
            (squares_x, squares_y),
            square_length_mm,
            marker_length_mm,
            dictionary,
        )

    return cv2.aruco.CharucoBoard_create(
        squares_x,
        squares_y,
        square_length_mm,
        marker_length_mm,
        dictionary,
    )


def main():
    parser = argparse.ArgumentParser(
        description="ChArUco camera calibration"
    )

    parser.add_argument("--image-dir", required=True,
                        help="Calibration image directory")
    parser.add_argument("--out", default="calibration.yml",
                        help="Output calibration yml file")

    parser.add_argument("--squares-x", type=int, default=7,
                        help="Number of chessboard squares in X direction")
    parser.add_argument("--squares-y", type=int, default=10,
                        help="Number of chessboard squares in Y direction")
    parser.add_argument("--square-length-mm", type=float, default=30.0,
                        help="Square length in mm")
    parser.add_argument("--marker-length-mm", type=float, default=22.0,
                        help="ArUco marker length in mm")
    parser.add_argument("--dictionary", default="DICT_5X5_50",
                        help="ArUco dictionary name")

    parser.add_argument("--min-corners", type=int, default=8,
                        help="Minimum ChArUco corners required per image")

    args = parser.parse_args()

    image_dir = Path(args.image_dir)

    if not image_dir.exists():
        raise RuntimeError(f"Image directory not found: {image_dir}")

    if args.dictionary not in DICT_MAP:
        raise RuntimeError(f"Unsupported dictionary: {args.dictionary}")

    dictionary = cv2.aruco.getPredefinedDictionary(DICT_MAP[args.dictionary])

    board = create_charuco_board(
        args.squares_x,
        args.squares_y,
        args.square_length_mm,
        args.marker_length_mm,
        dictionary,
    )

    detector_params = cv2.aruco.DetectorParameters()

    image_paths = sorted(
        list(image_dir.glob("*.png")) +
        list(image_dir.glob("*.jpg")) +
        list(image_dir.glob("*.jpeg"))
    )

    if not image_paths:
        raise RuntimeError(f"No images found in {image_dir}")

    all_charuco_corners = []
    all_charuco_ids = []
    image_size = None
    used_images = 0

    print("=" * 60)
    print(" ChArUco Camera Calibration")
    print("=" * 60)
    print(f"Image dir        : {image_dir}")
    print(f"Output           : {args.out}")
    print(f"Board            : {args.squares_x}x{args.squares_y}")
    print(f"Square length    : {args.square_length_mm} mm")
    print(f"Marker length    : {args.marker_length_mm} mm")
    print(f"Dictionary       : {args.dictionary}")
    print(f"Min corners      : {args.min_corners}")
    print("=" * 60)

    for path in image_paths:
        image = cv2.imread(str(path))

        if image is None:
            print(f"SKIP read failed : {path.name}")
            continue

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        image_size = gray.shape[::-1]

        corners, ids, _ = cv2.aruco.detectMarkers(
            gray,
            dictionary,
            parameters=detector_params,
        )

        if ids is None or len(ids) == 0:
            print(f"NG no marker     : {path.name}")
            continue

        _, charuco_corners, charuco_ids = cv2.aruco.interpolateCornersCharuco(
            corners,
            ids,
            gray,
            board,
        )

        if charuco_corners is None or charuco_ids is None:
            print(f"NG no charuco    : {path.name}")
            continue

        corner_count = len(charuco_corners)

        if corner_count < args.min_corners:
            print(f"NG few corners   : {path.name} corners={corner_count}")
            continue

        all_charuco_corners.append(charuco_corners)
        all_charuco_ids.append(charuco_ids)
        used_images += 1

        print(f"OK               : {path.name} corners={corner_count}")

    if used_images < 5:
        raise RuntimeError(f"Too few valid images: {used_images}")

    rms, camera_matrix, dist_coeffs, rvecs, tvecs = (
        cv2.aruco.calibrateCameraCharuco(
            charucoCorners=all_charuco_corners,
            charucoIds=all_charuco_ids,
            board=board,
            imageSize=image_size,
            cameraMatrix=None,
            distCoeffs=None,
        )
    )

    fs = cv2.FileStorage(args.out, cv2.FILE_STORAGE_WRITE)

    fs.write("rms", float(rms))
    fs.write("camera_matrix", camera_matrix)
    fs.write("dist_coeffs", dist_coeffs)
    fs.write("image_width", image_size[0])
    fs.write("image_height", image_size[1])
    fs.write("squares_x", args.squares_x)
    fs.write("squares_y", args.squares_y)
    fs.write("square_length_mm", args.square_length_mm)
    fs.write("marker_length_mm", args.marker_length_mm)
    fs.write("dictionary", args.dictionary)
    fs.write("used_images", used_images)

    fs.release()

    print("\n" + "=" * 60)
    print(" Calibration Result")
    print("=" * 60)
    print(f"Used images      : {used_images}/{len(image_paths)}")
    print(f"Image size       : {image_size[0]}x{image_size[1]}")
    print(f"RMS error        : {rms}")
    print("\nCamera matrix:")
    print(camera_matrix)
    print("\nDistortion coefficients:")
    print(dist_coeffs.ravel())
    print(f"\nSaved            : {args.out}")
    print("=" * 60)


if __name__ == "__main__":
    main()