#!/usr/bin/env python3
"""모터 드라이버 단독 테스트 — 주행 패턴을 순서대로 실행.
처음엔 반드시 --sim 으로! 바퀴 들고(공중부양) 실제 테스트 권장.

  python test_motors.py --sim                 # 로직만
  python test_motors.py --driver l298n_hw     # 실제(바퀴 공중, 이 수업 기본 드라이버)
"""
import argparse, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "motors"))
from motor_driver import make_driver, MotorConfig, diff_drive

ap = argparse.ArgumentParser()
ap.add_argument("--driver", choices=["l298n_hw", "l298n", "tb6612fng"], default="l298n_hw")
ap.add_argument("--sim", action="store_true")
ap.add_argument("--speed", type=float, default=0.3)
args = ap.parse_args()

seq = [("전진", "forward"), ("정지", "stop"), ("후진", "backward"), ("정지", "stop"),
       ("좌회전", "turn_left"), ("우회전", "turn_right"), ("정지", "stop")]

with make_driver(args.driver, cfg=MotorConfig(speed_limit=0.6), sim=args.sim) as drv:
    print(f"driver={args.driver} sim={drv.sim}")
    for label, fn in seq:
        print(f"→ {label}")
        f = getattr(drv, fn)
        f(args.speed) if fn not in ("stop",) else f()
        time.sleep(1.0)
    print("diff_drive 검증:")
    for v, w in [(0.5, 0.0), (0.5, 0.5), (0.0, 1.0), (-0.5, 0.0)]:
        print(f"  v={v:+.1f} w={w:+.1f} → {diff_drive(v, w)}")
    print("비상정지 테스트:")
    drv.emergency_stop(); drv.forward(0.9)  # 무시되어야 함
    print("완료")
