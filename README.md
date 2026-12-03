# jetson-autodrive-course

NVIDIA **Jetson Orin Nano Super**와 웹캠, **L298N 모터 드라이버**로 만든 2륜 로봇에서
컴퓨터비전(YOLO)·규칙 기반 알고리즘·강화학습(RL) 자율주행을 차례로 실습하는 **100차시 수업 자료와 실습 코드**입니다.

## 무엇이 들어 있나
| 폴더 | 내용 |
|---|---|
| `강의자료/` | 100차시 강의 PPTX·PDF. 앞부분 '모듈 0 처음 시작하기'는 상자 개봉부터 설치·결선까지 화면 캡처로 안내 |
| `확장교재_질문노트/` | 확장 교재(질문 노트) PPTX·PDF |
| `학생안내서/` | 학생 안내서(DOCX, L298N 기준) |
| `그림/` | 배선도·개념도·처음 시작하기 그림(`start_*`, 원본 캡처 `cap_*`) |
| `영상/` | 시연 영상 3개: 시뮬레이터 강화학습 주행, RL 회피 판단, 알고리즘 회피 판단 |
| `코드/autodrive/` | 실습 코드: 모터(`motors/`), 비전(`vision/`), 장애물 회피(`avoid/`), RL 정책 추론(`rl/`), 단계별 실습(`step_by_step/`), 로컬 LLM·VLM 판단 실험(`llm_vision/`), 작은 학습 정책 파일(`models/`) |
| `환경설정/` | 젯슨 한 번에 설치(`00-전체설치.sh`), 하드웨어 종합 검증, 전 과정 반복 검증 |
| `실행/` | 바탕화면 아이콘이 부르는 실행 스크립트 0~5 |
| `검증결과/` | 실제 하드웨어에서 돌린 기록(요약·로그·대표 사진·주행 영상) |
| `rl-upgrade/` | 카메라만으로 장애물을 피하는 PPO 강화학습 개선판(코드·모델·학습 기록·설명 자료). [`rl-upgrade/README.md`](rl-upgrade/README.md) |
| `만들기/` | 강의 PPTX와 그림을 다시 만드는 파이썬 스크립트(python-pptx·Pillow) |

## 처음 시작하기
강의자료 앞부분 **'모듈 0 처음 시작하기'**를 따라 합니다.
```
1. 개봉·준비물  2. JetPack 7.2 플래시(SDK Manager)  3. 첫 부팅  4. 네트워크 연결(인터넷 필수)  5. 00-전체설치.sh  6. 결선·검증
```
1~4단계는 사람이 직접(처음 한 번), 5~6단계는 바탕화면 아이콘으로 합니다.

## 설치 (젯슨에서 한 번)
이 저장소를 젯슨의 바탕화면에 `jetson-autodrive-course` 이름으로 받습니다(실행 스크립트가 `~/Desktop/jetson-autodrive-course`를 가리킵니다).
```bash
cd ~/Desktop/jetson-autodrive-course/환경설정
chmod +x 00-전체설치.sh
./00-전체설치.sh
# ENA/ENB PWM 핀을 처음 켜면 재부팅 안내가 나옵니다 → sudo reboot 후
./00-전체설치.sh --verify-only     # 모두 PASS면 준비 끝
```
한글 로케일·폰트, 전력 모드, CUDA PATH, 파이썬 가상환경(`~/.venvs/jetson`), PyTorch, ultralytics, GPIO/PWM 핀 설정, 바탕화면 실행 아이콘을 준비합니다.

### YOLO 모델 파일은 들어 있지 않습니다
YOLO 가중치(`yolo11n.pt`)는 Ultralytics의 AGPL-3.0 파일이라 이 저장소에 넣지 않았습니다.
코드는 `yolo11n.pt`가 없으면 이름으로 불러오고, ultralytics가 처음 실행할 때 공식 배포처에서 자동으로 내려받습니다.
미리 받아 두려면 가상환경에서 `python3 -c "from ultralytics import YOLO; YOLO('yolo11n.pt')"`를 한 번 실행한 뒤 받은 파일을 `~/autodrive/`에 두면 됩니다.

## 실습 순서 (가상환경을 켠 뒤)
```bash
source ~/.venvs/jetson/bin/activate
cd ~/autodrive          # 00-전체설치.sh가 코드/autodrive를 여기로 복사합니다

python3 step_by_step/step0_pinmap.py                 # 핀맵 안내
python3 step_by_step/step1_gpio_blink.py             # GPIO 토글
python3 step_by_step/step2_motor.py --sim            # 모터: 먼저 로그만
python3 step_by_step/step2_motor.py                  # 모터: 실제(바퀴를 띄우고)
python3 step_by_step/step3_camera.py                 # 웹캠
python3 step_by_step/step4_yolo.py                   # YOLO
python3 step_by_step/step5_drive_sim.py              # 비전 조향(SIM)
python3 avoid/obstacle_avoid.py --real --driver l298n_hw --max-speed 0.3   # 알고리즘 장애물 회피
python3 scripts/run_rl_drive.py --policy models/policy.onnx --driver l298n_hw  # 강화학습 정책 주행
```
하드웨어 없이 모듈만 시험: `python3 코드/autodrive/scripts/test_suite.py` (numpy·onnxruntime 필요)

## L298N 배선 (핵심)
| L298N | Orin 물리 핀 | | L298N | Orin 물리 핀 |
|---|---|---|---|---|
| ENA (왼쪽 속도, PWM/pwmchip2) | 33 | | ENB (오른쪽 속도, PWM/pwmchip3) | 32 |
| IN1 | 35 | | IN3 | 36 |
| IN2 | 37 | | IN4 | 38 |
| GND (공통 접지) | 6 | | +12V (VM) | 별도 배터리 |

- ENA/ENB 점퍼를 빼고 Orin 핀 33/32에 연결합니다(하드웨어 PWM 속도 제어).
- 공통 접지 필수: Orin GND(핀 6) ↔ L298N GND ↔ 모터 배터리 GND.
- 모터 전원은 별도 배터리(7.4V 이상 권장). Orin 5V에서 끌어 쓰면 보드가 다시 켜집니다.

이 보드에서는 Jetson.GPIO의 `GPIO.PWM`이 40핀 헤더로 신호를 제대로 내보내지 못해(작성자 실측),
속도 제어를 sysfs 하드웨어 PWM으로 하는 `make_driver("l298n_hw")`(`motors/l298n_hwpwm.py`)를 기본으로 씁니다.

## 검증 기록
`검증결과/`에 작성자가 실제 젯슨에서 돌린 기록이 있습니다: 하드웨어 종합 검증 6/6 PASS, 전 과정 3회 반복 18/18 PASS.
교실 모니터 화면이 함께 찍힌 캡처 사진은 공개 판에서 빼고 대표 사진만 남겼습니다.

## 다시 만들기
```bash
cd 만들기
python3 make_startguide.py        # 그림/start_*.png
python3 make_curriculum_pptx.py   # 강의자료/…100차시_강의자료.pptx
python3 make_workbook_pptx.py     # 확장교재_질문노트/…pptx
```
Noto Sans CJK 글꼴이 설치되어 있어야 합니다. PDF는 LibreOffice로 바꿨습니다.

## 이 공개 판에서 뺀 것
학교 이름과 학교 내부망 주소·계정 이름(예시 주소로 바꿈), YOLO 가중치, 교실 화면·얼굴 인쇄물이 찍힌 사진, 학습 중간 체크포인트, 예전 판 강의 자료(101장 판)와 중복 사본.

## 라이선스
| 대상 | 라이선스 |
|---|---|
| 코드(`코드/`, `환경설정/`, `실행/`, `만들기/`의 생성 코드, `rl-upgrade/코드/`)와 학습된 정책 파일(`코드/autodrive/models/`, `rl-upgrade/모델/`) | MIT (`LICENSE`) |
| 수업 자료(`강의자료/`, `확장교재_질문노트/`, `학생안내서/`, `그림/`, `영상/`, `검증결과/`, `rl-upgrade/설명자료/`, `rl-upgrade/검증/`, `만들기/`의 강의 글) | CC BY-NC-SA 4.0 (`LICENSE-CONTENT`) |
| 남의 소프트웨어·글꼴 | 각자의 라이선스. [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) |

---

## English summary

**jetson-autodrive-course** is a 100-lesson course and hands-on code for building a two-wheel autonomous robot with an NVIDIA Jetson Orin Nano Super, a USB webcam and an L298N motor driver.
Students go from first boot and a one-shot setup script to GPIO/PWM motor control, YOLO object detection, a rule-based obstacle-avoidance driver, and reinforcement-learning policies trained in simulation and run on the robot (ONNX/TorchScript).

- Slides (PPTX/PDF), a question-notebook workbook, a student guide, diagrams and demo videos
- Code: motor drivers (hardware PWM via sysfs), vision, obstacle avoidance, RL inference, step-by-step labs, setup and verification scripts
- `rl-upgrade/`: a camera-only PPO obstacle-avoidance policy with confidence-based speed control
- YOLO weights are not included (AGPL-3.0); ultralytics downloads `yolo11n.pt` on first use.
- License: MIT for code and the small trained policies; CC BY-NC-SA 4.0 for course materials.

만든 사람: https://cmhong95.com
