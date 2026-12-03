#!/usr/bin/env python3
"""
STEP 5 — 통합 주행 (웹캠+YOLO 비전조향 → 모터). 먼저 SIM, 그다음 실제.

실행:
  python3 step5_drive_sim.py                         # 모터 SIM (안전)
  python3 step5_drive_sim.py --real --driver l298n_hw --max-speed 0.3   # 실주행

대상(사람)을 보면 추종, 없으면 정지. Ctrl+C 즉시 정지.
"""
import argparse, sys, time
from pathlib import Path
R = Path(__file__).resolve().parents[1]
for d in ("motors", "vision"):
    sys.path.insert(0, str(R / d))
from motor_driver import make_driver, MotorConfig, diff_drive
from cv_drive import Camera, ObjectFollower

ap = argparse.ArgumentParser()
ap.add_argument("--real", action="store_true", help="실제 모터 구동(기본은 SIM)")
ap.add_argument("--driver", choices=["l298n_hw", "l298n", "tb6612fng"], default="l298n_hw")
ap.add_argument("--camera", default="0")
ap.add_argument("--model", default="yolo11n.pt")
ap.add_argument("--target", default="person")
ap.add_argument("--max-speed", type=float, default=0.3)
ap.add_argument("--duration", type=float, default=20.0)
args = ap.parse_args()

src = int(args.camera) if args.camera.isdigit() else args.camera
cam = Camera(src)
ctl = ObjectFollower(model_path=args.model, target_class=args.target, base_speed=args.max_speed)
cfg = MotorConfig(speed_limit=args.max_speed)
t_end = time.time() + args.duration

with make_driver(args.driver, cfg=cfg, sim=not args.real) as drv:
    print(f"[STEP5] driver={args.driver} sim={drv.sim} target={args.target} max={args.max_speed}")
    try:
        while time.time() < t_end:
            ok, frame = cam.read()
            if not ok:
                drv.stop(); time.sleep(0.1); continue
            v, w, info = ctl.step(frame)
            l, r = diff_drive(v, w, args.max_speed)
            drv.set_speed(l, r)
            print(f"  v={v:+.2f} w={w:+.2f} L={l:+.2f} R={r:+.2f} {info}")
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("\n정지")
    finally:
        drv.stop(); cam.release()
print("완료. RL 주행: python3 ../scripts/run_rl_drive.py --policy ../models/policy.onnx")
