# 남의 소프트웨어·자료 안내 (Third-party notices)

이 저장소에는 남의 코드·모델 파일을 넣지 않았습니다. 아래는 실습 코드가 **설치해서 쓰는** 것과, 만든 자료에 들어간 남의 것입니다.

## 설치해서 쓰는 소프트웨어 (저장소에 없음)
| 이름 | 쓰는 곳 | 라이선스 |
|---|---|---|
| Ultralytics YOLO (`ultralytics`, `yolo11n.pt`) | 물체 인식 | AGPL-3.0 (또는 Ultralytics 상용 라이선스) |
| PyTorch | 정책 추론·학습 | BSD-3-Clause |
| ONNX Runtime | ONNX 정책 추론 | MIT |
| OpenCV | 카메라·영상 처리 | Apache-2.0 |
| NumPy | 계산 | BSD-3-Clause |
| Stable-Baselines3 | `rl-upgrade/` PPO 학습 | MIT |
| Gymnasium | `rl-upgrade/` 학습 환경 | MIT |
| Matplotlib | 학습 곡선 그림 | Matplotlib License(PSF 계열) |
| Jetson.GPIO | GPIO 제어 | MIT |
| python-pptx | 강의 PPTX 만들기 | MIT |
| Pillow | 그림 만들기 | MIT-CMU(HPND) |
| NVIDIA Isaac Lab | 시뮬레이션 강화학습(강의 안내) | BSD-3-Clause |
| ollama 및 모델(llama3.2, moondream) | `llm_vision/` 실험 | 각 모델의 라이선스(Llama 3.2 Community License, Apache-2.0) |

**YOLO 가중치와 AGPL-3.0**: `yolo11n.pt`는 Ultralytics가 AGPL-3.0으로 배포하는 파일이라 넣지 않았고, ultralytics가 처음 실행할 때 공식 배포처에서 내려받습니다.
ultralytics와 함께 만든 프로그램을 남에게 배포하거나 네트워크 서비스로 제공하려면 AGPL-3.0 조건(또는 Ultralytics 상용 라이선스)을 따로 확인해야 합니다.

## 만든 자료에 들어간 것
| 대상 | 들어간 것 | 라이선스 |
|---|---|---|
| `강의자료/*.pdf`, `확장교재_질문노트/*.pdf`, `rl-upgrade/설명자료/*.pdf`, `그림/` | Noto Sans CJK 글꼴(PDF에 일부 글자 포함, 그림 글자) | SIL Open Font License 1.1 |
| `그림/cap_*.png`, `그림/start_cap_*.png` | Ubuntu·JetPack 데스크톱과 설정 화면 캡처 | 화면의 상표·아이콘은 각 소유자의 것 |
| `영상/isaac_avoid_sim.mp4`, `그림/isaac_maze*.jpg` | NVIDIA Isaac Sim/Isaac Lab으로 렌더링한 시뮬레이션 화면 | 화면 속 도구·상표는 NVIDIA의 것 |

NVIDIA, Jetson, Isaac은 NVIDIA Corporation의 상표입니다.
