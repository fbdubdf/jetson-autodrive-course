#!/usr/bin/env python3
"""
STEP 2 — 모터 드라이버 단독 구동 (바퀴를 공중에 띄우고!)

전진→정지→후진→좌→우 순서로 천천히. 바퀴가 의도대로 도는지, 좌/우가 바뀌진
않았는지 확인. 반대로 돌면 motor_driver.py 의 invert_left/right 로 교정.

실행:
  python3 step2_motor.py --sim                   # 먼저 로그만
  python3 step2_motor.py --driver l298n_hw       # 실제 (바퀴 공중! 이 수업 기본)
  python3 step2_motor.py --driver l298n_hw --speed 0.3
"""
import argparse, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "motors"))
from motor_driver import make_driver, MotorConfig

ap = argparse.ArgumentParser()
ap.add_argument("--driver", choices=["l298n_hw", "l298n", "tb6612fng"], default="l298n_hw")
ap.add_argument("--sim", action="store_true")
ap.add_argument("--speed", type=float, default=0.3)
args = ap.parse_args()

seq = [("전진", lambda d: d.forward(args.speed)),
       ("정지", lambda d: d.stop()),
       ("후진", lambda d: d.backward(args.speed)),
       ("정지", lambda d: d.stop()),
       ("좌회전", lambda d: d.turn_left(args.speed)),
       ("우회전", lambda d: d.turn_right(args.speed)),
       ("정지", lambda d: d.stop())]

print(f"driver={args.driver} sim={args.sim} speed={args.speed}")
print("바퀴를 공중에 띄웠는지 확인! 3초 후 시작...")
time.sleep(3)
with make_driver(args.driver, cfg=MotorConfig(speed_limit=0.6), sim=args.sim) as drv:
    for label, fn in seq:
        print(f"→ {label}"); fn(drv); time.sleep(1.5)
print("완료. 좌/우 반대면 motor_driver.py invert_left/right=True 로 교정")
print("다음: python3 step3_camera.py")
