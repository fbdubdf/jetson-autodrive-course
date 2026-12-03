# 강화학습 개선판 (카메라 기반 장애물 회피)

2륜 로봇이 **카메라만으로 장애물을 인식해 피해 가는** 자율주행 정책(선 없음)을 PPO 강화학습으로 다시 학습하고,
**확신도 기반 가변 속도(확실할수록 빠르게)**를 붙인 판입니다.
학습은 PC·서버의 CPU(20코어로 시험, GPU 불필요)에서, 추론·주행은 Jetson Orin Nano + L298N에서 합니다.

## 폴더 구성
```
rl-upgrade/
├── 코드/
│   ├── obstacle_obs.py       카메라 기반 관측(obs) — 실제 로봇과 시뮬레이션이 같은 규격
│   ├── avoid_env.py          학습용 2D 장애물 회피 Gym 환경(같은 obs)
│   ├── train_ppo.py          PPO 학습(16병렬·커리큘럼·체크포인트·로그)
│   ├── export_and_eval.py    평가 + ONNX 내보내기(정규화 내장)
│   ├── avoid_policy_rl.py    추론 + 확신도 기반 가변 PWM
│   ├── run_avoid_rl.py       Jetson 실주행(웹캠 → 정책 → L298N)
│   ├── plot_curve.py         학습 곡선 그림
│   ├── make_diagrams_rl.py   설명용 다이어그램
│   └── make_pptx.py          설명 PPTX 만들기
├── 모델/
│   ├── avoid_rl.onnx         배포용 정책(정규화 내장, 파일 하나) — Jetson에는 이것만 필요
│   ├── best/best_model.zip   가장 좋은 체크포인트(Stable-Baselines3) — 평가와 ONNX에 쓴 모델
│   ├── vecnormalize.pkl      관측 정규화 통계
│   └── train_meta.json       학습 정보
├── 로그/                     progress.csv(단계·스텝별 보상·무충돌률), evaluations.npz
├── 검증/                     학습 곡선, 난이도별 성공률, 다이어그램, 실주행 영상, 실하드웨어 검증 기록
└── 설명자료/                 강화학습_개선판_설명.pptx / .pdf (10장)
```
중간 체크포인트와 마지막·최종 모델 사본은 공개 판에서 뺐습니다(`train_ppo.py`로 다시 만들 수 있음).

## 무엇이 달라졌나
| 항목 | 기존(`avoid_policy.pt`) | 개선판 |
|---|---|---|
| 관측 | 목표 방향 추종(5차원, 카메라 아님) | 카메라 기반 장애물 점유도(9차원) |
| 목표 | 목표점 추종 | 선 없는 장애물 회피 주행 |
| 속도 | 고정 | 확신도 기반 가변 PWM |
| 학습 | 짧음 | 20M 스텝·4단계 커리큘럼·16병렬 |

## 확신도 기반 가변 속도
```
confidence = 0.5·정면열림 + 0.3·안전마진 + 0.2·방향뚜렷함   (0~1)
base_v = v_min + (v_max − v_min) × confidence^1.3
```

## 다시 해 보기
```bash
# 학습(CPU)
cd 코드 && python train_ppo.py --timesteps 20000000 --n-envs 16
python export_and_eval.py       # 평가 + ONNX
python plot_curve.py            # 학습 곡선
python make_diagrams_rl.py && python make_pptx.py   # 설명 자료

# Jetson 실주행 (ONNX만 복사)
scp 모델/avoid_rl.onnx 사용자이름@<젯슨IP>:~/autodrive/models/
scp 코드/obstacle_obs.py 코드/avoid_policy_rl.py 사용자이름@<젯슨IP>:~/autodrive/rl/
scp 코드/run_avoid_rl.py 사용자이름@<젯슨IP>:~/autodrive/scripts/
# Jetson에서:
python3 scripts/run_avoid_rl.py --onnx models/avoid_rl.onnx --real --max-speed 0.6
```

## 검증 기록 (작성자 실측)
- 시뮬레이션 평가: 난이도 0.3/0.6/0.9 성공률 100%, 1.2에서 98% (`검증/eval_summary.json`)
- ONNX와 학습 정책의 출력 차이 최대 0.000000
- Jetson 실주행: 웹캠 → 정책 → L298N 실제 모터, 확신도에 따른 PWM 변화 측정(`검증/실하드웨어_검증결과.md`)
