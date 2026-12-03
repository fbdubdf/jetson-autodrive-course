#!/usr/bin/env python3
"""
STEP 3 — 카메라 캡처 테스트 (웹캠 프레임 저장)

실행:  python3 step3_camera.py            # /dev/video0 에서 한 장
       python3 step3_camera.py --camera 1
"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vision"))
from cv_drive import Camera

ap = argparse.ArgumentParser()
ap.add_argument("--camera", default="0")
ap.add_argument("--out", default="step3_frame.jpg")
args = ap.parse_args()

src = int(args.camera) if args.camera.isdigit() else args.camera
cam = Camera(src)
ok, frame = cam.read()
if not ok:
    print("캡처 실패 — /dev/video* 확인, video 그룹 소속 확인(sg video -c ...)")
    sys.exit(1)
import cv2
cv2.imwrite(args.out, frame)
print(f"캡처 성공 {frame.shape} → {args.out}")
cam.release()
print("다음: python3 step4_yolo.py")
