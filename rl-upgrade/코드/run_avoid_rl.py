#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run_avoid_rl.py — 업그레이드 RL 정책으로 실제 장애물 회피 주행 (Jetson · L298N).

웹캠 → 관측(obs) → 정책(ONNX) → 확신도 가변 PWM → L298N 모터.
확신 높고 전방 열림 → 빠르게 / 애매·임박 → 느리게.

사용:
  # 모터 SIM(안전 점검)
  python3 run_avoid_rl.py --onnx models/avoid_rl.onnx --sim --duration 15
  # 실제 주행
  python3 run_avoid_rl.py --onnx models/avoid_rl.onnx --real --max-speed 0.6 --duration 30
  # YOLO 보조(사람/의자 등 '확실한 장애물' 강조)
  python3 run_avoid_rl.py --onnx models/avoid_rl.onnx --real --yolo
"""
from __future__ import annotations
import os, sys, time, argparse
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
# obstacle_obs/avoid_policy_rl 는 같은 폴더, autodrive/rl, 또는 ~/autodrive/rl 에 있을 수 있음
for p in [HERE, os.path.join(HERE, "..", "코드"), os.path.join(HERE, "..", "rl"),
          os.path.join(HERE, "rl"), os.path.expanduser("~/autodrive/rl")]:
    if os.path.isdir(p):
        sys.path.insert(0, os.path.abspath(p))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--onnx", default="models/avoid_rl.onnx")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--sim", action="store_true")
    ap.add_argument("--camera", default="0")
    ap.add_argument("--max-speed", type=float, default=0.6)
    ap.add_argument("--duration", type=float, default=20.0)
    ap.add_argument("--rate", type=float, default=10.0)
    ap.add_argument("--yolo", action="store_true", help="YOLO로 장애물 박스 보조")
    ap.add_argument("--save-video", default=None)
    args = ap.parse_args()

    import cv2
    from avoid_policy_rl import AvoidPolicyRL
    # 모터 드라이버 (autodrive/motors)
    for p in [os.path.join(HERE, "..", "코드", "autodrive", "motors"),
              os.path.join(HERE, "motors"),
              os.path.expanduser("~/autodrive/motors")]:
        if os.path.isdir(p):
            sys.path.insert(0, os.path.abspath(p)); break
    from motor_driver import make_driver, MotorConfig

    pol = AvoidPolicyRL(onnx_path=args.onnx, v_min=0.18, v_max=args.max_speed)
    print(f"[RL-AVOID] policy backend={pol.backend} v_max={args.max_speed}")

    yolo = None
    if args.yolo:
        try:
            from ultralytics import YOLO
            yp = os.path.expanduser("~/autodrive/yolo11n.pt")
            yolo = YOLO(yp if os.path.exists(yp) else "yolo11n.pt")
        except Exception as e:
            print(f"[YOLO] 로드 실패({e}) → edge만 사용")

    src = int(args.camera) if args.camera.isdigit() else args.camera
    cap = cv2.VideoCapture(src)
    for _ in range(5): cap.read()
    writer = None
    if args.save_video:
        ok, f = cap.read()
        if ok:
            h, w = f.shape[:2]
            writer = cv2.VideoWriter(args.save_video, cv2.VideoWriter_fourcc(*"mp4v"), args.rate, (w, h))

    sim = not args.real
    period = 1.0 / args.rate
    t_end = time.time() + args.duration
    prev_steer = 0.0
    n = 0
    with make_driver("l298n_hw", cfg=MotorConfig(speed_limit=args.max_speed), sim=sim) as drv:
        print(f"[RL-AVOID] driver=l298n_hw sim={drv.sim}")
        try:
            while time.time() < t_end:
                ok, frame = cap.read()
                if not ok:
                    drv.stop(); time.sleep(period); continue
                boxes = None
                if yolo is not None:
                    r = yolo.predict(frame, device=0, verbose=False)[0]
                    if r.boxes is not None and len(r.boxes):
                        boxes = [tuple(map(float, b)) for b in r.boxes.xyxy.cpu().numpy()]
                l, rr, obs, act, info = pol.step_from_frame(frame, prev_steer=prev_steer, yolo_boxes=boxes)
                prev_steer = float(act[0])
                drv.set_speed(l, rr)
                n += 1
                if n % int(args.rate) == 0:
                    print(f"  conf={info['conf']:.2f} base_v={info['base_v']:.2f} "
                          f"steer={info['steer']:+.2f} → L={l:+.2f} R={rr:+.2f}")
                if writer is not None:
                    occ = obs[:5]
                    hh, ww = frame.shape[:2]
                    for i in range(5):
                        x1 = int(ww * i / 5); x2 = int(ww * (i+1) / 5)
                        c = (0, 0, 255) if occ[i] > 0.5 else (0, 200, 0)
                        cv2.rectangle(frame, (x1, hh-40), (x2, hh), c, 2)
                        cv2.putText(frame, f"{occ[i]:.1f}", (x1+5, hh-12), cv2.FONT_HERSHEY_SIMPLEX, 0.5, c, 2)
                    cv2.putText(frame, f"conf={info['conf']:.2f} v={info['base_v']:.2f} L={l:+.2f} R={rr:+.2f}",
                                (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
                    writer.write(frame)
                time.sleep(period)
        except KeyboardInterrupt:
            print("\n정지")
        finally:
            drv.stop(); cap.release()
            if writer: writer.release(); print(f"영상: {args.save_video}")
    print(f"완료, 스텝 {n}")


if __name__ == "__main__":
    main()
