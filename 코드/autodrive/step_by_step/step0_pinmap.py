#!/usr/bin/env python3
"""
STEP 0 — 핀 번호 매칭 가이드 & GPIO 확인 (실제 구동 전 꼭 읽기)

Jetson Orin Nano 40핀 헤더에서 모터 드라이버에 연결할 핀을 정리.
이 스크립트는 '출력'만 하고 하드웨어를 건드리지 않는다 (안전).

실행:  python3 step0_pinmap.py
"""

GUIDE = r"""
========================================================================
 Jetson Orin Nano 40핀 헤더 ↔ L298N 모터 드라이버 핀 매칭 (이 수업 표준)
========================================================================

 [중요 안전 수칙]
  1) GPIO 핀에 모터를 직접 연결하지 말 것 — 반드시 드라이버(L298N) 경유.
  2) Orin GND 와 L298N GND 를 반드시 연결(공통접지). 안 하면 신호가 안 통함.
  3) 모터 전원(+12V/VM)은 '별도 배터리'. Orin 5V에서 끌어오면 전압강하로 리부팅.
  4) ENA/ENB(PWM) 핀은 jetson-io 로 먼저 활성화해야 함(setup-jetson.sh가 자동 처리).

 [이 보드(Orin Nano Super)의 핵심 포인트]
  Jetson.GPIO 의 GPIO.PWM 은 이 40핀 헤더에서 신호가 제대로 안 나간다(실측).
  그래서 ENA/ENB 속도제어는 '하드웨어 PWM(sysfs)'으로 한다:
     ENA=물리핀33 → pwmchip2 (32c0000.pwm)
     ENB=물리핀32 → pwmchip3 (32e0000.pwm)
  코드에서는 make_driver("l298n_hw") (= l298n_hwpwm.py 의 L298N_HW) 가 이걸 처리한다.

------------------------------------------------------------------------
 L298N → Orin 물리핀 (이 수업의 표준 배선)
------------------------------------------------------------------------
  L298N 핀        →  Orin 물리핀
  --------------     -----------
  ENA             →  33   (좌모터 속도, 하드웨어 PWM / pwmchip2)  ※ ENA 점퍼 제거
  IN1             →  35   (좌모터 방향1)
  IN2             →  37   (좌모터 방향2)
  ENB             →  32   (우모터 속도, 하드웨어 PWM / pwmchip3)  ※ ENB 점퍼 제거
  IN3             →  36   (우모터 방향1)
  IN4             →  38   (우모터 방향2)
  GND             →  6    (공통접지 — 필수!)
  +12V (VM)       →  별도 배터리 +   (모터 전원, 예: 7.4V 리포 / AA 6~8개)
  배터리 GND      →  6    (Orin GND와 공통!)
  OUT1/OUT2       →  좌모터 단자
  OUT3/OUT4       →  우모터 단자
  (L298N 온보드 5V 레귤레이터로 로직 전원 공급. +12V가 7V 이상이면 5V 점퍼 유지)

  ※ 우모터는 장착 방향이 거울이라 코드에서 invert_right=True 가 기본.
    바퀴가 반대로 돌면 motor_driver.py / l298n_hwpwm.py 의 invert_left/right 로 교정.

------------------------------------------------------------------------
 (참고) TB6612FNG 를 쓸 경우 — 이 수업 기본 아님
------------------------------------------------------------------------
  PWMA→33, AIN1→35, AIN2→37, PWMB→32, BIN1→36, BIN2→38, STBY→29,
  VCC(로직)→1(3.3V), GND→6, VM→별도배터리.
  단, 이 보드에선 소프트 PWM 이슈가 있어 L298N(l298n_hw) 사용을 권장.

------------------------------------------------------------------------
 PWM 핀 활성화 (최초 1회, setup-jetson.sh 가 자동으로 처리 → 재부팅 필요)
------------------------------------------------------------------------
  자동:  환경설정/setup-jetson.sh  실행 (pwm1/pwm5/pwm7 활성화 + 재부팅 안내)
  수동:  sudo /opt/nvidia/jetson-io/jetson-io.py
          → Configure Jetson 40pin Header → Configure header pins manually
          → pwm5(핀33)/pwm7(핀32) 활성화 → Save and reboot
  활성화 후 /sys/class/pwm/pwmchip2, pwmchip3 가 보이면 성공.

========================================================================
"""

if __name__ == "__main__":
    print(GUIDE)
    # GPIO 라이브러리/권한 확인 (읽기만)
    try:
        import Jetson.GPIO as GPIO
        print(f"[OK] Jetson.GPIO {GPIO.VERSION} 사용 가능")
        print(f"     모델: {GPIO.model if hasattr(GPIO,'model') else 'N/A'}")
    except Exception as e:
        print(f"[!] Jetson.GPIO 임포트 실패: {e}")
    import os, grp
    try:
        in_gpio = "gpio" in [g.gr_name for g in grp.getgrall() if os.getlogin() in g.gr_mem]
        print(f"[{'OK' if in_gpio else '!'}] gpio 그룹 소속: {in_gpio}")
    except Exception:
        pass
    print("\n다음: python3 step1_gpio_blink.py  (LED/핀 토글 테스트)")
