# 자율주행 프로젝트 (Jetson Orin Nano 차동구동 로봇, L298N 기준)

웹캠 + **L298N 모터 드라이버**로 컴퓨터비전·강화학습 주행을 하는
2륜 차동구동 로봇 프로젝트. **모터 없이도 SIM 모드로 전부 테스트 가능.**

> 이 수업의 표준 드라이버는 `l298n_hw` 입니다.
> Orin Nano Super 40핀 헤더에서는 Jetson.GPIO 의 `GPIO.PWM` 이 신호를 제대로
> 못 내보내므로, ENA/ENB 속도제어를 **sysfs 하드웨어 PWM** 으로 처리하는
> `l298n_hwpwm.py` 의 `L298N_HW`(= `make_driver("l298n_hw")`)가 실제로 모터를 돌립니다.

## 폴더 구조
```
autodrive/
├── motors/   motor_driver.py    make_driver 팩토리 + L298N/TB6612 클래스, 운동학, 안전장치
│             l298n_hwpwm.py     ★ L298N_HW (sysfs 하드웨어 PWM) — 이 보드 실동작 드라이버
├── vision/   cv_drive.py        라인트레이싱(고전CV) + YOLO 객체추종 + 카메라
├── rl/       rl_policy.py       학습정책(.onnx/.pt) 로드·추론 + export 가이드
├── models/   (여기에 policy.onnx / *.pt 넣기)
├── scripts/
│   ├── drive.py           통합 실행기 (line/follow/rl)
│   ├── run_rl_drive.py    RL 주행 단축 실행기
│   ├── test_motors.py     모터 단독 테스트
│   ├── test_vision.py     카메라+비전 조향 테스트
│   └── test_suite.py      자동 테스트(하드웨어 불필요)
└── requirements.txt
```

## 빠른 시작 (안전 순서를 꼭 지킬 것)

### 0. 환경 활성화 (반드시 venv!)
```bash
source ~/.venvs/jetson/bin/activate   # cu132 torch = GPU 동작. 안 하면 YOLO가 CPU로 느림
cd ~/autodrive
```

### 1. 자동 테스트 (하드웨어 없이)
```bash
python scripts/test_suite.py        # 전 모듈 로직 검증
```

### 2. 모터 로직 SIM 테스트 → 실제(바퀴 공중)
```bash
python scripts/test_motors.py --sim                  # 로그만
python scripts/test_motors.py --driver l298n_hw      # 실제(바퀴 들고! 이 수업 기본)
# 또는 드라이버 모듈 직접:
python motors/l298n_hwpwm.py --speed 0.4             # 전/후/좌/우 2초씩
```

### 3. 비전 조향 테스트 (웹캠 1프레임)
```bash
python scripts/test_vision.py --mode follow --save out.jpg
python scripts/test_vision.py --mode line
```

### 4. 통합 주행
```bash
# 모터 SIM으로 전체 루프 먼저 확인
python scripts/drive.py --mode follow --sim --duration 10

# 실제 주행 (라인트레이싱, L298N)
python scripts/drive.py --mode line --driver l298n_hw --max-speed 0.4

# YOLO 사람 추종
python scripts/drive.py --mode follow --target person --driver l298n_hw

# RL 정책 주행
python scripts/drive.py --mode rl --policy models/policy.onnx --driver l298n_hw
```

## GPU 컴퓨터 강화학습 → Orin 주행 (전체 워크플로우)
1. **GPU 컴퓨터**: Isaac Lab으로 차동구동 RL 학습
2. **정책 export**: `play.py` 실행 시 `logs/.../exported/policy.onnx` 생성
3. **복사**: `scp policy.onnx 사용자이름@192.168.0.10:~/autodrive/models/`
4. **Orin 주행**: `python scripts/run_rl_drive.py --policy models/policy.onnx --driver l298n_hw`

> 관측(obs)/행동(action) 규격은 **학습할 때와 반드시 동일**해야 함.
> rl/rl_policy.py 의 build_observation()을 학습 환경에 맞춰 수정할 것.

## 하드웨어 배선 (L298N 표준 — 자세한 건 step_by_step/step0_pinmap.py)
- **GPIO에 모터 직결 금지!** 반드시 L298N 경유.
- **공통접지**: Orin GND(핀6) ↔ L298N GND ↔ 모터배터리 GND 필수.
- **모터 전원 분리**: L298N +12V(VM)는 별도 배터리. Orin 5V에서 끌지 말 것.
- ENA/ENB(PWM) 핀 활성화: `환경설정/setup-jetson.sh` 가 자동 처리(1회, 재부팅).

### L298N 기본 핀 (BOARD 물리번호)
| 신호 | 핀 | 신호 | 핀 |
|---|---|---|---|
| ENA (좌속도, PWM/pwmchip2) | 33 | ENB (우속도, PWM/pwmchip3) | 32 |
| IN1/IN2 (좌방향) | 35/37 | IN3/IN4 (우방향) | 36/38 |
| GND (공통) | 6 | +12V (VM) | 별도배터리 |

> 우모터는 거울 장착이라 `invert_right=True` 가 기본. 반대로 돌면 교정.

## 안전 수칙
- 처음엔 **항상 --sim** 또는 **바퀴를 공중에 띄우고** 테스트.
- `--max-speed`는 낮게 시작(0.3). 비상정지(Ctrl+C) 즉시 멈춤.
- 로봇에 물리 전원 차단 스위치 추가 권장.

## requirements
Jetson venv(~/.venvs/jetson)에 torch(cu132)/torchvision/ultralytics/opencv/onnxruntime 설치됨.
`환경설정/setup-jetson.sh` 가 전부 구성한다.
