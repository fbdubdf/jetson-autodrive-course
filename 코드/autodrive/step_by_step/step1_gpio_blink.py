#!/usr/bin/env python3
"""
STEP 1 — GPIO 출력 토글 테스트 (모터 드라이버 없이, 핀이 실제로 움직이는지)

방향 핀(AIN1 등)에 LED+저항을 물리거나 멀티미터로 측정하면 3.3V 토글이 보인다.
모터 드라이버를 아직 안 붙였어도 '핀 제어가 되는지' 확인하는 가장 안전한 첫 단계.

실행:  python3 step1_gpio_blink.py            # 기본 핀(35) 깜빡
       python3 step1_gpio_blink.py --pin 37
"""
import argparse, time, sys

ap = argparse.ArgumentParser()
ap.add_argument("--pin", type=int, default=35, help="BOARD 물리핀 번호")
ap.add_argument("--count", type=int, default=5)
args = ap.parse_args()

try:
    import Jetson.GPIO as GPIO
except Exception as e:
    print(f"Jetson.GPIO 없음: {e}"); sys.exit(1)

GPIO.setmode(GPIO.BOARD)
GPIO.setwarnings(False)
GPIO.setup(args.pin, GPIO.OUT, initial=GPIO.LOW)
print(f"물리핀 {args.pin} 토글 {args.count}회 (HIGH=3.3V)")
try:
    for i in range(args.count):
        GPIO.output(args.pin, GPIO.HIGH); print(f"  {i+1} HIGH"); time.sleep(0.5)
        GPIO.output(args.pin, GPIO.LOW);  print(f"  {i+1} LOW");  time.sleep(0.5)
finally:
    GPIO.cleanup()
    print("완료. 다음: python3 step2_motor.py --sim  (그다음 실제)")
