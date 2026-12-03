#!/usr/bin/env python3
"""카메라 + 비전 주행 로직 테스트 — 웹캠 한 프레임으로 조향값 확인(모터 없이).

  python test_vision.py --mode follow --save out.jpg
  python test_vision.py --mode line
"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "vision"))
from cv_drive import Camera, LineFollower, ObjectFollower, draw_overlay

ap = argparse.ArgumentParser()
ap.add_argument("--mode", choices=["line", "follow"], default="follow")
ap.add_argument("--camera", default="0")
ap.add_argument("--model", default="yolo11n.pt")
ap.add_argument("--target", default="person")
ap.add_argument("--save", default="vision_test.jpg")
args = ap.parse_args()

src = int(args.camera) if args.camera.isdigit() else args.camera
cam = Camera(src)
ok, frame = cam.read()
if not ok:
    print("카메라 프레임 캡처 실패"); sys.exit(1)
print("프레임:", frame.shape)

if args.mode == "line":
    ctl = LineFollower()
else:
    ctl = ObjectFollower(model_path=args.model, target_class=args.target)

v, w, info = ctl.step(frame)
print(f"조향 결과: v={v:+.2f} w={w:+.2f} info={info}")

import cv2
cv2.imwrite(args.save, draw_overlay(frame.copy(), v, w, info))
print("오버레이 저장:", args.save)
cam.release()
