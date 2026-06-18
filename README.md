# vision-tools

USBカメラでの録画、ChArUcoキャリブレーション画像の撮影、カメラ内部パラメータの推定を行うための小さなツール集です。GUIのないRaspberry PiなどのLinux環境で使うことを想定しています。

## セットアップ

Python 3.9以降を推奨します。

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

`calibrate_charuco.py`は`cv2.aruco`を使うため、通常の`opencv-python`ではなく`opencv-contrib-python`が必要です。

## ディレクトリ

```text
calib_images/   キャリブレーション用の撮影画像
videos/         録画した動画
calibrations/   キャリブレーション結果のYAML
```

これらのディレクトリは`.gitkeep`だけをGit管理し、画像・動画・生成されたキャリブレーション結果は`.gitignore`で除外します。

## キャリブレーション画像を撮影

```bash
python3 capture_calib_images.py \
  --width 1280 \
  --height 720 \
  --fps 30 \
  --outdir calib_images \
  --name charuco
```

操作:

- `Enter`: 1枚保存
- `q`: 終了
- `Ctrl+C`: 強制終了

20から30枚以上を目安に、ボードを中央・四隅・傾けた状態・距離を変えた状態で撮影してください。

## ChArUcoキャリブレーション

デフォルトのボード設定:

- squares_x: `7`
- squares_y: `10`
- square_length_mm: `30.0`
- marker_length_mm: `22.0`
- dictionary: `DICT_5X5_50`

```bash
python3 calibrate_charuco.py \
  --image-dir calib_images \
  --out calibrations/calibration.yml
```

別のボードを使う場合:

```bash
python3 calibrate_charuco.py \
  --image-dir calib_images \
  --squares-x 7 \
  --squares-y 10 \
  --square-length-mm 30 \
  --marker-length-mm 22 \
  --dictionary DICT_5X5_50 \
  --out calibrations/calibration.yml
```

出力されるYAMLには、RMS誤差、カメラ行列、歪み係数、画像サイズ、ボード設定、使用画像数が保存されます。

## リモートプレビューから撮影

GUIのないRaspberry Piなどでは、HTTPでカメラ映像を配信して、手元PCのブラウザからプレビューと撮影ができます。

Raspberry Pi側:

```bash
python3 remote_camera_preview.py \
  --width 1280 \
  --height 720 \
  --fps 30 \
  --host 0.0.0.0 \
  --port 8080 \
  --outdir calib_images \
  --name charuco
```

手元PCのブラウザ:

```text
http://<raspberry-pi-ip>:8080
```

ページ内の`Capture`ボタンを押すと、現在のフレームが`calib_images/`にPNGで保存されます。

## ヘッドレス録画

```bash
python3 record_camera_headless.py \
  --width 1280 \
  --height 720 \
  --fps 30 \
  --name test \
  --outdir videos
```

10秒だけ録画する例:

```bash
python3 record_camera_headless.py \
  --width 1920 \
  --height 1080 \
  --duration 10 \
  --name resolution1920x1080
```

## 注意

- LinuxのUSBカメラ向けに`cv2.CAP_V4L2`を指定しています。
- カメラが開けない場合は、`--camera 1`など別のカメラインデックスを試してください。
- 実際の解像度やFPSはカメラ/ドライバ側で丸められる場合があります。各スクリプトの起動時ログで確認してください。
- リモートプレビューに別PCから接続できない場合は、同じネットワークにいること、IPアドレス、ファイアウォール、ポート番号を確認してください。
