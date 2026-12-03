# 단계별 실행 가이드 (Orin Nano에서 하나씩, L298N 기준)

순서대로 하나씩 실행하며 확인하세요. 각 단계는 독립 실행됩니다.

```bash
source ~/.venvs/jetson/bin/activate
cd ~/autodrive/step_by_step
```

| 단계 | 명령 | 확인 내용 | 하드웨어 |
|---|---|---|---|
| 0 | `python3 step0_pinmap.py` | L298N 핀 매칭표 + GPIO 라이브러리 확인 | 불필요 |
| 1 | `python3 step1_gpio_blink.py` | 핀 3.3V 토글(LED/멀티미터) | 선택(LED) |
| 2 | `python3 step2_motor.py --sim` → `--driver l298n_hw` | 모터 전진/후진/좌/우 | 모터+L298N (바퀴 공중!) |
| 3 | `python3 step3_camera.py` | 웹캠 캡처 | 웹캠 |
| 4 | `python3 step4_yolo.py` | YOLO CUDA 탐지 | 웹캠 |
| 5 | `python3 step5_drive_sim.py` → `--real --driver l298n_hw` | 비전조향 통합주행 | 전체 |

## 핀 매칭 요약 (L298N → Orin 물리핀)
| L298N | Orin핀 | | L298N | Orin핀 |
|---|---|---|---|---|
| ENA (좌속도, PWM/pwmchip2) | 33 | | ENB (우속도, PWM/pwmchip3) | 32 |
| IN1 | 35 | | IN3 | 36 |
| IN2 | 37 | | IN4 | 38 |
| GND | 6 (공통접지) | | +12V(VM) | 별도배터리 |

> 이 보드에서는 ENA/ENB 를 소프트 PWM 이 아니라 **하드웨어 PWM(sysfs pwmchip2/3)** 으로
> 구동한다. 코드에서는 `make_driver("l298n_hw")` 가 자동 처리.
> ENA/ENB 점퍼는 제거하고 Orin 핀 33/32 에 연결한다.

## 모터가 안 돌 때 (진단)
```bash
python3 motor_diagnose.py --pin-check          # 각 핀 2초간 HIGH (멀티미터로 3.3V 확인)
python3 ../motors/l298n_hwpwm.py --speed 0.4   # ENA/ENB 하드웨어 PWM 실동작 확인
```
흔한 원인: VM 전원 미연결 / 공통접지 누락 / ENA·ENB 점퍼 미제거 / PWM 핀 미활성화.

## 안전 (반드시)
- 모터 GPIO 직결 금지 → L298N 경유
- 공통접지(Orin GND ↔ L298N GND ↔ 모터배터리 GND)
- 모터 전원은 별도 배터리 (Orin 5V에서 끌지 말 것)
- 처음엔 `--sim`, 그다음 바퀴 공중, 마지막에 바닥 주행
- ENA/ENB PWM 핀 활성화: `환경설정/setup-jetson.sh` 자동(1회, 재부팅)

## RL 정책 주행 (GPU 컴퓨터 학습 완료 후)
```bash
# GPU 컴퓨터에서 학습된 policy.onnx 를 받아서:
scp 사용자이름@192.168.0.10:~/IsaacLab/logs/rsl_rl/*/*/exported/policy.onnx ~/autodrive/models/
python3 ~/autodrive/scripts/run_rl_drive.py --policy ~/autodrive/models/policy.onnx --driver l298n_hw --sim
```
