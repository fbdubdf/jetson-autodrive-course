#!/usr/bin/env python3
"""
자율주행 메인 — 비전/RL 주행을 모터로 연결하는 통합 실행기.

모드:
  line    : 라인트레이싱(고전 CV)
  follow  : YOLO 객체 추종
  rl      : 학습된 RL 정책 추론 주행

안전장치:
  --sim           모터 SIM(실제 구동 안 함, 로그만) — 처음엔 반드시 이걸로 검증
  --max-speed     속도 상한(0~1)
  --duration      최대 주행 시간(초) 후 자동 정지
  Ctrl+C / 예외   → 즉시 정지 + cleanup

예)
  # 모터 없이 로직만 (SIM)
  python drive.py --mode follow --sim --duration 10
  # 실제 주행 (L298N, 라인트레이싱)
  python drive.py --mode line --driver l298n_hw --max-speed 0.4
  # RL 정책 주행
  python drive.py --mode rl --policy models/policy.onnx --driver l298n_hw
"""
import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "motors"))
sys.path.insert(0, str(ROOT / "vision"))
sys.path.insert(0, str(ROOT / "rl"))

from motor_driver import make_driver, MotorConfig, diff_drive   # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="차동구동 자율주행 통합 실행기")
    ap.add_argument("--mode", choices=["line", "follow", "rl"], default="follow")
    ap.add_argument("--driver", choices=["l298n_hw", "l298n", "tb6612fng"], default="l298n_hw")
    ap.add_argument("--sim", action="store_true", help="모터 SIM 모드(실구동 안 함)")
    ap.add_argument("--camera", default="0", help="카메라 소스(0,1 또는 영상파일 경로)")
    ap.add_argument("--model", default="yolo11n.pt", help="follow 모드 YOLO 모델")
    ap.add_argument("--target", default="person", help="follow 모드 추종 클래스")
    ap.add_argument("--policy", default=None, help="rl 모드 정책 파일(.onnx/.pt)")
    ap.add_argument("--max-speed", type=float, default=0.4)
    ap.add_argument("--duration", type=float, default=30.0, help="최대 주행 시간(초)")
    ap.add_argument("--rate", type=float, default=15.0, help="제어 주파수(Hz)")
    ap.add_argument("--save", default=None, help="오버레이 프레임 저장 경로(선택)")
    args = ap.parse_args()

    cam_src = int(args.camera) if args.camera.isdigit() else args.camera

    # 컨트롤러 준비
    controller = None
    if args.mode in ("line", "follow"):
        from cv_drive import Camera, LineFollower, ObjectFollower, draw_overlay
        cam = Camera(cam_src)
        if args.mode == "line":
            controller = LineFollower(base_speed=args.max_speed)
        else:
            controller = ObjectFollower(model_path=args.model, target_class=args.target,
                                        base_speed=args.max_speed)
    else:  # rl
        from rl_policy import Policy, build_observation
        from cv_drive import Camera
        cam = Camera(cam_src)
        policy = Policy(path=args.policy, action_mode="vw", obs_dim=4)
        print(f"[RL] backend={policy.backend}")

    cfg = MotorConfig(speed_limit=args.max_speed)
    period = 1.0 / args.rate
    t_end = time.time() + args.duration
    frames = 0

    import cv2  # 저장/표시용
    with make_driver(args.driver, cfg=cfg, sim=args.sim) as drv:
        print(f"[DRIVE] mode={args.mode} driver={args.driver} sim={drv.sim} "
              f"max_speed={args.max_speed} duration={args.duration}s")
        try:
            while time.time() < t_end:
                loop_start = time.time()
                ok, frame = cam.read()
                if not ok or frame is None:
                    drv.stop()
                    print("[DRIVE] 프레임 없음 → 정지")
                    time.sleep(period)
                    continue

                if args.mode == "rl":
                    # 데모용 관측: 실제론 카메라특징/오도메트리로 구성해야 함
                    obs = build_observation(target_dir=(0.0, 1.0))
                    v, w = policy.to_vw(policy.act(obs))
                    info = {"backend": policy.backend}
                else:
                    v, w, info = controller.step(frame)

                left, right = diff_drive(v, w, max_speed=args.max_speed)
                drv.set_speed(left, right)
                frames += 1
                if frames % args.rate == 0:
                    print(f"  v={v:+.2f} w={w:+.2f} → L={left:+.2f} R={right:+.2f} {info}")

                if args.save:
                    from cv_drive import draw_overlay
                    cv2.imwrite(args.save, draw_overlay(frame.copy(), v, w, info))

                dt = time.time() - loop_start
                if dt < period:
                    time.sleep(period - dt)
        except KeyboardInterrupt:
            print("\n[DRIVE] Ctrl+C → 정지")
        except Exception as e:
            print(f"[DRIVE] 예외 발생 → 비상정지: {e}")
            drv.emergency_stop()
            raise
        finally:
            drv.stop()
            cam.release()
            print(f"[DRIVE] 종료. 처리 프레임 {frames}개")


if __name__ == "__main__":
    main()
