#!/usr/bin/env python3
"""
STEP 4 — 웹캠 + YOLO 객체탐지 (CUDA 가속 확인, 모터 없이)

실행:  python3 step4_yolo.py                 # yolo11n, 사람 등 탐지
       python3 step4_yolo.py --model yolo26n.pt
"""
import argparse, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vision"))
from cv_drive import Camera

ap = argparse.ArgumentParser()
ap.add_argument("--camera", default="0")
ap.add_argument("--model", default="yolo11n.pt")
ap.add_argument("--out", default="step4_detected.jpg")
args = ap.parse_args()

import torch
from ultralytics import YOLO
print("CUDA:", torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else "")

src = int(args.camera) if args.camera.isdigit() else args.camera
cam = Camera(src)
ok, frame = cam.read()
if not ok:
    print("캡처 실패"); sys.exit(1)

# 모델 경로 해석: 인자 경로 → autodrive 루트의 yolo11n.pt → 이름(최후엔 다운로드)
_root = Path(__file__).resolve().parents[1]
_cands = [Path(args.model), _root / args.model, _root / "yolo11n.pt"]
model_path = next((str(p) for p in _cands if p.exists()), args.model)
m = YOLO(model_path)
m.predict(frame, device=0, verbose=False)  # 워밍업
t = time.time(); r = m.predict(frame, device=0, verbose=False); torch.cuda.synchronize()
ms = (time.time() - t) * 1000
r[0].save(args.out)
dets = [m.names[int(c)] for c in r[0].boxes.cls.tolist()]
print(f"GPU 추론 {ms:.1f}ms | 검출 {len(dets)}개: {dets} → {args.out}")
cam.release()
print("다음: python3 step5_drive_sim.py  (통합주행 SIM)")
