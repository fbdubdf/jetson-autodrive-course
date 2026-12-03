#!/usr/bin/env python3
"""
모터 진단 도구 — "모터가 안 돈다"를 단계별로 원인 찾기.

모터가 안 도는 흔한 원인 (순서대로 확인):
  1) VM(모터 전원) 미연결 / 배터리 방전  → 멀티미터로 VM-GND 전압 확인
  2) 공통접지 누락 (Orin GND ↔ 드라이버 GND)  → 반드시 연결
  3) TB6612: STBY 핀이 LOW  → HIGH여야 동작 (이 스크립트가 HIGH로 설정)
  4) PWM/방향 핀 배선 틀림  → 각 핀을 하나씩 토글해 멀티미터로 확인
  5) 드라이버 손상 / 모터 단선

실행:
  python3 motor_diagnose.py --driver l298n          # 단계별 진단 (이 수업 기본)
  python3 motor_diagnose.py --pin-check             # 각 핀 하나씩 토글(멀티미터용)

[중요] 이 보드(Orin Nano Super)에서는 Jetson.GPIO.PWM(소프트/하드 PWM)이 40핀
       헤더에서 제대로 안 나간다. 그래서 실제 모터 구동/주행은 l298n_hwpwm.py 의
       sysfs 하드웨어 PWM(=make_driver("l298n_hw"))을 쓴다. 이 진단 도구는 방향핀
       (IN1~IN4) 배선/전압 확인과 소프트PWM 유무 점검용이다. ENA/ENB 속도는
       python3 ../motors/l298n_hwpwm.py --speed 0.4 로 확인하라.
"""
import argparse, sys, time

try:
    import Jetson.GPIO as GPIO
except Exception as e:
    print("Jetson.GPIO 없음:", e); sys.exit(1)

TB = {"PWMA": 33, "AIN1": 35, "AIN2": 37, "PWMB": 32, "BIN1": 36, "BIN2": 38, "STBY": 29}
L298 = {"ENA": 33, "IN1": 35, "IN2": 37, "ENB": 32, "IN3": 36, "IN4": 38}

ap = argparse.ArgumentParser()
ap.add_argument("--driver", choices=["l298n", "tb6612fng"], default="l298n")
ap.add_argument("--pin-check", action="store_true", help="각 핀 하나씩 2초간 HIGH (멀티미터 측정용)")
ap.add_argument("--duty", type=int, default=90)
args = ap.parse_args()

pins = TB if args.driver == "tb6612fng" else L298
GPIO.setmode(GPIO.BOARD); GPIO.setwarnings(False)


def banner(t): print(f"\n{'='*50}\n {t}\n{'='*50}")

try:
    for n, p in pins.items():
        GPIO.setup(p, GPIO.OUT, initial=GPIO.LOW)

    if args.pin_check:
        banner("핀 체크 모드 — 멀티미터를 각 핀과 GND(물리핀6)에 대고 확인")
        print("각 핀이 2초간 3.3V(HIGH)가 되어야 정상")
        for n, p in pins.items():
            print(f"\n▶ {n} (물리핀 {p}) HIGH ...")
            GPIO.output(p, GPIO.HIGH); time.sleep(2); GPIO.output(p, GPIO.LOW)
        print("\n핀 체크 완료. 전부 3.3V 나오면 Orin 핀 출력은 정상.")
        print("→ 그래도 모터가 안 돌면: VM 전원 / 공통접지 / 드라이버·모터 배선 확인")
        sys.exit(0)

    # 단계별 진단
    banner(f"{args.driver} 모터 진단 시작")
    print("준비: VM(모터전원) 연결, 공통접지 연결, 바퀴 공중")
    input("준비됐으면 엔터...")

    if args.driver == "tb6612fng":
        banner("1) STBY 활성화 (TB6612는 이게 HIGH여야 함)")
        GPIO.output(pins["STBY"], GPIO.HIGH)
        print("STBY=HIGH 설정됨. (STBY를 Orin 핀29 또는 3.3V(핀1)에 연결했는지 확인)")

    pwm_a_pin = pins["PWMA"] if args.driver == "tb6612fng" else pins["ENA"]
    pwm_b_pin = pins["PWMB"] if args.driver == "tb6612fng" else pins["ENB"]
    a1 = pins["AIN1"] if args.driver == "tb6612fng" else pins["IN1"]
    a2 = pins["AIN2"] if args.driver == "tb6612fng" else pins["IN2"]
    b1 = pins["BIN1"] if args.driver == "tb6612fng" else pins["IN3"]
    b2 = pins["BIN2"] if args.driver == "tb6612fng" else pins["IN4"]

    pA = GPIO.PWM(pwm_a_pin, 1000); pA.start(0)
    pB = GPIO.PWM(pwm_b_pin, 1000); pB.start(0)

    banner("2) 좌(A) 모터만 전진 3초")
    GPIO.output(a1, GPIO.HIGH); GPIO.output(a2, GPIO.LOW)
    pA.ChangeDutyCycle(args.duty)
    print(f"좌모터 {args.duty}% — 돌아야 함. 안 돌면: A01/A02↔모터, PWMA/AIN 배선, VM 확인")
    time.sleep(3); pA.ChangeDutyCycle(0)

    banner("3) 우(B) 모터만 전진 3초")
    GPIO.output(b1, GPIO.HIGH); GPIO.output(b2, GPIO.LOW)
    pB.ChangeDutyCycle(args.duty)
    print(f"우모터 {args.duty}% — 돌아야 함. 안 돌면: B01/B02↔모터, PWMB/BIN 배선 확인")
    time.sleep(3); pB.ChangeDutyCycle(0)

    banner("4) 양쪽 전진 3초")
    GPIO.output(a1, GPIO.HIGH); GPIO.output(a2, GPIO.LOW)
    GPIO.output(b1, GPIO.HIGH); GPIO.output(b2, GPIO.LOW)
    pA.ChangeDutyCycle(args.duty); pB.ChangeDutyCycle(args.duty)
    time.sleep(3)
    pA.ChangeDutyCycle(0); pB.ChangeDutyCycle(0)
    pA.stop(); pB.stop()

    print("\n진단 끝. 결과로 원인 좁히기:")
    print("  - 둘 다 안 돔 → VM 전원/공통접지/STBY 확인 (가장 흔함)")
    print("  - 한쪽만 안 돔 → 그쪽 모터 배선 또는 드라이버 채널")
    print("  - 핀 전압은 나오는데 모터 무반응 → VM 전원 부족 또는 드라이버 손상")
except Exception as e:
    print("진단 중 오류:", type(e).__name__, e)
finally:
    try:
        if args.driver == "tb6612fng":
            GPIO.output(pins["STBY"], GPIO.LOW)
    except Exception:
        pass
    GPIO.cleanup()
